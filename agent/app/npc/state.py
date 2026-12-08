"""Session-local NPC state. The game host supplies approved and scoped inputs."""

from collections.abc import Sequence
from copy import deepcopy
from dataclasses import asdict
from threading import RLock
from typing import NotRequired, TypedDict
from uuid import NAMESPACE_URL, uuid5

from .case_01 import (
    BELIEF_REVISIONS,
    CASE_ID,
    CASE_VERSION,
    FINDING_SOURCES,
    PROFILES,
    START_MINUTE,
)
from .case_01_relationships import CASE_01_RELATIONSHIPS_V1
from .contracts import ContractError, Contracts, NpcPrincipal, Record, can_read
from .relationships import (
    RELATIONSHIP_POLICY_VERSION,
    RelationshipScores,
    RelationshipSignalKind,
    RelationshipState,
    VerifiedRelationshipSignal,
)
from .statements import scoped_statements

SNAPSHOT_VERSION = 2
RELATIONSHIP_SEED_VERSION = 1
_RELATIONSHIP_SEEDS = {1: CASE_01_RELATIONSHIPS_V1}
DIRECT_KINDS = {"direct", "conversation", "action_result"}
type DeliveryKey = tuple[str, str, str, str]


def _delivery_key(npc_id: str, source: Record, fragment: str) -> DeliveryKey:
    return (npc_id, source["type"], source["id"], fragment)


def _relationship_record(npc_id: str, target_id: str, scores: RelationshipScores) -> Record:
    return {"fromNpcId": npc_id, "toActorId": target_id, **asdict(scores)}


class Observation(TypedDict):
    """Host projection of what one NPC actually experienced in an approved event."""

    ownerNpcId: str
    fragmentId: str
    sourceActorId: str
    originSourceRef: Record
    visibility: Record
    kind: str
    summary: str
    importance: NotRequired[int]
    finding: NotRequired[str]


class NpcSession:
    """One investigation's NPC state, with authenticated reads and trusted host writes.

    The host must bind the principal, validate game actions and disclosure, and project
    the exact permitted fragments. Event and observation arguments stay on the server.
    """

    def __init__(
        self,
        session_id: str,
        case_version: str,
        *,
        contracts: Contracts | None = None,
        relationship_seed_version: int = RELATIONSHIP_SEED_VERSION,
        relationship_policy_version: int = RELATIONSHIP_POLICY_VERSION,
    ):
        self._contracts = contracts or Contracts()
        self._contracts.validate("core", "Id", session_id)
        self._contracts.validate("core", "Id", case_version)
        if case_version != CASE_VERSION:
            raise ContractError("STALE_STATE", "현재 사건 버전으로 NPC 세션을 초기화해야 합니다.")
        self._session_id = session_id
        self._case_version = case_version
        self._lock = RLock()
        self._profiles: dict[str, Record] = {}
        self._memories: dict[str, dict[str, Record]] = {}
        self._beliefs: dict[str, dict[str, Record]] = {}
        self._private_ids: set[str] = set()
        self._findings: dict[str, dict[str, str]] = {}
        self._journal: dict[str, Record] = {}
        self._deliveries: set[DeliveryKey] = set()
        self._share_senders: set[DeliveryKey] = set()
        self._received_shares: dict[DeliveryKey, str] = {}
        self._sequence = 0
        self._legacy_through_sequence = 0
        if (
            type(relationship_seed_version) is not int
            or relationship_seed_version not in _RELATIONSHIP_SEEDS
        ):
            raise ContractError("INVALID_REQUEST", "지원되는 초기 관계 버전이 필요합니다.")
        self._relationship_seed_version = relationship_seed_version
        try:
            self._relationships = RelationshipState(
                _RELATIONSHIP_SEEDS[relationship_seed_version],
                policy_version=relationship_policy_version,
            )
        except ValueError as exc:
            raise ContractError("INVALID_REQUEST", "지원되는 관계 정책 버전이 필요합니다.") from exc
        for npc_id, profile in PROFILES.items():
            self._seed_npc(npc_id, profile)

    def _seed_npc(self, npc_id: str, profile: Record) -> None:
        profile = deepcopy(profile)
        knowledge = profile.pop("knowledge")
        beliefs = profile.pop("beliefs")
        secrets = profile.pop("secrets")
        secret_rows = [
            {
                "secretId": f"secret-{npc_id}-{key}",
                "summary": summary,
                "disclosureConditions": conditions,
            }
            for key, summary, conditions in secrets
        ]
        self._private_ids.update(row["secretId"] for row in secret_rows)
        self._profiles[npc_id] = {"npcId": npc_id, **profile, "secrets": secret_rows}
        self._memories[npc_id] = {}
        self._findings[npc_id] = {}
        for key, kind, source, summary in knowledge:
            memory_id = f"initial-{npc_id}-{key}"
            source_id = f"account-{npc_id}-{key}"
            self._private_ids.update((memory_id, source_id))
            memory = self._memory(
                npc_id,
                memory_id,
                kind=kind,
                summary=summary,
                source_actor=source,
                source_ref={"type": "case_record", "id": source_id},
            )
            self._memories[npc_id][memory_id] = {
                "memory": memory,
                "importance": 50,
                "fragmentId": key,
                "sequence": None,
                "recordedAt": None,
            }
        self._beliefs[npc_id] = {}
        for belief_id, summary, basis in beliefs:
            belief = {
                "beliefId": belief_id,
                "ownerNpcId": npc_id,
                "summary": summary,
                "status": "held",
                "basisRefs": [{"type": "memory", "id": f"initial-{npc_id}-{key}"} for key in basis],
            }
            self._contracts.validate("agent", "Belief", belief)
            self._beliefs[npc_id][belief_id] = belief

    def _memory(
        self,
        npc_id: str,
        memory_id: str,
        *,
        kind: str,
        summary: str,
        source_actor: str,
        source_ref: Record,
        event: Record | None = None,
        visibility: Record | None = None,
    ) -> Record:
        memory = {
            "caseId": CASE_ID,
            "memoryId": memory_id,
            "ownerNpcId": npc_id,
            "kind": kind,
            "direct": kind in DIRECT_KINDS,
            "summary": summary,
            "sourceActorId": source_actor,
            "originSourceRef": source_ref,
            "gameMinute": START_MINUTE if event is None else event["gameMinute"],
            "receivedEventId": None if event is None else event["eventId"],
            "visibility": {"kind": "npc", "npcIds": [npc_id]} if visibility is None else visibility,
        }
        self._contracts.validate("agent", "Memory", memory)
        return memory

    def _check_session(self, session_id: str) -> None:
        if self._session_id != session_id:
            raise ContractError("SESSION_MISMATCH", "현재 조사 세션의 데이터가 필요합니다.")

    def require_owner(self, principal: NpcPrincipal, session_id: str, npc_id: str) -> None:
        """Require the authenticated session and NPC before accessing its state."""
        self._check_session(session_id)
        self._check_session(principal.session_id)
        if npc_id != principal.npc_id or npc_id not in self._profiles:
            raise ContractError("FORBIDDEN", "이 NPC의 상태를 읽을 권한이 없습니다.")

    def decision_state(self, principal: NpcPrincipal, *, session_id: str, npc_id: str) -> Record:
        """Owner-only projection for trusted decision hosts, including personal secrets."""
        self.require_owner(principal, session_id, npc_id)
        with self._lock:
            return {
                "profile": deepcopy(self._profiles[npc_id]),
                "beliefs": deepcopy(list(self._beliefs[npc_id].values())),
                "initialKnowledge": self.query_memories(
                    principal, session_id=session_id, npc_id=npc_id, initial_only=True
                ),
            }

    def change_refs(self, principal: NpcPrincipal) -> tuple:
        """Compare private state before and after approval without logging contents."""
        npc_id = principal.npc_id
        self.require_owner(principal, principal.session_id, npc_id)
        with self._lock:
            return (
                tuple(self._memories[npc_id]),
                deepcopy(self._beliefs[npc_id]),
                self._relationships.for_npc(npc_id),
            )

    def query_memories(
        self,
        principal: NpcPrincipal,
        *,
        session_id: str,
        npc_id: str,
        kind: str | None = None,
        source_ref: Record | None = None,
        min_importance: int = 0,
        initial_only: bool = False,
    ) -> list[Record]:
        """Return #5 Memory records. Initial records were known at the start minute."""
        self.require_owner(principal, session_id, npc_id)
        self._check_importance(min_importance)
        if source_ref is not None:
            self._contracts.validate("core", "SourceRef", source_ref)
        with self._lock:
            return deepcopy(
                [
                    row["memory"]
                    for row in self._memories[npc_id].values()
                    if can_read(row["memory"]["visibility"], npc_id)
                    and (kind is None or row["memory"]["kind"] == kind)
                    and (source_ref is None or row["memory"]["originSourceRef"] == source_ref)
                    and row["importance"] >= min_importance
                    and (not initial_only or row["sequence"] is None)
                ]
            )

    def memory_details(
        self, principal: NpcPrincipal, *, session_id: str, npc_id: str, memory_id: str
    ) -> Record:
        """Return one visible memory with its importance, fragment and acquisition metadata."""
        self.require_owner(principal, session_id, npc_id)
        with self._lock:
            row = self._memories[npc_id].get(memory_id)
            if row is None or not can_read(row["memory"]["visibility"], npc_id):
                raise ContractError("FORBIDDEN", "이 기억을 읽을 권한이 없습니다.")
            return deepcopy(row)

    def get_relationship(
        self, principal: NpcPrincipal, *, session_id: str, npc_id: str, target_actor_id: str
    ) -> Record:
        """Read one outgoing relationship for the authenticated NPC."""
        self.require_owner(principal, session_id, npc_id)
        self._contracts.validate("core", "Id", target_actor_id)
        with self._lock:
            scores = self._relationships.get(npc_id, target_actor_id)
            if scores is None:
                raise ContractError("FORBIDDEN", "해당 방향의 관계를 읽을 수 없습니다.")
            return _relationship_record(npc_id, target_actor_id, scores)

    def context(
        self,
        principal: NpcPrincipal,
        interview: Record,
        *,
        relationships: Sequence[Record] = (),
        share_candidates: Sequence[Record] = (),
        statement_candidates: Sequence[Record] | None = None,
        pressure: int = 0,
        disclosure_risk: int = 0,
    ) -> Record:
        """Compose #5 NpcContext from owner state and pre-authorized host inputs."""
        self._contracts.validate("agent", "InterviewContext", interview)
        session_id, npc_id = interview["sessionId"], interview["npcId"]
        self.require_owner(principal, session_id, npc_id)
        presented = interview["presentedEvidence"]
        action = interview["action"]
        if (
            interview["caseId"] != CASE_ID
            or interview.get("caseVersion", self._case_version) != self._case_version
            or action["npcId"] != npc_id
            or action.get("evidenceId") != (None if presented is None else presented["id"])
            or any(turn["sourceId"] != npc_id for turn in interview["previousTurns"])
        ):
            raise ContractError("FORBIDDEN", "현재 면담에 허용된 자료만 사용할 수 있습니다.")
        with self._lock:
            profile = self._profiles[npc_id]
            current = [
                _relationship_record(npc_id, target_id, scores)
                for target_id, scores in self._relationships.for_npc(npc_id).items()
            ]
            for row in relationships:
                self._contracts.validate("agent", "Relationship", row)
                if row not in current:
                    raise ContractError("FORBIDDEN", "현재 세션의 관계만 사용할 수 있습니다.")
            value = {
                "interview": deepcopy(interview),
                "profile": {
                    field: deepcopy(profile[field]) for field in ("npcId", "traits", "goals")
                },
                "memories": self.query_memories(principal, session_id=session_id, npc_id=npc_id),
                "beliefs": deepcopy(list(self._beliefs[npc_id].values())),
                "relationships": current,
                "shareCandidates": deepcopy(list(share_candidates)),
                "pressure": pressure,
                "disclosureRisk": disclosure_risk,
            }
            if statement_candidates is not None:
                value["statementCandidates"] = deepcopy(list(statement_candidates))
            self._contracts.validate("agent", "NpcContext", value)
            scoped_statements(npc_id, value["interview"], value)
            value["shareCandidates"] = self.eligible_share_candidates(
                principal, session_id, value["shareCandidates"]
            )
            return value

    def eligible_share_candidates(
        self, principal: NpcPrincipal, session_id: str, candidates: Sequence[Record]
    ) -> list[Record]:
        """Filter host-projected candidates using the NPC's current share history."""
        npc_id = principal.npc_id
        self.require_owner(principal, session_id, npc_id)
        with self._lock:
            eligible = []
            for candidate in candidates:
                self._contracts.validate("agent", "ShareCandidate", candidate)
                recipient = candidate["recipientNpcId"]
                source, fragment = candidate["sourceRef"], candidate["fragmentId"]
                self._check_transfer(npc_id, recipient, source)
                self._check_share_origin(source)
                target = _delivery_key(recipient, source, fragment)
                if self._already_shared(target):
                    continue
                incoming = self._received_shares.get(_delivery_key(npc_id, source, fragment))
                if incoming is not None:
                    scope = self._journal[incoming]["event"]["payload"]["visibility"]
                    if not can_read(scope, recipient):
                        continue
                elif not self._can_originate_share(npc_id, source, fragment):
                    continue
                eligible.append(candidate)
            return deepcopy(eligible)

    @staticmethod
    def _check_importance(importance: int) -> None:
        if type(importance) is not int or not 0 <= importance <= 100:
            raise ContractError("INVALID_REQUEST", "기억 중요도는 0부터 100까지의 정수여야 합니다.")

    def _check_source(self, source: Record) -> None:
        self._contracts.validate("core", "SourceRef", source)
        if source["type"] == "case_record" or source["id"] in self._private_ids:
            raise ContractError("FORBIDDEN", "이 출처를 세션 기억에 추가할 수 없습니다.")

    def _check_transfer(self, sender: str, recipient: str, source: Record) -> None:
        self._check_source(source)
        if sender == recipient or sender not in self._profiles or recipient not in self._profiles:
            raise ContractError("FORBIDDEN", "허용된 NPC 간 전달만 처리할 수 있습니다.")

    def _check_share_origin(self, source: Record) -> None:
        """A receipt cannot replace the canonical origin of the information it carried."""
        source_id = source["id"]
        if source["type"] == "event":
            entry = self._journal.get(source_id)
            if entry is not None and entry["event"]["type"] == "information_shared":
                raise ContractError("FORBIDDEN", "전달 사건을 새 원출처로 사용할 수 없습니다.")
        if source["type"] == "memory":
            for memories in self._memories.values():
                if source_id in memories and memories[source_id]["memory"]["kind"] == "transmitted":
                    raise ContractError("FORBIDDEN", "전달 기억을 새 원출처로 사용할 수 없습니다.")

    def _share_knowledge(self, sender: str, source: Record, fragment: str) -> tuple[bool, bool]:
        indirect = independent = False
        for row in self._memories[sender].values():
            memory = row["memory"]
            if memory["originSourceRef"] != source:
                continue
            if memory["kind"] == "transmitted":
                indirect = True
            elif row["fragmentId"] == fragment and (
                memory["direct"] or memory["kind"] == "official_record"
            ):
                independent = True
        return indirect, independent

    def _can_originate_share(self, sender: str, source: Record, fragment: str) -> bool:
        if _delivery_key(sender, source, fragment) in self._deliveries:
            return False
        if source["type"] == "memory":
            row = self._memories[sender].get(source["id"])
            if row is None or not can_read(row["memory"]["visibility"], sender):
                return False
        indirect, independent = self._share_knowledge(sender, source, fragment)
        return not indirect or independent

    def _already_shared(self, delivery: DeliveryKey) -> bool:
        return delivery in self._deliveries or delivery in self._share_senders

    def _check_relay(self, event: Record) -> None:
        payload = event["payload"]
        sender = payload["senderNpcId"]
        source, fragment = payload["originSourceRef"], payload["fragmentId"]
        self._check_share_origin(source)
        cause = event.get("causationEventId")
        if cause == event["eventId"]:
            raise ContractError("FORBIDDEN", "전달 사건은 자기 자신을 원인으로 참조할 수 없습니다.")
        parent = self._journal.get(cause)
        incoming = self._received_shares.get(_delivery_key(sender, source, fragment))
        if parent is None or parent["event"]["type"] != "information_shared":
            if not self._can_originate_share(sender, source, fragment):
                raise ContractError("FORBIDDEN", "재전달에는 승인된 수신 사건이 필요합니다.")
            return

        original = parent["event"]["payload"]
        parent_delivery = _delivery_key(sender, original["originSourceRef"], original["fragmentId"])
        if self._received_shares.get(parent_delivery) != cause:
            raise ContractError(
                "FORBIDDEN", "발신자가 받은 승인 전달 사건만 원인으로 사용할 수 있습니다."
            )
        if incoming is None and (
            source != original["originSourceRef"] or fragment != original["fragmentId"]
        ):
            # A received message may trigger sharing a separately observed fragment.
            _, independent = self._share_knowledge(sender, source, fragment)
            if independent and self._can_originate_share(sender, source, fragment):
                return
        if (
            incoming != cause
            or payload["summary"] != original["summary"]
            or not set(payload["visibility"]["npcIds"]) <= set(original["visibility"]["npcIds"])
        ):
            raise ContractError("FORBIDDEN", "재전달은 원출처·발췌·공개 범위를 유지해야 합니다.")

    def _shared_observation(self, event: Record) -> Observation:
        payload = event["payload"]
        sender, recipient = payload["senderNpcId"], payload["recipientNpcId"]
        source = payload["originSourceRef"]
        self._check_transfer(sender, recipient, source)
        if payload["visibility"]["kind"] != "npc" or not can_read(payload["visibility"], recipient):
            raise ContractError("FORBIDDEN", "허용된 수신 기억에만 적용할 수 있습니다.")
        return {
            "ownerNpcId": recipient,
            "fragmentId": payload["fragmentId"],
            "sourceActorId": sender,
            "originSourceRef": source,
            "visibility": {"kind": "npc", "npcIds": [recipient]},
            "kind": "transmitted",
            "summary": payload["summary"],
        }

    def _prepare_observation(self, event: Record, observation: Observation) -> Record:
        required = Observation.__required_keys__
        if (
            not isinstance(observation, dict)
            or not required <= observation.keys()
            or observation.keys() - required - Observation.__optional_keys__
        ):
            raise ContractError("INVALID_REQUEST", "기억 관찰 입력의 필드가 올바르지 않습니다.")
        npc_id = observation["ownerNpcId"]
        self._contracts.validate("core", "Id", npc_id)
        self._contracts.validate("core", "Id", observation["fragmentId"])
        if npc_id not in self._profiles:
            raise ContractError("FORBIDDEN", "이 NPC에게 기억을 추가할 수 없습니다.")
        importance = observation.get("importance", 50)
        self._check_importance(importance)
        source = observation["originSourceRef"]
        self._check_source(source)
        identity = f"{self._session_id}/{event['eventId']}/{npc_id}/{observation['fragmentId']}"
        kind = observation["kind"]
        if not isinstance(kind, str):
            raise ContractError("INVALID_REQUEST", "기억 유형이 올바르지 않습니다.")
        visibility = observation["visibility"]
        self._contracts.validate("core", "Visibility", visibility)
        memory = self._memory(
            npc_id,
            f"memory-{uuid5(NAMESPACE_URL, identity)}",
            kind=kind,
            summary=observation["summary"],
            source_actor=observation["sourceActorId"],
            source_ref=source,
            event=event,
            visibility=visibility,
        )
        if not can_read(visibility, npc_id):
            raise ContractError("FORBIDDEN", "이 NPC에게 허용된 관찰만 기록할 수 있습니다.")
        if source["type"] == "memory" and kind != "transmitted":
            if source["id"] not in self._memories[npc_id]:
                raise ContractError("FORBIDDEN", "자신의 기존 기억만 출처로 사용할 수 있습니다.")
        if event["type"] == "player_action_applied":
            action = event["payload"]["action"]
            if action["type"] == "present_evidence" and kind == "official_record":
                if action["npcId"] != npc_id or source != {
                    "type": "evidence",
                    "id": action["evidenceId"],
                }:
                    raise ContractError(
                        "FORBIDDEN", "제시된 증거는 승인된 수신자만 기억할 수 있습니다."
                    )
        if kind == "transmitted" and event["type"] != "information_shared":
            if memory["sourceActorId"] in self._profiles:
                raise ContractError(
                    "FORBIDDEN", "NPC 발신 정보에는 승인된 전달 이벤트가 필요합니다."
                )
        if "finding" in observation:
            self._check_finding(event, memory, observation["finding"])
        return {
            "memory": memory,
            "importance": importance,
            "fragmentId": observation["fragmentId"],
            "sequence": event["sequence"],
            "recordedAt": event["recordedAt"],
        }

    def _check_finding(self, event: Record, memory: Record, finding: str) -> None:
        action = event["payload"].get("action", {})
        evidence_id = FINDING_SOURCES.get(finding) if isinstance(finding, str) else None
        if (
            evidence_id is None
            or event["type"] != "player_action_applied"
            or action.get("type") != "present_evidence"
            or action.get("npcId") != memory["ownerNpcId"]
            or action.get("evidenceId") != evidence_id
            or memory["kind"] != "official_record"
            or memory["originSourceRef"] != {"type": "evidence", "id": evidence_id}
        ):
            raise ContractError("FORBIDDEN", "해당 NPC에게 제시가 승인된 공식 반증이 필요합니다.")

    @staticmethod
    def _record_finding(
        npc_id: str,
        finding: str,
        memory_id: str,
        findings: dict[str, dict[str, str]],
        beliefs: dict[str, dict[str, Record]],
    ) -> None:
        known = findings[npc_id]
        known.setdefault(finding, memory_id)
        for (owner, belief_id), (required, summary) in BELIEF_REVISIONS.items():
            if owner != npc_id or not all(item in known for item in required):
                continue
            belief = beliefs[npc_id][belief_id]
            if belief["status"] == "held":
                beliefs[npc_id][belief_id] = {
                    **belief,
                    "summary": summary,
                    "status": "revised",
                    "basisRefs": [{"type": "memory", "id": known[item]} for item in required],
                }

    def _check_relationship_signal(self, event: Record, signal: VerifiedRelationshipSignal) -> None:
        kind = signal.kind
        if event["type"] == "information_shared":
            payload = event["payload"]
            origin = _delivery_key(
                payload["recipientNpcId"], payload["originSourceRef"], payload["fragmentId"]
            )
            if (
                kind is RelationshipSignalKind.HELPFUL_SHARE
                and signal.from_npc_id == payload["recipientNpcId"]
                and signal.to_actor_id == payload["senderNpcId"]
                and signal.occurrence_id == "/".join(origin[1:])
            ):
                return
        elif kind is RelationshipSignalKind.OBSERVED_THREAT:
            if event["type"] in {"player_action_applied", "npc_action_applied"}:
                if signal.to_actor_id in self._profiles:
                    return
        elif event["type"] == "player_action_applied" and kind in {
            RelationshipSignalKind.PROMISE_KEPT,
            RelationshipSignalKind.PROMISE_BROKEN,
            RelationshipSignalKind.REPEATED_PRESSURE,
        }:
            action = event["payload"]["action"]
            allowed_actions = (
                {"question", "persuade"}
                if kind is RelationshipSignalKind.REPEATED_PRESSURE
                else {"question", "persuade", "present_evidence", "end_interview"}
            )
            if (
                action["type"] in allowed_actions
                and action.get("npcId") == signal.from_npc_id
                and signal.to_actor_id == "investigator"
            ):
                return
        raise ContractError("FORBIDDEN", "승인 사건의 대상과 일치하는 관계 신호가 필요합니다.")

    def apply_game_event(
        self,
        event: Record,
        observations: list[Observation] | None = None,
        *,
        relationship_signals: Sequence[VerifiedRelationshipSignal] = (),
    ) -> bool:
        """Apply an approved event and server-verified projections atomically.

        New events must arrive in server sequence order. Sequences may have gaps because
        the host can omit events without NPC effects. The return value indicates whether
        a memory was added. A processed duplicate transfer still advances the checkpoint.
        Helpful-share signals use the occurrence ID "{sourceType}/{sourceId}/{fragmentId}".
        """
        event = deepcopy(event)
        observations = deepcopy([] if observations is None else observations)
        self._contracts.validate_npc_event(event)
        self._check_session(event["sessionId"])
        if not isinstance(observations, list):
            raise ContractError("INVALID_REQUEST", "기억 관찰은 목록으로 제공해야 합니다.")
        if not isinstance(relationship_signals, Sequence) or isinstance(
            relationship_signals, (str, bytes, bytearray)
        ):
            raise ContractError(
                "INVALID_REQUEST", "관계 신호는 순서가 있는 목록으로 제공해야 합니다."
            )
        signals = tuple(relationship_signals)
        signal_rows = []
        for signal in signals:
            if not isinstance(signal, VerifiedRelationshipSignal) or not isinstance(
                signal.kind, RelationshipSignalKind
            ):
                raise ContractError("INVALID_REQUEST", "검증된 관계 신호가 필요합니다.")
            self._contracts.validate("core", "Id", signal.from_npc_id)
            self._contracts.validate("core", "Id", signal.to_actor_id)
            if not isinstance(signal.occurrence_id, str) or not signal.occurrence_id.strip():
                raise ContractError("INVALID_REQUEST", "관계 신호의 발생 식별자가 필요합니다.")
            signal_rows.append({**asdict(signal), "kind": signal.kind.value})

        entry = {"event": event, "observations": observations}
        if signal_rows:
            entry["relationshipSignals"] = signal_rows
        with self._lock:
            event_id = event["eventId"]
            existing = self._journal.get(event_id)
            if existing is not None:
                if existing != entry:
                    raise ContractError(
                        "REQUEST_CONFLICT", "이미 처리한 이벤트의 입력이 달라졌습니다."
                    )
                return False
            if event["sequence"] <= self._sequence:
                raise ContractError("STALE_STATE", "이벤트 순번이 이미 처리한 지점보다 앞섭니다.")
            legacy = event["sequence"] <= self._legacy_through_sequence
            if legacy and signals:
                raise ContractError(
                    "INVALID_REQUEST", "이전 저장 사건에는 관계 효과를 추가할 수 없습니다."
                )
            for signal in signals:
                self._check_relationship_signal(event, signal)

            sharing = event["type"] == "information_shared"
            relay_authorized = True
            if sharing:
                if observations:
                    raise ContractError(
                        "INVALID_REQUEST", "전달 이벤트는 승인된 발췌만 기록합니다."
                    )
                observations = [self._shared_observation(event)]
                try:
                    self._check_relay(event)
                except ContractError:
                    if not legacy:
                        raise
                    # V1 retained the memory even when the chain cannot authorize another relay.
                    relay_authorized = False
            elif event["type"] == "player_action_applied":
                action = event["payload"]["action"]
                if action["type"] in {"question", "persuade", "promise"}:
                    npc_id = action["npcId"]
                    observations = [
                        {
                            "ownerNpcId": npc_id,
                            "fragmentId": "player-dialogue",
                            "sourceActorId": "investigator",
                            "originSourceRef": {"type": "event", "id": event_id},
                            "visibility": {"kind": "npc", "npcIds": [npc_id]},
                            "kind": "conversation",
                            "summary": action["text"],
                        },
                        *observations,
                    ]
            rows = [self._prepare_observation(event, row) for row in observations]
            memory_ids = {row["memory"]["memoryId"] for row in rows}
            if len(memory_ids) != len(rows):
                raise ContractError(
                    "REQUEST_CONFLICT", "같은 대상과 발췌가 한 이벤트에 중복됩니다."
                )

            accepted = []
            deliveries: set[DeliveryKey] = set()
            for observation, row in zip(observations, rows, strict=True):
                memory = row["memory"]
                npc_id, source = memory["ownerNpcId"], memory["originSourceRef"]
                if memory["kind"] == "transmitted":
                    delivery = _delivery_key(npc_id, source, row["fragmentId"])
                    if delivery in self._deliveries or (
                        sharing and not legacy and delivery in self._share_senders
                    ):
                        continue
                    deliveries.add(delivery)
                accepted.append((observation, row))

            relationships = self._relationships
            if signals and (not sharing or accepted):
                try:
                    relationships = relationships.with_verified_signals(signals)
                except ValueError as exc:
                    raise ContractError(
                        "INVALID_REQUEST", "관계 신호를 적용할 수 없습니다."
                    ) from exc

            findings, beliefs = self._findings, self._beliefs
            if any("finding" in observation for observation, _ in accepted):
                findings, beliefs = deepcopy(findings), deepcopy(beliefs)
                for observation, row in accepted:
                    if "finding" in observation:
                        memory = row["memory"]
                        self._record_finding(
                            memory["ownerNpcId"],
                            observation["finding"],
                            memory["memoryId"],
                            findings,
                            beliefs,
                        )

            for _, row in accepted:
                memory = row["memory"]
                npc_id = memory["ownerNpcId"]
                self._memories[npc_id][memory["memoryId"]] = row
            if sharing and accepted:
                payload = event["payload"]
                source, fragment = payload["originSourceRef"], payload["fragmentId"]
                delivery = _delivery_key(payload["recipientNpcId"], source, fragment)
                self._share_senders.add(_delivery_key(payload["senderNpcId"], source, fragment))
                if relay_authorized:
                    self._received_shares[delivery] = event_id
            self._deliveries.update(deliveries)
            self._findings, self._beliefs = findings, beliefs
            self._relationships = relationships
            self._journal[event_id] = entry
            self._sequence = event["sequence"]
            return bool(accepted)

    def snapshot(self) -> Record:
        """Private JSON payload for #7 to save atomically with its session cursor."""
        with self._lock:
            return {
                "snapshotVersion": SNAPSHOT_VERSION,
                "sessionId": self._session_id,
                "caseId": CASE_ID,
                "caseVersion": self._case_version,
                "relationshipPolicyVersion": self._relationships.policy_version,
                "relationshipSeedVersion": self._relationship_seed_version,
                "legacyThroughSequence": self._legacy_through_sequence,
                "lastSequence": self._sequence,
                "entries": deepcopy(list(self._journal.values())),
            }

    @classmethod
    def restore(
        cls,
        snapshot: Record,
        *,
        session_id: str,
        case_version: str,
        contracts: Contracts | None = None,
    ) -> "NpcSession":
        """Restore only a snapshot loaded by the host for the expected session and case."""
        fields = {
            "snapshotVersion",
            "sessionId",
            "caseId",
            "caseVersion",
            "lastSequence",
            "entries",
        }
        version = snapshot.get("snapshotVersion") if isinstance(snapshot, dict) else None
        if version == SNAPSHOT_VERSION:
            fields |= {
                "relationshipPolicyVersion",
                "relationshipSeedVersion",
                "legacyThroughSequence",
            }
        if (
            not isinstance(snapshot, dict)
            or snapshot.keys() != fields
            or type(version) is not int
            or version not in {1, SNAPSHOT_VERSION}
            or type(snapshot["lastSequence"]) is not int
            or snapshot["lastSequence"] < 0
            or not isinstance(snapshot["entries"], list)
        ):
            raise ContractError("INVALID_REQUEST", "지원되는 NPC 세션 저장 형식이 필요합니다.")
        if snapshot["sessionId"] != session_id:
            raise ContractError("SESSION_MISMATCH", "현재 조사 세션의 저장 데이터가 필요합니다.")
        if (
            snapshot["caseId"] != CASE_ID
            or snapshot["caseVersion"] != case_version
            or case_version != CASE_VERSION
        ):
            raise ContractError("STALE_STATE", "사건 버전과 일치하는 저장 데이터가 필요합니다.")
        legacy = snapshot.get("legacyThroughSequence", snapshot["lastSequence"])
        if type(legacy) is not int or not 0 <= legacy <= snapshot["lastSequence"]:
            raise ContractError(
                "INVALID_REQUEST", "저장된 이전 사건의 처리 위치가 올바르지 않습니다."
            )
        session = cls(
            session_id,
            case_version,
            contracts=contracts,
            relationship_seed_version=snapshot.get("relationshipSeedVersion", 1),
            relationship_policy_version=snapshot.get("relationshipPolicyVersion", 1),
        )
        session._legacy_through_sequence = legacy
        for entry in snapshot["entries"]:
            if (
                not isinstance(entry, dict)
                or not (
                    entry.keys() == {"event", "observations"}
                    or (
                        version == SNAPSHOT_VERSION
                        and entry.keys() == {"event", "observations", "relationshipSignals"}
                    )
                )
                or not isinstance(entry["observations"], list)
            ):
                raise ContractError(
                    "INVALID_REQUEST", "저장된 NPC 이벤트 입력이 올바르지 않습니다."
                )
            raw_signals = entry.get("relationshipSignals", [])
            if not isinstance(raw_signals, list):
                raise ContractError(
                    "INVALID_REQUEST", "저장된 관계 신호의 형식이 올바르지 않습니다."
                )
            try:
                signals = [
                    VerifiedRelationshipSignal(
                        **{**row, "kind": RelationshipSignalKind(row["kind"])}
                    )
                    for row in raw_signals
                ]
            except (KeyError, TypeError, ValueError) as exc:
                raise ContractError(
                    "INVALID_REQUEST", "저장된 관계 신호가 올바르지 않습니다."
                ) from exc
            session.apply_game_event(
                entry["event"], entry["observations"], relationship_signals=signals
            )
        restored = session.snapshot()
        if version == 1:
            restored = {field: restored[field] for field in fields}
        restored["snapshotVersion"] = version
        if restored != snapshot or (
            legacy and all(row["event"]["sequence"] != legacy for row in session._journal.values())
        ):
            raise ContractError(
                "INVALID_REQUEST", "저장된 NPC 이벤트와 처리 위치가 일치하지 않습니다."
            )
        return session
