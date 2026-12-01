"""In-process NPC contract double for #5. The game host supplies approved events."""

import json
from copy import deepcopy
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from uuid import NAMESPACE_URL, uuid5

from jsonschema import Draft202012Validator, FormatChecker, ValidationError
from referencing import Registry, Resource

Record = dict[str, Any]
CONTRACTS = Path(__file__).resolve().parents[3] / "shared/contracts/npc"


class ContractError(ValueError):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code

    @property
    def payload(self) -> dict[str, str]:
        return {"code": self.code, "message": str(self)}


class Contracts:
    def __init__(self):
        schemas = {
            path.name.split(".")[0]: json.loads(path.read_text(encoding="utf-8"))
            for path in (CONTRACTS / "schemas").glob("*.schema.json")
        }
        self._schemas = schemas
        self._registry = Registry().with_resources(
            (schema["$id"], Resource.from_contents(schema)) for schema in schemas.values()
        )

    def validate(self, group: str, name: str, value: object) -> None:
        schema_id = self._schemas[group]["$id"]
        try:
            Draft202012Validator(
                {"$ref": f"{schema_id}#/$defs/{name}"},
                registry=self._registry,
                format_checker=FormatChecker(),
            ).validate(value)
        except ValidationError as exc:
            raise ContractError("INVALID_REQUEST", "공통 계약에 맞는 입력이 필요합니다.") from exc


@dataclass(frozen=True)
class NpcPrincipal:
    """Identity supplied by the host outside all model/tool arguments."""

    session_id: str
    npc_id: str


class NpcContractMock:
    def __init__(self, seed: Record, contracts: Contracts | None = None):
        self.contracts = contracts or Contracts()
        self._seed = deepcopy(seed)
        self._received: dict[str, Record] = {}
        self._deliveries: set[tuple[str, str, str, str]] = set()

    def _owner(self, principal: NpcPrincipal, session_id: str, npc_id: str) -> Record:
        if session_id != principal.session_id or session_id != self._seed["sessionId"]:
            raise ContractError("SESSION_MISMATCH", "현재 세션에서 다시 시도해 주세요.")
        if npc_id != principal.npc_id or npc_id not in self._seed["npcs"]:
            raise ContractError("FORBIDDEN", "이 문맥을 사용할 권한이 없습니다.")
        return self._seed["npcs"][npc_id]

    @staticmethod
    def _visible_memories(owner: Record, npc_id: str) -> list[Record]:
        return [
            memory
            for memory in owner["memories"]
            if memory["ownerNpcId"] == npc_id
            and (
                memory["visibility"]["kind"] == "public"
                or (
                    memory["visibility"]["kind"] == "npc"
                    and npc_id in memory["visibility"]["npcIds"]
                )
            )
        ]

    def call_read_tool(self, principal: NpcPrincipal, call: Record) -> Record:
        """Return the read-tool envelope used by the proposed MCP adapter."""
        self.contracts.validate("mcp", "Call", call)
        name = call["name"]
        args = call["arguments"]
        try:
            if name == "get_npc_memory":
                owner = self._owner(principal, args["sessionId"], args["npcId"])
                value = {"memories": deepcopy(self._visible_memories(owner, principal.npc_id))}
            elif name == "get_relationship":
                owner = self._owner(principal, args["sessionId"], principal.npc_id)
                relationship = next(
                    (
                        row
                        for row in owner["relationships"]
                        if row["fromNpcId"] == principal.npc_id
                        and row["toActorId"] == args["targetActorId"]
                    ),
                    None,
                )
                value = {"relationship": deepcopy(relationship)}
            else:
                raise ContractError("FORBIDDEN", "이 Mock에서 사용할 수 없는 도구입니다.")
            outcome = {"kind": "ok", "value": value}
        except ContractError as exc:
            outcome = {"kind": "error", "error": exc.payload}
        result = {"name": name, "outcome": outcome}
        self.contracts.validate("mcp", "Result", result)
        return result

    def context(self, principal: NpcPrincipal, interview: Record) -> Record:
        self.contracts.validate("agent", "InterviewContext", interview)
        owner = self._owner(principal, interview["sessionId"], interview["npcId"])
        action = interview["action"]
        presented = interview["presentedEvidence"]
        present_id = None if presented is None else presented["id"]
        if (
            interview["caseId"] != self._seed["caseId"]
            or interview.get("caseVersion", self._seed["caseVersion"]) != self._seed["caseVersion"]
            or action["npcId"] != principal.npc_id
            or present_id != action.get("evidenceId")
            or any(turn["sourceId"] != principal.npc_id for turn in interview["previousTurns"])
        ):
            raise ContractError("FORBIDDEN", "현재 면담에 허용된 자료만 사용할 수 있습니다.")
        value = {**deepcopy(owner), "interview": deepcopy(interview)}
        value["memories"] = deepcopy(self._visible_memories(owner, principal.npc_id))
        # The fixture grant covers this fragment only when the host presents its evidence.
        value["shareCandidates"] = [
            item
            for item in value["shareCandidates"]
            if item["sourceRef"] == {"type": "evidence", "id": present_id}
        ]
        self.contracts.validate("agent", "NpcContext", value)
        return value

    def run_skill(self, skill_input: Record) -> Record:
        """Deterministic substitute for the loaded social-decision Skill."""
        self.contracts.validate("agent", "SkillInput", skill_input)
        candidates = skill_input["shareCandidates"]
        trust = {
            row["toActorId"]: row["trust"]
            for row in skill_input["relationships"]
            if row["fromNpcId"] == skill_input["npcId"]
        }
        candidate = next(
            (item for item in candidates if trust.get(item["recipientNpcId"], 0) >= 60), None
        )
        if not candidates:
            decision = {"decision": "withhold", "reason": "no_candidate"}
        elif skill_input["disclosureRisk"] >= 50:
            decision = {"decision": "withhold", "reason": "disclosure_risk"}
        elif skill_input["pressure"] >= 50:
            decision = {"decision": "withhold", "reason": "pressure"}
        elif candidate is None:
            decision = {"decision": "withhold", "reason": "low_trust"}
        else:
            decision = {"decision": "share", "candidate": candidate, "reason": "sufficient_trust"}
        output = {"skill": "social-decision", "decision": deepcopy(decision)}
        self.contracts.validate("agent", "SkillOutput", output)
        return output

    def respond(
        self, principal: NpcPrincipal, interview: Record, *, available: bool = True
    ) -> Record:
        context = self.context(principal, interview)
        if available:
            skill_input = {
                "skill": "social-decision",
                "contractVersion": 1,
                "sessionId": principal.session_id,
                "npcId": principal.npc_id,
                **{
                    key: context[key]
                    for key in ("shareCandidates", "relationships", "pressure", "disclosureRisk")
                },
            }
            decision = self.run_skill(skill_input)["decision"]
            presented = interview["presentedEvidence"]
            utterance = "확인된 기록부터 다시 대조해 보겠습니다."
            refs = []
            if presented is not None:
                utterance = "보여 주신 자료의 시각과 앞선 기록을 함께 확인해 보겠습니다."
                refs = [{"type": "evidence", "id": presented["id"]}]
            elif any(memory["kind"] == "transmitted" for memory in context["memories"]):
                utterance = "먼저 기록의 원출처를 확인하고 답하겠습니다."
        else:
            decision = {"decision": "withhold", "reason": "unavailable"}
            utterance = "지금은 답하기 어렵습니다. 확보한 자료는 수첩에서 다시 확인할 수 있습니다."
            refs = []
        result = {
            "sessionId": principal.session_id,
            "requestId": interview["requestId"],
            "npcId": principal.npc_id,
            "status": "proposed" if available else "fallback",
            "utterance": utterance,
            "basisRefs": refs,
            "decision": decision,
        }
        self.contracts.validate("agent", "InterviewResponse", result)
        return result

    def prepare_share(
        self,
        principal: NpcPrincipal,
        interview: Record,
        decision: Record,
        *,
        request_id: str,
        cause_id: str,
    ) -> Record | None:
        context = self.context(principal, interview)
        self.contracts.validate("agent", "Decision", decision)
        if decision["decision"] == "withhold":
            return None
        candidate = decision["candidate"]
        if candidate not in context["shareCandidates"]:
            raise ContractError("FORBIDDEN", "이 면담에서 허용된 전달 대상과 자료가 필요합니다.")
        call = {
            "name": "send_message",
            "arguments": {
                "sessionId": principal.session_id,
                "requestId": request_id,
                "causationEventId": cause_id,
                "candidate": deepcopy(candidate),
            },
        }
        if "stateVersion" in interview:
            call["arguments"]["expectedStateVersion"] = interview["stateVersion"]
        self.contracts.validate("mcp", "Call", call)
        return call

    def apply_approved_share(self, event: Record) -> bool:
        """Consume an event from the trusted game host, once for each source fragment and recipient."""
        self.contracts.validate("game", "SharedInformationEvent", event)
        if event["sessionId"] != self._seed["sessionId"]:
            raise ContractError("SESSION_MISMATCH", "현재 세션의 승인 이벤트가 필요합니다.")
        event_id = event["eventId"]
        if event_id in self._received:
            if self._received[event_id] != event:
                raise ContractError("REQUEST_CONFLICT", "이미 본 이벤트의 내용이 달라졌습니다.")
            return False

        payload = event["payload"]
        sender, recipient = payload["senderNpcId"], payload["recipientNpcId"]
        visibility = payload["visibility"]
        if (
            sender == recipient
            or sender not in self._seed["npcs"]
            or recipient not in self._seed["npcs"]
            or visibility["kind"] != "npc"
            or recipient not in visibility["npcIds"]
        ):
            raise ContractError("FORBIDDEN", "허용된 수신 기억에만 적용할 수 있습니다.")
        source = payload["originSourceRef"]
        key = (recipient, source["type"], source["id"], payload["fragmentId"])
        if key in self._deliveries:
            self._received[event_id] = deepcopy(event)
            return False

        memory = {
            "memoryId": f"received-{uuid5(NAMESPACE_URL, event['sessionId'] + '/' + event_id)}",
            "ownerNpcId": recipient,
            "caseId": self._seed["caseId"],
            "sourceActorId": sender,
            "kind": "transmitted",
            "direct": False,
            "summary": payload["summary"],
            "originSourceRef": deepcopy(source),
            "gameMinute": event["gameMinute"],
            "receivedEventId": event_id,
            "visibility": {"kind": "npc", "npcIds": [recipient]},
        }
        self.contracts.validate("agent", "Memory", memory)
        self._seed["npcs"][recipient]["memories"].append(memory)
        self._received[event_id] = deepcopy(event)
        self._deliveries.add(key)
        return True
