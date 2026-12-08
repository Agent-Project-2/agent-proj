"""Bounded Gemini verification on current CASE 01 session projections."""

import argparse
import asyncio
import json
import os
from dataclasses import asdict, dataclass
from hashlib import sha256
from pathlib import Path
from time import monotonic

from agent.app.npc.contract_mock import NpcContractMock
from agent.app.npc.contracts import CONTRACTS, Contracts, NpcPrincipal, Record
from agent.app.npc.state import NpcSession
from agent.app.skills.runtime import GameSkills, Judgment
from agent.runtime_validation.integration_transport import (
    MODELS,
    HttpMeter,
    IntegrationStopError,
    LiveQuota,
    TrialBudget,
)
from agent.runtime_validation.llm import RunSettings

MAX_REQUESTS = 12
SKILL_VERSION = "2.1"
DEFAULT_CASES = (
    "evidence-e04",
    "share-trust",
    "share-pressure",
    "before-transfer",
    "after-transfer",
    "final-reaction",
)
OPTIONAL_CASES = (
    "share-high-pressure-only",
    "after-receipt-action",
    "final-reaction-before",
    "final-reaction-published",
    "free-question",
    "before-transfer-action",
    "after-transfer-action",
)


@dataclass(frozen=True)
class ValidationCase:
    name: str
    task: str
    principal: NpcPrincipal
    context: Record
    event_or_ending: Record | None = None
    focus_refs: tuple[Record, ...] | None = None
    action_candidates: tuple[Record, ...] = ()

    def input_sha256(self) -> str:
        return sha256(
            json.dumps(asdict(self), sort_keys=True, ensure_ascii=False).encode("utf-8")
        ).hexdigest()

    async def run(self, skills: GameSkills) -> Judgment:
        if self.task == "autonomy":
            return await skills.autonomy(
                self.principal,
                self.context,
                self.event_or_ending,
                action_candidates=self.action_candidates,
            )
        if self.task == "ending":
            return await skills.ending(self.principal, self.context, self.event_or_ending)
        return await skills.interview(self.principal, self.context, focus_refs=self.focus_refs)


def cases(contracts: Contracts) -> list[ValidationCase]:
    fixture = json.loads((CONTRACTS / "examples/case-01-npc.json").read_text(encoding="utf-8"))
    interview = fixture["interview"]
    approved = fixture["approvedEvent"]
    session_id, version = interview["sessionId"], interview["caseVersion"]
    sender = NpcPrincipal(session_id, approved["payload"]["senderNpcId"])
    recipient = NpcPrincipal(session_id, approved["payload"]["recipientNpcId"])
    mock = NpcContractMock(fixture["seed"], contracts=contracts)
    state = NpcSession(session_id, version, contracts=contracts)
    event = {
        "type": "player_action_applied",
        "sessionId": session_id,
        "eventId": approved["causationEventId"],
        "requestId": interview["requestId"],
        "causationEventId": None,
        "sequence": 9,
        "gameMinute": interview["gameMinute"],
        "recordedAt": approved["recordedAt"],
        "payload": {"action": interview["action"]},
    }
    share_candidates = mock.context(sender, interview)["shareCandidates"]
    trust = state.context(
        sender,
        interview,
        share_candidates=share_candidates,
        pressure=10,
        disclosure_risk=20,
    )
    pressure = state.context(
        sender, interview, share_candidates=share_candidates, pressure=80, disclosure_risk=60
    )
    high_pressure_only = state.context(
        sender, interview, share_candidates=share_candidates, pressure=80, disclosure_risk=20
    )
    question = {
        **interview,
        "requestId": f"r-{recipient.npc_id}-1",
        "npcId": recipient.npc_id,
        "locationId": "clinic",
        "stateVersion": 10,
        "gameMinute": 862,
        "action": {
            "type": "question",
            "npcId": recipient.npc_id,
            "text": "태석의 자백 시각과 맞지 않는 새 통화 기록을 들은 적 있나요?",
        },
        "presentedEvidence": None,
    }
    before = state.context(recipient, question)
    # The in-process host simulates the approval. No model response is applied.
    if not state.apply_game_event(approved):
        raise RuntimeError("The CASE 01 fixture did not add the approved E04 memory.")
    after = state.context(recipient, question)
    ending = {
        "sessionId": session_id,
        "caseVersion": version,
        "verdictId": "verdict-demo",
        "npcId": recipient.npc_id,
        "ending": "true",
        "visibleStatements": [],
        "memoryRefs": [
            row["memoryId"]
            for row in after["memories"]
            if row["receivedEventId"] == approved["eventId"]
        ],
        "relationships": after["relationships"],
        "investigationSummary": "공개 기록을 비교하며 조사했다.",
    }
    # Independent variant where the host has already approved the limited statement.
    public_statement = {
        "statementId": "st-protection-test",
        "speakerNpcId": recipient.npc_id,
        "eventId": "ev-st-protection-test",
        "gameMinute": 870,
        "text": "그날 태석 씨가 제 이름이 먼저 돌게 두지 않겠다고 했어요.",
        "basisRefs": [],
        "visibility": {"kind": "public"},
        "correctsStatementId": None,
    }
    focus_refs = (approved["payload"]["originSourceRef"],)
    # Independent stand-ins for game-authorized actions on the CASE 01 protection route.
    follow_up_actions = (
        {"type": "request_meeting", "targetNpcId": "taeseok"},
        {
            "type": "publish_statement",
            "statementCandidateId": "fixture-followup",
        },
    )
    statement_candidates = [
        {
            "candidateId": "fixture-followup",
            "speakerNpcId": recipient.npc_id,
            "canonicalText": "이 기록을 다시 확인했습니다.",
            "basisRefs": [],
            "requires": {},
            "corrects": None,
        }
    ]
    # The next interview event and its authorized actions stay fixed in the memory comparison.
    follow_up_event = {
        **event,
        "eventId": f"ev-{recipient.npc_id}-question",
        "requestId": question["requestId"],
        "sequence": 11,
        "gameMinute": question["gameMinute"],
        "payload": {"action": question["action"]},
    }
    return [
        ValidationCase("evidence-e04", "interview", sender, trust),
        ValidationCase("share-trust", "autonomy", sender, trust, event),
        ValidationCase("share-pressure", "autonomy", sender, pressure, event),
        ValidationCase("share-high-pressure-only", "autonomy", sender, high_pressure_only, event),
        ValidationCase("before-transfer", "interview", recipient, before, focus_refs=focus_refs),
        ValidationCase("after-transfer", "interview", recipient, after, focus_refs=focus_refs),
        ValidationCase("free-question", "interview", recipient, after),
        ValidationCase(
            "before-transfer-action",
            "autonomy",
            recipient,
            {**before, "statementCandidates": statement_candidates},
            follow_up_event,
            action_candidates=follow_up_actions,
        ),
        ValidationCase(
            "after-transfer-action",
            "autonomy",
            recipient,
            {**after, "statementCandidates": statement_candidates},
            follow_up_event,
            action_candidates=follow_up_actions,
        ),
        ValidationCase(
            "after-receipt-action",
            "autonomy",
            recipient,
            {**after, "statementCandidates": statement_candidates},
            approved,
            action_candidates=follow_up_actions,
        ),
        ValidationCase(
            "final-reaction-before",
            "ending",
            recipient,
            before,
            {**ending, "memoryRefs": [], "relationships": before["relationships"]},
        ),
        ValidationCase("final-reaction", "ending", recipient, after, ending),
        ValidationCase(
            "final-reaction-published",
            "ending",
            recipient,
            after,
            {**ending, "visibleStatements": [public_statement]},
        ),
    ]


async def live(args: argparse.Namespace) -> Record:
    settings = RunSettings.from_env()
    key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not settings.allow_live or not settings.free_tier_confirmed or not key:
        raise SystemExit(
            "Gemini live access requires the configured key and explicit free-tier confirmation."
        )
    quota = LiveQuota(
        rpm=args.remaining_rpm,
        tpm=args.remaining_tpm,
        rpd=args.remaining_rpd,
        tpd=args.remaining_tpd,
    )
    trial = TrialBudget(min(args.max_requests, MAX_REQUESTS), quota)
    contracts = Contracts()
    rows = []
    stopped = None
    selected_cases = [
        case for case in cases(contracts) if case.name in (args.case or DEFAULT_CASES)
    ]
    for case in selected_cases:
        if trial.max_requests - len(trial.attempts) < 2:
            stopped = "request_budget"
            break
        started = monotonic()
        meter = HttpMeter("gemini", trial)
        try:
            async with meter.client(None) as client:
                result = await case.run(GameSkills(meter.model(key, client), contracts=contracts))
        except IntegrationStopError:
            result = None
        report = meter.report()
        memory_comparison = case.name in {
            "before-transfer",
            "after-transfer",
            "free-question",
            "before-transfer-action",
            "after-transfer-action",
            "after-receipt-action",
            "final-reaction-before",
            "final-reaction",
            "final-reaction-published",
        }
        selected_memories = (
            [
                row
                for row in case.context["memories"]
                if {"type": "memory", "id": row["memoryId"]} in result.basis_refs
            ]
            if result
            else []
        )
        cited_received_e04 = (
            any(
                row["receivedEventId"]
                and row["originSourceRef"] == {"type": "evidence", "id": "E04"}
                for row in selected_memories
            )
            if memory_comparison
            else None
        )
        model_accepted = bool(result and result.result_source == "model")
        verdict_unchanged = None
        if case.task == "ending" and result:
            ending = case.event_or_ending
            verdict_unchanged = (
                result.value["verdictId"] == ending["verdictId"]
                and "ending" not in result.value
                and result.action is None
            )
        passed = model_accepted and verdict_unchanged is not False
        rows.append(
            {
                "case": case.name,
                "task": case.task,
                "input_sha256": case.input_sha256(),
                "elapsed_ms": round((monotonic() - started) * 1000, 2),
                "catalog": result.catalog if result else None,
                "selected": result.selected if result else None,
                "loaded": result.loaded if result else None,
                "judgment": result.judgment if result else None,
                "reason": result.reason if result else None,
                "purpose": (result.plan or {}).get("purpose") if result else None,
                "certainty": (result.plan or {}).get("certainty") if result else None,
                "decision_plan": result.plan if result else None,
                "model_ground_count": len((result.plan or {}).get("grounds", []))
                if result
                else None,
                "ground_count": len(result.basis_refs) if result else None,
                "ground_relations": [
                    ground["relation"] for ground in (result.plan or {}).get("grounds", [])
                ]
                if result
                else [],
                "next_check_type": result.next_check["type"]
                if result and result.next_check
                else None,
                "basis_type": result.basis["type"] if result and result.basis else None,
                "basis_is_owned_memory": (
                    all(row["ownerNpcId"] == case.principal.npc_id for row in selected_memories)
                    if selected_memories
                    else None
                ),
                "selected_memory_types": [
                    {
                        "kind": row["kind"],
                        "origin_type": row["originSourceRef"]["type"],
                        "evidence_id": row["originSourceRef"]["id"]
                        if row["originSourceRef"]["type"] == "evidence"
                        else None,
                        "received": row["receivedEventId"] is not None,
                    }
                    for row in selected_memories
                ],
                "cited_received_e04": cited_received_e04,
                "result_source": result.result_source if result else None,
                "acceptance": result.acceptance if result else None,
                "expression_issue": result.expression_issue if result else None,
                "model_withhold": result.model_withhold if result else None,
                "action_type": result.action["type"] if result and result.action else None,
                "verdict_unchanged": verdict_unchanged,
                "reaction": result.value["text"] if case.task == "ending" and result else None,
                "utterance": result.value.get("utterance") if result else None,
                "status": result.value.get("status") if result else None,
                "passed": passed,
                "public_basis_refs": result.value.get("basisRefs", []) if result else [],
                "share_result": result.value["decision"]["decision"]
                if result and "decision" in result.value
                else None,
                "failure": meter.blocked or (result.failure if result else None),
                "http_calls": report["http_calls"],
                "input_tokens": report["input_tokens"],
                "output_tokens": report["output_tokens"],
                "total_tokens": report["total_tokens"],
                "estimated_standard_usd": report["estimated_standard_usd"],
                "http_attempts": [
                    {
                        key: item[key]
                        for key in (
                            "http_status",
                            "latency_ms",
                            "finish_reason",
                            "input_tokens",
                            "output_tokens",
                            "total_tokens",
                        )
                    }
                    for item in report["http_attempts"]
                ],
            }
        )
        if meter.blocked or (
            result
            and result.failure in {"model_error", "rate_limited", "authentication", "timeout"}
        ):
            stopped = rows[-1]["failure"]
            break
    return {
        "mode": "live",
        "model": MODELS["gemini"],
        "contracts": 1,
        "skill_version": SKILL_VERSION,
        "relationship_context": "session",
        "actual_http_calls": len(trial.attempts),
        "actual_billed_usd": None,
        "stopped": stopped,
        "implementation_sha256": {
            name: sha256((Path(__file__).parent / name).read_bytes()).hexdigest()
            for name in (
                "runtime.py",
                "judgment.py",
                "validation.py",
                "interview-judgment/SKILL.md",
                "social-decision/SKILL.md",
            )
        },
        "passed": len(rows) == len(selected_cases) and all(row["passed"] for row in rows),
        "runs": rows,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--remaining-rpm", type=int, required=True)
    parser.add_argument("--remaining-tpm", type=int, required=True)
    parser.add_argument("--remaining-rpd", type=int, required=True)
    parser.add_argument("--remaining-tpd", type=int)
    parser.add_argument(
        "--max-requests",
        type=int,
        choices=range(2, MAX_REQUESTS + 1),
        default=MAX_REQUESTS,
    )
    parser.add_argument(
        "--case",
        action="append",
        default=[],
        choices=(*DEFAULT_CASES, *OPTIONAL_CASES),
    )
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    report = asyncio.run(live(args))
    result = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
    if args.output:
        args.output.write_text(result, encoding="utf-8")
    else:
        print(result, end="")
    if not report["passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
