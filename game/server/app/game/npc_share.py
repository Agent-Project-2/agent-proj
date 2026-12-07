"""NPC 정보 전달의 게임 측 호스트 함수(#82, TodoList 3-21, 초안).

A의 `NpcTools`(agent/app/mcp/npc_tools.py)가 호출하는 `share_candidates`·`request_share`의 게임 측
구현이다. 인계 문서(docs/npc-tools-handoff.md "B #82 서버 연결")의 순서를 따른다.

- **후보.** 공유할 수 있는 발췌(fragment)는 서버가 정한다. 실제 발췌 데이터(E09 등)는 #73 합의 전이라
  `FragmentSource`로 주입받고, 주입이 없으면 빈 목록이다. TODO(#73): 사건 원본의 발췌·권한으로 교체한다.
- **요청 처리 순서(#61 1절).** 형식·허용 목록 → 세션 → 원인 이벤트 → 요청 기록(중복 판별) → 상태 전제
  (`STALE_STATE`) → 신규 요청에만 `may_share()` → 서버 발췌 재확인 → 실행 조건(도달 가능) → 승인.
  형식·세션·원인 오류는 요청 기록에 남기지 않는다. 그 뒤의 거절과 승인은 남겨 같은 ID에 같은 결과를 준다.
- **중복 키.** `(sessionId, NPC, requestId)`. `GameSession`의 주체별 요청 기록을 `npc:<npcId>` 주체로
  재사용하고, 경로는 MCP 도구와 같은 `tool:send_message`다.
- **실행 조건.** 기본은 두 NPC가 지금 같은 장소에 있는지다(`same_location`). case-01 일정에서는 네 주민이
  서로 다른 장소에 고정돼 있어 기본 규칙으로는 승인되는 전달이 없다. 원격 전달 허용 여부는 A와 정한다.
- **승인 이벤트.** 계약 `SharedInformationEvent`를 공개 이벤트(`PublicSession.events`)가 아닌 서버 전용
  NPC 이벤트 목록에 남긴다. 조사관에게 보이지 않으므로 공개 `stateVersion`은 올리지 않는다.
  `payload.visibility`는 수신 NPC만 담는다. A의 재전달 검증이 하위 전달의 공개 범위를 상위 범위의
  부분집합으로 제한하기 때문이다(계약 예시와 같다). 발신 NPC는 receipt로 결과를 안다.
  이벤트 ID(`ev-share-N`)·순번은 이 목록 안의 값이다. TODO(2-7): 서버 `GameEvent` 순번으로 통합한다.

세션 내부 상태(`_state`·`_receipts`·`_replay_conflicts`)를 직접 쓴다. 선행 PR(#103~#105)과 충돌을
줄이려고 `GameSession`을 고치지 않은 초안이며, 병합 뒤 `GameSession` 메서드로 옮긴다.
"""

import copy
import json
from collections.abc import Callable, Sequence
from datetime import UTC, datetime
from typing import Any, TypedDict

from app.game.schedule import placement_at
from app.game.session import GameSession, error, is_id

SEND_MESSAGE_OPERATION = "tool:send_message"
NPC_EVENTS_KEY = "npcEvents"
SOURCE_TYPES = frozenset({"evidence", "statement", "memory", "case_record", "event"})
MAX_SHARE_SUMMARY_LENGTH = 600
SHARE_MESSAGES = {
    "FORBIDDEN": "전달할 수 있는 정보가 아닙니다.",
    "NOT_HERE": "상대 주민과 같은 장소에 있어야 전달할 수 있습니다.",
}


class ShareFragment(TypedDict):
    """서버가 허용한 전달 후보와 실제 발췌 문장. 후보(`candidate`)만 NPC에게 보인다."""

    candidate: dict[str, Any]
    summary: str


# (세션, 발신 NPC, 원인 이벤트 ID) → 허용된 발췌. TODO(#73): 사건 원본 발췌로 교체.
type FragmentSource = Callable[[GameSession, str, str], Sequence[ShareFragment]]
# (세션, 발신 NPC, 수신 NPC) → 지금 전달할 수 있는지.
type Reachable = Callable[[GameSession, str, str], bool]
type MayShare = Callable[[], bool]


def no_fragments(session: GameSession, sender_npc_id: str, cause_id: str) -> list[ShareFragment]:
    return []


def same_location(session: GameSession, sender_npc_id: str, recipient_npc_id: str) -> bool:
    """규칙 일정상 두 NPC가 지금 같은 장소에 있는지 본다. 일상 이동은 LLM을 호출하지 않는다."""
    sender = session.case.resident(sender_npc_id)
    recipient = session.case.resident(recipient_npc_id)
    minute = session.game_minute
    return placement_at(sender, minute).location_id == placement_at(recipient, minute).location_id


def utc_now() -> str:
    return datetime.now(UTC).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def npc_events(session: GameSession) -> list[dict[str, Any]]:
    """서버 전용 NPC 이벤트(승인된 `information_shared`)를 순번 순서로 돌려준다."""
    return copy.deepcopy(_npc_events(session))


def npc_events_after(session: GameSession, sequence: int) -> list[dict[str, Any]]:
    """신뢰된 호스트가 NPC 상태에 전달할, 커서 이후의 승인 이벤트."""
    return [event for event in npc_events(session) if event["sequence"] > sequence]


def share_candidates(
    session: GameSession,
    sender_npc_id: str,
    cause_id: str,
    fragments: FragmentSource = no_fragments,
) -> list[dict[str, Any]]:
    """인증된 발신 NPC·세션·원인 이벤트에 허용된 `ShareCandidate` 목록. 발췌 문장은 넣지 않는다."""
    if session.case.resident(sender_npc_id) is None or not _known_event(session, cause_id):
        return []
    return [
        copy.deepcopy(item["candidate"]) for item in fragments(session, sender_npc_id, cause_id)
    ]


def request_share(
    session: GameSession,
    sender_npc_id: str,
    arguments: Any,
    may_share: MayShare,
    *,
    fragments: FragmentSource = no_fragments,
    reachable: Reachable = same_location,
    clock: Callable[[], str] = utc_now,
) -> dict[str, Any]:
    """계약 `send_message` 인자를 검증해 한 번만 반영하고 `WriteReceipt`를 돌려준다.

    `may_share()`의 예외는 그대로 전달한다. 이때 요청 기록과 이벤트는 남지 않는다.
    """
    request_id = arguments.get("requestId") if isinstance(arguments, dict) else None
    normalized = _normalize(session, sender_npc_id, arguments)
    if normalized is None:
        return _receipt_rejected(request_id, "INVALID_REQUEST")
    if normalized["sessionId"] != session.session_id:
        return _receipt_rejected(request_id, "SESSION_MISMATCH")
    cause_id = normalized["causationEventId"]
    if not _known_event(session, cause_id):
        return _receipt_rejected(request_id, "INVALID_REQUEST")

    actor = f"npc:{sender_npc_id}"
    key = json.dumps(["send_message", normalized], ensure_ascii=False, sort_keys=True)
    receipts = session._receipts(actor)
    prior = receipts.get(request_id)
    if prior is not None:
        if session._replay_conflicts(prior, SEND_MESSAGE_OPERATION, key):
            return _receipt_rejected(request_id, "REQUEST_CONFLICT")
        result = copy.deepcopy(prior["result"])
        if result["status"] == "accepted":
            result["replayed"] = True
        return result

    candidate = normalized["candidate"]
    expected = normalized.get("expectedStateVersion")
    matched = None
    if expected is not None and expected != session.state_version:
        result = _receipt_rejected(request_id, "STALE_STATE")
    elif not may_share():
        result = _receipt_rejected(request_id, "FORBIDDEN")
    elif (matched := _match(fragments(session, sender_npc_id, cause_id), candidate)) is None:
        # A의 판단과 별개로 서버가 실제 발췌와 수신 권한을 다시 확인한다.
        result = _receipt_rejected(request_id, "FORBIDDEN")
    elif not reachable(session, sender_npc_id, candidate["recipientNpcId"]):
        result = _receipt_rejected(request_id, "NOT_HERE")
    else:
        event = _record_share(session, sender_npc_id, normalized, matched, clock())
        result = {
            "status": "accepted",
            "requestId": request_id,
            "eventId": event["eventId"],
            "replayed": False,
        }
    receipts[request_id] = {
        "operation": SEND_MESSAGE_OPERATION,
        "key": key,
        "result": copy.deepcopy(result),
    }
    return result


# ---------- 내부 ----------


def _npc_events(session: GameSession) -> list[dict[str, Any]]:
    return session._state.setdefault(NPC_EVENTS_KEY, [])


def _known_event(session: GameSession, event_id: Any) -> bool:
    return any(event["eventId"] == event_id for event in session._state["events"]) or any(
        event["eventId"] == event_id for event in _npc_events(session)
    )


def _normalize(session: GameSession, sender_npc_id: str, arguments: Any) -> dict[str, Any] | None:
    """계약 send_message 인자의 형식과 허용 목록(사건의 주민)을 확인한다. 잘못되면 None."""
    allowed = {"sessionId", "requestId", "expectedStateVersion", "causationEventId", "candidate"}
    if (
        not isinstance(arguments, dict)
        or not allowed - {"expectedStateVersion"} <= set(arguments) <= allowed
    ):
        return None
    expected = arguments.get("expectedStateVersion")
    candidate = arguments["candidate"]
    if (
        not all(is_id(arguments[field]) for field in ("sessionId", "requestId", "causationEventId"))
        or not (
            "expectedStateVersion" not in arguments
            or (isinstance(expected, int) and not isinstance(expected, bool) and expected >= 0)
        )
        or not isinstance(candidate, dict)
        or set(candidate) != {"recipientNpcId", "fragmentId", "sourceRef"}
        or not is_id(candidate["recipientNpcId"])
        or not is_id(candidate["fragmentId"])
    ):
        return None
    source = candidate["sourceRef"]
    if (
        not isinstance(source, dict)
        or set(source) != {"type", "id"}
        or source["type"] not in SOURCE_TYPES
        or not is_id(source["id"])
    ):
        return None
    recipient = candidate["recipientNpcId"]
    if (
        session.case.resident(sender_npc_id) is None
        or session.case.resident(recipient) is None
        or recipient == sender_npc_id
    ):
        return None
    return copy.deepcopy(arguments)


def _match(fragments: Sequence[ShareFragment], candidate: dict[str, Any]) -> ShareFragment | None:
    for item in fragments:
        summary = item["summary"]
        if (
            item["candidate"] == candidate
            and isinstance(summary, str)
            and summary.strip()
            and len(summary) <= MAX_SHARE_SUMMARY_LENGTH
        ):
            return item
    return None


def _record_share(
    session: GameSession,
    sender_npc_id: str,
    arguments: dict[str, Any],
    fragment: ShareFragment,
    recorded_at: str,
) -> dict[str, Any]:
    events = _npc_events(session)
    sequence = len(events) + 1
    candidate = arguments["candidate"]
    recipient = candidate["recipientNpcId"]
    event = {
        "sessionId": session.session_id,
        "eventId": f"ev-share-{sequence}",
        "type": "information_shared",
        "requestId": arguments["requestId"],
        "causationEventId": arguments["causationEventId"],
        "sequence": sequence,
        "gameMinute": session.game_minute,
        "recordedAt": recorded_at,
        "payload": {
            "senderNpcId": sender_npc_id,
            "recipientNpcId": recipient,
            "fragmentId": candidate["fragmentId"],
            "originSourceRef": dict(candidate["sourceRef"]),
            "visibility": {"kind": "npc", "npcIds": [recipient]},
            "summary": fragment["summary"],
        },
    }
    events.append(event)
    return copy.deepcopy(event)


def _receipt_rejected(request_id: Any, code: str) -> dict[str, Any]:
    return {
        "status": "rejected",
        "requestId": request_id,
        "error": error(code, SHARE_MESSAGES.get(code)),
    }
