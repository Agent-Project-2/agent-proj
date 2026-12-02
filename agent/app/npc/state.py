"""Session-local NPC state. The game host supplies approved and scoped inputs."""

from collections.abc import Sequence
from copy import deepcopy
from threading import RLock
from typing import NotRequired, TypedDict
from uuid import NAMESPACE_URL, uuid5

from .case_01 import BELIEF_REVISIONS, CASE_ID, FINDING_SOURCES, PROFILES, START_MINUTE
from .contracts import ContractError, Contracts, NpcPrincipal, Record, can_read

SNAPSHOT_VERSION = 1
DIRECT_KINDS = {"direct", "conversation", "action_result"}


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

    def __init__(self, session_id: str, case_version: str, *, contracts: Contracts | None = None):
        self._contracts = contracts or Contracts()
        self._contracts.validate("core", "Id", session_id)
        self._contracts.validate("core", "Id", case_version)
        self._session_id = session_id
        self._case_version = case_version
        self._lock = RLock()
        self._profiles: dict[str, Record] = {}
        self._memories: dict[str, dict[str, Record]] = {}
        self._beliefs: dict[str, dict[str, Record]] = {}
        self._private_ids: set[str] = set()
        self._findings: dict[str, dict[str, str]] = {}
        self._journal: dict[str, Record] = {}
        self._deliveries: set[tuple[str, str, str, str]] = set()
        self._sequence = 0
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

    def _check_owner(self, principal: NpcPrincipal, session_id: str, npc_id: str) -> None:
        self._check_session(session_id)
        self._check_session(principal.session_id)
        if npc_id != principal.npc_id or npc_id not in self._profiles:
            raise ContractError("FORBIDDEN", "이 NPC의 상태를 읽을 권한이 없습니다.")

    def decision_state(self, principal: NpcPrincipal, *, session_id: str, npc_id: str) -> Record:
        """Owner-only projection for trusted decision hosts, including personal secrets."""
        self._check_owner(principal, session_id, npc_id)
        with self._lock:
            return {
                "profile": deepcopy(self._profiles[npc_id]),
                "beliefs": deepcopy(list(self._beliefs[npc_id].values())),
                "initialKnowledge": self.query_memories(
                    principal, session_id=session_id, npc_id=npc_id, initial_only=True
                ),
            }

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
        self._check_owner(principal, session_id, npc_id)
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
        self._check_owner(principal, session_id, npc_id)
        with self._lock:
            row = self._memories[npc_id].get(memory_id)
            if row is None or not can_read(row["memory"]["visibility"], npc_id):
                raise ContractError("FORBIDDEN", "이 기억을 읽을 권한이 없습니다.")
            return deepcopy(row)

    def context(
        self,
        principal: NpcPrincipal,
        interview: Record,
        *,
        relationships: Sequence[Record] = (),
        share_candidates: Sequence[Record] = (),
        pressure: int = 0,
        disclosure_risk: int = 0,
    ) -> Record:
        """Compose #5 NpcContext from owner state and pre-authorized host inputs."""
        self._contracts.validate("agent", "InterviewContext", interview)
        session_id, npc_id = interview["sessionId"], interview["npcId"]
        self._check_owner(principal, session_id, npc_id)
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
            value = {
                "interview": deepcopy(interview),
                "profile": {
                    field: deepcopy(profile[field]) for field in ("npcId", "traits", "goals")
                },
                "memories": self.query_memories(principal, session_id=session_id, npc_id=npc_id),
                "beliefs": deepcopy(list(self._beliefs[npc_id].values())),
                "relationships": deepcopy(list(relationships)),
                "shareCandidates": deepcopy(list(share_candidates)),
                "pressure": pressure,
                "disclosureRisk": disclosure_risk,
            }
            self._contracts.validate("agent", "NpcContext", value)
            if any(row["fromNpcId"] != npc_id for row in value["relationships"]):
                raise ContractError("FORBIDDEN", "이 NPC의 관계만 사용할 수 있습니다.")
            for candidate in value["shareCandidates"]:
                self._check_transfer(npc_id, candidate["recipientNpcId"], candidate["sourceRef"])
            return value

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

    def _record_finding(self, npc_id: str, finding: str, memory_id: str) -> None:
        known = self._findings[npc_id]
        known.setdefault(finding, memory_id)
        for (owner, belief_id), (required, summary) in BELIEF_REVISIONS.items():
            if owner != npc_id or not all(item in known for item in required):
                continue
            belief = self._beliefs[npc_id][belief_id]
            if belief["status"] == "held":
                self._beliefs[npc_id][belief_id] = {
                    **belief,
                    "summary": summary,
                    "status": "revised",
                    "basisRefs": [{"type": "memory", "id": known[item]} for item in required],
                }

    def apply_game_event(
        self, event: Record, observations: list[Observation] | None = None
    ) -> bool:
        """Apply a trusted #5 GameEvent and its permitted observations atomically.

        New events must arrive in server sequence order. Sequences may have gaps because
        the host can omit events without NPC effects. The return value indicates whether
        a memory was added. A processed duplicate transfer still advances the checkpoint.
        """
        event = deepcopy(event)
        observations = deepcopy([] if observations is None else observations)
        self._contracts.validate("game", "GameEvent", event)
        self._check_session(event["sessionId"])
        if not isinstance(observations, list):
            raise ContractError("INVALID_REQUEST", "기억 관찰은 목록으로 제공해야 합니다.")
        entry = {"event": event, "observations": observations}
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
            if event["type"] == "information_shared":
                if observations:
                    raise ContractError(
                        "INVALID_REQUEST", "전달 이벤트는 승인된 발췌만 기록합니다."
                    )
                observations = [self._shared_observation(event)]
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

            added = False
            for observation, row in zip(observations, rows, strict=True):
                memory = row["memory"]
                npc_id, source = memory["ownerNpcId"], memory["originSourceRef"]
                if memory["kind"] == "transmitted":
                    delivery = (npc_id, source["type"], source["id"], row["fragmentId"])
                    if delivery in self._deliveries:
                        continue
                    self._deliveries.add(delivery)
                self._memories[npc_id][memory["memoryId"]] = row
                if "finding" in observation:
                    self._record_finding(npc_id, observation["finding"], memory["memoryId"])
                added = True
            self._journal[event_id] = entry
            self._sequence = event["sequence"]
            return added

    def snapshot(self) -> Record:
        """Private JSON payload for #7 to save atomically with its session cursor."""
        with self._lock:
            return {
                "snapshotVersion": SNAPSHOT_VERSION,
                "sessionId": self._session_id,
                "caseId": CASE_ID,
                "caseVersion": self._case_version,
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
        if (
            not isinstance(snapshot, dict)
            or snapshot.keys() != fields
            or type(snapshot["snapshotVersion"]) is not int
            or snapshot["snapshotVersion"] != SNAPSHOT_VERSION
            or type(snapshot["lastSequence"]) is not int
            or not isinstance(snapshot["entries"], list)
        ):
            raise ContractError("INVALID_REQUEST", "지원되는 NPC 세션 저장 형식이 필요합니다.")
        if snapshot["sessionId"] != session_id:
            raise ContractError("SESSION_MISMATCH", "현재 조사 세션의 저장 데이터가 필요합니다.")
        if snapshot["caseId"] != CASE_ID or snapshot["caseVersion"] != case_version:
            raise ContractError("STALE_STATE", "사건 버전과 일치하는 저장 데이터가 필요합니다.")
        session = cls(session_id, case_version, contracts=contracts)
        for entry in snapshot["entries"]:
            if (
                not isinstance(entry, dict)
                or entry.keys() != {"event", "observations"}
                or not isinstance(entry["observations"], list)
            ):
                raise ContractError(
                    "INVALID_REQUEST", "저장된 NPC 이벤트 입력이 올바르지 않습니다."
                )
            session.apply_game_event(entry["event"], entry["observations"])
        if session.snapshot() != snapshot:
            raise ContractError(
                "INVALID_REQUEST", "저장된 NPC 이벤트와 처리 위치가 일치하지 않습니다."
            )
        return session
