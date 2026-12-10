"""NPC 정보 전달의 게임 측 호스트 함수(#82, TodoList 3-21).

A의 `NpcTools`(agent/app/mcp/npc_tools.py)가 호출하는 `share_candidates`·`request_share`의 게임 측
구현이다. 인계 문서(docs/npc-tools-handoff.md "B #82 서버 연결")의 순서를 따른다.

- **후보.** 공유할 수 있는 발췌(fragment)는 서버가 정한다. 실제 발췌 데이터(E09 등)는 #73 합의 전이라
  `FragmentSource`로 주입받고, 주입이 없으면 빈 목록이다. TODO(#73): 사건 원본의 발췌·권한으로 교체한다.
- **요청 처리 순서(#61 1절).** 형식·허용 목록 → 세션 → 원인 이벤트 → 요청 기록(중복 판별) → 상태 전제
  (`STALE_STATE`) → 조사 종료 → 신규 요청에만 `may_share()` → 서버 발췌 재확인 → 실행 조건 → 승인.
  형식·세션·원인 오류는 요청 ID를 믿을 수 없어 기록하지 않는다. 그 뒤의 거절과 승인은 남겨 같은 ID에
  같은 결과를 준다. 재시도는 `may_share()`를 다시 부르지 않는다.
- **중복 키.** `(sessionId, NPC, requestId)`. NPC 행동 요청(`request_npc_action`)과 같은 NPC 주체의 요청
  기록을 쓰고, 경로는 `tool:send_message`다. 같은 ID를 다른 도구에 쓰면 `REQUEST_CONFLICT`다.
- **실행 조건.** 두 NPC가 지금 같은 장소에 있어야 한다(`same_location`, #82 합의 1: 원격 전달 없음).
  승인된 NPC 이동(`request_npc_action`의 `move`)을 반영한 위치로 본다. 이동 뒤 전달 순서는 계약 예시
  `shared/contracts/game/examples/npc-share.json`에 있다.
- **승인 이벤트.** 계약 `GameEvent`(`information_shared`)로 서버 이벤트 기록에 남긴다. 수신 NPC만 볼 수
  있고(`visibility`·`payload.visibility` 모두 수신자만), 조사관 공개 상태에는 나타나지 않으므로 공개
  `stateVersion`은 올리지 않는다. 신뢰된 호스트는 수신 NPC로 `event_page`를 읽어 A의
  `apply_approved_share`에 넘긴다.
"""

import copy
import json
from collections.abc import Callable, Sequence
from typing import Any, TypedDict

from app.game.session import CASE_CLOSED_MESSAGE, GameSession, error, is_id

SEND_MESSAGE_OPERATION = "tool:send_message"
SOURCE_TYPES = frozenset({"evidence", "statement", "memory", "case_record", "event"})
MAX_SHARE_SUMMARY_LENGTH = 600
SHARE_MESSAGES = {
    "FORBIDDEN": "전달할 수 있는 정보가 아닙니다.",
    "NOT_HERE": "상대 주민과 같은 장소에 있어야 전달할 수 있습니다.",
    "UNAVAILABLE": CASE_CLOSED_MESSAGE,
}


class ShareFragment(TypedDict):
    """서버가 허용한 전달 후보와 실제 발췌 문장. 후보(`candidate`)만 NPC에게 보인다."""

    candidate: dict[str, Any]
    summary: str


# (세션, 발신 NPC, 원인 이벤트 ID) → 허용된 발췌. 운영 공급원은 사건 데이터를 읽는 `case_fragments`.
type FragmentSource = Callable[[GameSession, str, str], Sequence[ShareFragment]]
# (세션, 발신 NPC, 수신 NPC) → 지금 전달할 수 있는지.
type Reachable = Callable[[GameSession, str, str], bool]
type MayShare = Callable[[], bool]


def no_fragments(session: GameSession, sender_npc_id: str, cause_id: str) -> list[ShareFragment]:
    return []


def case_fragments(session: GameSession, sender_npc_id: str, cause_id: str) -> list[ShareFragment]:
    """사건 데이터의 전달 발췌(`evidence.*.shareFragments`)에서 발신 NPC에게 허용된 후보를 만든다.

    #82 합의 5: 서버가 사실 조건과 권한을 확인해 공급하며, 증거 제시뿐 아니라 NPC가 직접 아는 정보도 본다.
    - 발신 NPC가 그 발췌를 처음부터 알거나(`knownBy`), 조사관이 그 NPC에게 해당 증거를 제시했고
      발췌가 제시로 열리는 경우(`openedByPresentation`)에만 후보가 된다.
    - 수신자는 발신자와 이미 아는 주민을 뺀 사건의 주민이다. 위치는 여기서 거르지 않고, 실행할 때
      `same_location`으로 확인해 `NOT_HERE`를 돌려준다.
    - 전달받은 발췌는 다시 넘길 후보가 되지 않는다(전달 이벤트는 수신자에게만 보인다).
    - 판정 뒤에는 후보가 없다. 원인 이벤트는 호출부가 이미 발신 NPC에게 보이는지 확인한다.
    """
    if session.verdict is not None or session.case.resident(sender_npc_id) is None:
        return []
    presented = _presented_evidence(session, sender_npc_id)
    residents = [npc.id for npc in session.case.residents]
    fragments: list[ShareFragment] = []
    for evidence_id, item in session.case.evidence.items():
        own = item.get("fragments", {})
        for fragment_id, share in item.get("shareFragments", {}).items():
            known = set(share["knownBy"])
            if sender_npc_id not in known and not (
                share["openedByPresentation"] and evidence_id in presented
            ):
                continue
            summary = own.get(fragment_id, share.get("summary"))
            for recipient in residents:
                if recipient == sender_npc_id or recipient in known:
                    continue
                fragments.append(
                    {
                        "candidate": {
                            "recipientNpcId": recipient,
                            "fragmentId": fragment_id,
                            "sourceRef": {"type": "evidence", "id": evidence_id},
                        },
                        "summary": summary,
                    }
                )
    return fragments


def _presented_evidence(session: GameSession, npc_id: str) -> set[str]:
    """조사관이 이 NPC에게 제시한 증거 ID. 제시 이벤트는 면담 상대 NPC에게만 보인다."""
    presented = set()
    for event in session._state["serverEvents"]:
        action = event.get("payload", {}).get("action", {})
        if (
            event["type"] == "player_action_applied"
            and action.get("type") == "present_evidence"
            and action.get("npcId") == npc_id
            and session._can_view(event, npc_id)
        ):
            presented.add(action["evidenceId"])
    return presented


def same_location(session: GameSession, sender_npc_id: str, recipient_npc_id: str) -> bool:
    """두 NPC가 지금 같은 장소에 있는지. 규칙 일정과 승인된 이동만 보며 LLM을 호출하지 않는다."""
    return session.npc_location(sender_npc_id) == session.npc_location(recipient_npc_id)


def share_candidates(
    session: GameSession,
    sender_npc_id: str,
    cause_id: str,
    fragments: FragmentSource = no_fragments,
) -> list[dict[str, Any]]:
    """인증된 발신 NPC·세션·원인 이벤트에 허용된 `ShareCandidate` 목록. 발췌 문장은 넣지 않는다."""
    if session.case.resident(sender_npc_id) is None or not _visible(
        session, sender_npc_id, cause_id
    ):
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
) -> dict[str, Any]:
    """계약 `send_message` 인자를 검증해 한 번만 반영하고 `WriteReceipt`를 돌려준다.

    `may_share()`의 예외는 그대로 전달한다. 이때 요청 기록과 이벤트는 남지 않는다.
    """
    request_id = arguments.get("requestId") if isinstance(arguments, dict) else None
    normalized = _normalize(session, sender_npc_id, arguments)
    if normalized is None:
        return _rejected(request_id if is_id(request_id) else "invalid", "INVALID_REQUEST")
    if normalized["sessionId"] != session.session_id:
        return _rejected(request_id, "SESSION_MISMATCH")
    cause_id = normalized["causationEventId"]
    if not _visible(session, sender_npc_id, cause_id):
        return _rejected(request_id, "INVALID_REQUEST")

    key = json.dumps(["send_message", normalized], ensure_ascii=False, sort_keys=True)
    receipts = session._receipts(sender_npc_id)
    prior = receipts.get(request_id)
    if prior is not None:
        if session._replay_conflicts(prior, SEND_MESSAGE_OPERATION, key):
            return _rejected(request_id, "REQUEST_CONFLICT")
        return {**copy.deepcopy(prior["result"]), "replayed": True}

    candidate = normalized["candidate"]
    expected = normalized.get("expectedStateVersion")
    matched = None
    if expected is not None and expected != session.state_version:
        result = _rejected(request_id, "STALE_STATE")
    elif session.verdict is not None:
        result = _rejected(request_id, "UNAVAILABLE")
    elif not may_share():
        result = _rejected(request_id, "FORBIDDEN")
    elif (matched := _match(fragments(session, sender_npc_id, cause_id), candidate)) is None:
        # A의 판단과 별개로 서버가 실제 발췌와 수신 권한을 다시 확인한다.
        result = _rejected(request_id, "FORBIDDEN")
    elif not reachable(session, sender_npc_id, candidate["recipientNpcId"]):
        result = _rejected(request_id, "NOT_HERE")
    else:
        event = _record_share(session, sender_npc_id, normalized, matched)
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


def _visible(session: GameSession, npc_id: str, event_id: Any) -> bool:
    return is_id(event_id) and event_id in session._visible_event_ids(npc_id)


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
) -> dict[str, Any]:
    candidate = arguments["candidate"]
    recipient = candidate["recipientNpcId"]
    visibility = {"kind": "npc", "npcIds": [recipient]}
    return copy.deepcopy(
        session._emit(
            "information_shared",
            {
                "senderNpcId": sender_npc_id,
                "recipientNpcId": recipient,
                "fragmentId": candidate["fragmentId"],
                "originSourceRef": dict(candidate["sourceRef"]),
                "visibility": visibility,
                "summary": fragment["summary"],
            },
            arguments["requestId"],
            visibility=visibility,
            summary=fragment["summary"],
            actor_id=sender_npc_id,
            causation_event_id=arguments["causationEventId"],
            location_id=session.npc_location(sender_npc_id),
        )
    )


def _rejected(request_id: Any, code: str) -> dict[str, Any]:
    return {
        "status": "rejected",
        "requestId": request_id,
        "error": error(code, SHARE_MESSAGES.get(code)),
    }
