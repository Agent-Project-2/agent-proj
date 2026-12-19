"""게임 세션: 위치·시간·이벤트와 행동 검증.

- 사건 정의(CaseDefinition)는 읽기 전용이고, 세션은 진행 중 바뀌는 상태만 가진다.
- 행동은 `(sessionId, actorId, requestId)`로 한 번만 반영한다. 같은 요청의 재전송은 기존 결과를
  `replayed: true`로 돌려주고, 같은 ID에 다른 행동이 오거나 다른 경로(HTTP·MCP)로 오면
  `REQUEST_CONFLICT`로 거절한다. 재시도는 처음 요청한 경로로 보낸다.
- 오류는 #61 1절의 판정 순서(형식·허용 목록 → 세션 → 요청 기록 → 상태 전제 → 공개·존재 → 위치)로
  하나만 돌려준다. 사건에 없는 장소·NPC는 `INVALID_REQUEST`, 열리지 않았거나 없는 조사 대상은
  `UNAVAILABLE`, 공개된 대상이지만 다른 장소에 있으면 `NOT_HERE`다.
- `STALE_STATE`는 공개 `stateVersion` 불일치일 때만 돌려주고 요청 기록에 남긴다. 같은 ID 재전송은
  같은 결과를 재생하므로 클라이언트는 최신 상태를 받은 뒤 새 요청 ID로 보낸다(#76 합의).
- NPC 위치·활동은 schedule 모듈의 규칙으로만 계산한다. 일상 이동은 LLM을 호출하지 않는다.
- NPC 주요 행동 요청(`request_npc_action`, #82 TodoList 3-23)은 인증된 NPC 주체로만 받는다. 지금은 이동
  (`move`)을 실행한다. 승인한 이동은 일정 위에 덮어쓰는 위치(`npcLocations`)로 남아 다음 이동 요청까지
  유지되고, 게임 시각은 바꾸지 않는다. 공식 진술·정정(`publish_statement`·`correct_statement`)은 아래
  공식 진술 규칙으로 승인한다. 자료 제공(`offer_evidence`)은 아래 자발적 제공 규칙으로 승인한다. 만남 요청
  (`request_meeting`)은 아래 만남 요청 규칙으로 승인한다.
- 만남 요청(`request_meeting`, #16 합의)은 요청을 상대 주민에게 전하기만 한다. 요청만으로 만남이나 이동이
  확정되지 않는다. 사건에 없는 주민은 `INVALID_REQUEST`, 자기 자신이나 이미 같은 장소에 있는 상대는
  `UNAVAILABLE`이다. 승인하면 요청한 주민과 상대만 보는 `npc_action_applied` 서버 이벤트를 요청한 주민의
  장소(`locationId`)로 남긴다. 받아들일지는 상대 주민의 NPC 판단(A)이며, 받아들이면 상대가 그 장소로
  이동(`move`)을 요청한다. 조사관 공개 상태는 바뀌지 않아 `stateVersion`을 올리지 않는다.
- 면담 응답은 주입된 responder(#10·#16 A 담당)가 만든다. 응답기는 계약 `InterviewContext`를 받아
  `InterviewResponse`(#16 합의)를 돌려준다. 화면 확인용 Mock처럼 문자열만 돌려주면 일반 답변으로 본다.
  없거나 실패하거나 형식·식별자가 맞지 않으면 상태를 바꾸지 않고 `RESPONSE_UNAVAILABLE`을 돌려준다.
  공개 표시 종류 `displayKind`는 서버가 붙인다(#78 확정 계약, #76 합의). 일반 답변은 `dialogue`,
  서버가 승인한 공식 진술은 `testimony`, 응답기의 대체 응답(`fallback`)과 승인하지 못한 진술 제안은
  `notice`다. 승인하지 못한 제안의 대사는 공개 범위를 확인할 수 없어 보이지 않고 서버 안내로 대체한다.
  `notice`는 면담 기록·게임 시각·증거·판정 근거를 바꾸지 않는다.
- 공식 진술(#76·#73 합의)은 사건 데이터의 후보(`StatementCandidate`)에서만 만든다. 서버는 발화자,
  이미 승인된 후보, 공개 조건(`requires`), 정정 대상, 함께 성립할 수 없는 후보(`excludedBy`, B 규칙)를
  확인해 지금 낼 수 있는 후보만 면담 문맥 `statementCandidates`로 넘기고, 제안을 받으면 같은 규칙으로
  다시 확인한다. 승인하면 `StatementRecord.text`에 기준 문구, 검증된 표현이 있으면 `utterance`를 담고
  `statement_published` 서버 이벤트를 남긴다. 표현의 의미는 판정하지 않는다(A 응답 검증 몫).
  정정은 원 기록을 지우지 않고 `correctsStatementId`로 잇는다.
- 자발적 자료 제공(`offer_evidence`, #16 합의)은 서버가 사실 조건만 본다. 사건 데이터의 제공 가능 주민
  (`voluntaryHolders`)이고, 조사관이 아직 확보하지 않았으며(아니면 `UNAVAILABLE`), 조사관과 같은 장소일 때
  (아니면 `NOT_HERE`) 획득 방식 `voluntary_disclosure`로 조사관이 확보한다. 줄지 말지는 A의 NPC 판단이다.
  발췌가 있는 증거(E09)는 한 번의 제공에 아직 확보하지 않은 발췌 하나를 사건 데이터의 발췌 순서(좁은
  자료부터)로 건넨다(#16 A 답변 1번 안). 발췌를 모두 확보한 뒤에야 `UNAVAILABLE`이다. 공식 조회는 빠진
  발췌를 모두 채운다. 증거는 한 건이고, 본문(`detail`)에는 확보한 발췌만 순서대로 담는다.
- 수첩(#6)은 확보한 증거·공개 진술과 플레이어가 남긴 추론·연결·모순 기록을 계약
  `NotebookRecord`로 돌려준다. 플레이어 기록은 소유한 근거만 참조할 수 있다.
- 최종 추리(#15)는 세션마다 한 번 판정한다. 판정은 deduction 모듈의 고정 규칙으로만 정한다.
- 수첩 기록과 판정은 상태 버전을 올리지만 공개 이벤트 목록에는 넣지 않는다. 계약 PublicSession의
  이벤트 종류에 아직 없기 때문이다(서버·계약 차이 2-7).
- 서버 이벤트(#61 4절)는 계약 `GameEvent`로 따로 쌓는다. 세션마다 1부터 증가하는 `sequence`,
  순번과 분리된 무작위 `eventId`(`ev-` + 16진수 12자리), 원인 요청·이벤트, UTC `recordedAt`을 둔다.
  공개 요약(`events`)의 `eventId`는 같은 행동의 서버 이벤트 ID와 같다. 공개 `stateVersion`은 조사관에게
  보이는 상태가 바뀔 때만 오르고 이벤트 순번과 별개다.
- 서버 이벤트는 #78 확정 계약의 `actorId`·`locationId`·`visibility`·`summary`를 갖는다. 공개 범위는
  열람 권한에 따라 정한다. 이동·조사는 그 장소에 있는 NPC(없으면 조사관만), 면담 발화·증거 제시·면담
  종료는 면담 상대 NPC만, 증거 획득·판정은 조사관만 본다. 같은 장소의 다른 NPC에게 질문 내용이나 제시한
  증거 ID를 넘기지 않는다. 조사관은 자신이 행동 주체인 이벤트를 항상 본다.
- 브라우저 공개 요약(`events`)은 계약 `PublicEventSummary`의 여섯 필드만 둔다(#61 4-2).
- 커서 조회(`event_page`)는 #61 4-3대로 조회 주체가 볼 수 있는 이벤트만 순번 순서로 돌려준다.
  서버와 NPC 상태 호스트 사이에서만 쓰며 브라우저와 NPC MCP 도구에는 내보내지 않는다. 전송 연결은 #16이다.
"""

import copy
import json
import re
import secrets
from datetime import datetime, timezone
from typing import Any, Callable, Mapping

from app.game.case_data import CLAIM_TYPES, CaseDefinition
from app.game.deduction import judge
from app.game.schedule import placement_at

# 2: 요청 기록(receipts)을 행동 주체별로 나누고 요청 경로(operation)를 남긴다(서버·계약 차이 1-2).
# 형식 1 저장본은 변환하지 않고 거부한다. 양측 모두 보존할 저장본이 없어 #76에서 합의했다(#61 5-4).
# 거부된 저장본은 지우지 않고, 그 쿠키로 접속하면 새 세션을 시작한다.
# 3: 서버 이벤트 기록(serverEvents)과 무작위 eventId를 저장한다(#61 4절). 형식 2 이하는 거부한다.
#    #61 5-1 합의는 v2에 이벤트 필드까지 넣는 안이었지만, PR #69가 이벤트 없이 v2를 먼저 배포해 같은
#    번호에 두 형식이 생기지 않도록 3으로 올렸다. v2 저장본 거부는 A 확인 대기다(#104 리뷰).
SNAPSHOT_VERSION = 3
INVESTIGATOR = "investigator"
# 서버가 스스로 만든 이벤트(도착 때 인계받은 초기 증거)의 행동 주체.
SERVER_ACTOR = "server"
# 공개 세션의 계약 버전(#61 6절, core.schema `ContractVersion`). 있으면 공개 요약은 PublicEventSummary다.
CONTRACT_VERSION = 1
# 내부 이벤트 종류 → 계약 PublicEventSummary.type
PUBLIC_EVENT_TYPES = {
    "arrival": "arrival",
    "travel": "travelled",
    "inspect": "inspected",
    "statement": "interview_turn",
    "end_interview": "interview_ended",
}
# NPC에게 넘기는 조사관 면담 행동 요약. 질문 본문과 증거 ID는 payload에만 두고 면담 상대만 본다.
INTERVIEW_SUMMARIES = {
    "question": "조사관이 {name}에게 질문했다.",
    "persuade": "조사관이 {name}{eul} 설득했다.",
    "promise": "조사관이 {name}에게 약속했다.",
    "present_evidence": "조사관이 {name}에게 증거를 제시했다.",
    "end_interview": "조사관이 {name}{gwa}의 면담을 마쳤다.",
}


def _has_final_consonant(word: str) -> bool:
    """마지막 글자가 받침 있는 한글이면 True. 조사(을/를, 과/와) 선택에 쓴다."""
    last = word[-1] if word else ""
    return "가" <= last <= "힣" and (ord(last) - ord("가")) % 28 != 0


def _particles(word: str) -> dict[str, str]:
    final = _has_final_consonant(word)
    # 받침이 ㄹ이면 '으로'가 아니라 '로'를 쓴다.
    rieul = final and (ord(word[-1]) - ord("가")) % 28 == 8
    return {
        "name": word,
        "eul": "을" if final else "를",
        "gwa": "과" if final else "와",
        "i": "이" if final else "가",
        "euro": "으로" if final and not rieul else "로",
    }


# 요청 기록의 작업 이름(operation). HTTP 행동은 `action:<type>`, MCP 도구는 `tool:<이름>`이다.
# 같은 주체가 같은 ID를 HTTP와 MCP에 섞어 쓰면 입력이 같아도 REQUEST_CONFLICT다(#61 2절, #5 A 의견).
HTTP_NOTEBOOK_OPERATION = "http:notebook"


ID_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,119}$")
MAX_TEXT_LENGTH = 240
MAX_SUMMARY_LENGTH = 2000
BASIS_TYPES = frozenset({"evidence", "statement"})
# 플레이어가 수첩에 직접 남길 수 있는 기록 종류와 최소 근거 수.
RECORD_KINDS = {"inference": 1, "link": 2, "contradiction": 2}
SPEECH_ACTIONS = frozenset({"question", "persuade", "promise"})
INTERVIEW_ACTIONS = SPEECH_ACTIONS | {"present_evidence"}
ACTION_FIELDS = {
    "travel": ("locationId",),
    "inspect": ("objectId",),
    "question": ("npcId", "text"),
    "persuade": ("npcId", "text"),
    "promise": ("npcId", "text"),
    "present_evidence": ("npcId", "evidenceId"),
    "end_interview": ("npcId",),
}
# 생략할 수 있는 행동 필드. 약속에 이행을 확인할 증거를 붙인다(#17 약속 이행, A 12/13 제안).
OPTIONAL_ACTION_FIELDS = {"promise": ("promisedEvidenceId",)}
ERROR_MESSAGES = {
    "INVALID_REQUEST": "요청 내용을 확인해 주세요.",
    "SESSION_MISMATCH": "조사 세션이 바뀌었습니다. 현재 기록을 다시 불러오세요.",
    "REQUEST_CONFLICT": "같은 요청 번호에 다른 행동이 담겼습니다.",
    "STALE_STATE": "조사 상태가 바뀌었습니다. 최신 상태를 확인해 주세요.",
    "NOT_HERE": "먼저 해당 장소로 이동해 주세요.",
    "UNAVAILABLE": "현재 이용할 수 없는 대상입니다.",
    "EVIDENCE_NOT_ACQUIRED": "이 수사에서 확보한 증거만 제시할 수 있습니다.",
    "RESPONSE_UNAVAILABLE": "면담 응답을 받지 못했습니다. 다시 시도해 주세요.",
}
DEDUCTION_BASIS_MESSAGE = "이 수사에서 확보한 근거만 제출할 수 있습니다."
RECORD_BASIS_MESSAGE = "이 수사에서 확보한 근거만 수첩에 연결할 수 있습니다."
RESTRICTED_EVIDENCE_MESSAGE = "사적으로 공유받은 자료라 다른 주민에게 보여 줄 수 없습니다."
VERDICT_DONE_MESSAGE = "이미 최종 보고서를 제출했습니다. 새 조사를 시작해 주세요."
NPC_ACTION_OPERATION = "tool:request_npc_action"
NPC_ACTION_TYPES = {
    "move": {"locationId"},
    "request_meeting": {"targetNpcId"},
    "offer_evidence": {"evidenceId"},
    "publish_statement": {"statementCandidateId"},
    "correct_statement": {"statementId", "statementCandidateId"},
}
# 생략할 수 있는 NPC 행동 필드. 공식 진술의 실제 표현(#129 계약 `StatementUtterance`, 1~500자)이다.
NPC_ACTION_OPTIONAL = {"publish_statement": {"utterance"}, "correct_statement": {"utterance"}}
# 이 서버가 지금 실행하는 NPC 행동. 나머지는 계약에는 있지만 아직 열지 않았다(모듈 설명 참고).
SUPPORTED_NPC_ACTIONS = frozenset(
    {"move", "request_meeting", "publish_statement", "correct_statement", "offer_evidence"}
)
OFFER_UNAVAILABLE_MESSAGE = "지금 이 자료를 건넬 수 없습니다."
OFFER_NOT_HERE_MESSAGE = "조사관과 같은 장소에서만 자료를 건넬 수 있습니다."
NPC_ACTION_PENDING_MESSAGE = "아직 이 행동을 처리할 수 없습니다."
NPC_ALREADY_THERE_MESSAGE = "이미 그 장소에 있습니다."
MEETING_SELF_MESSAGE = "자기 자신에게는 만남을 청할 수 없습니다."
MEETING_TOGETHER_MESSAGE = "이미 상대 주민과 같은 장소에 있습니다."
CASE_CLOSED_MESSAGE = "조사가 끝나 더 이상 행동을 반영하지 않습니다."
MOVED_ACTIVITY = "방금 이곳으로 왔다"
STATEMENT_UNAVAILABLE_MESSAGE = "지금 이 공식 진술을 기록할 수 없습니다."
STATEMENT_NOT_HERE_MESSAGE = "조사관과 같은 장소에서만 공식 진술을 남길 수 있습니다."
# 승인하지 못한 진술 제안에 대사도 없을 때 서버가 대신 보여 주는 안내(#129 계약).
STATEMENT_WITHHELD_NOTICE = "{name}{i} 답을 고르다 말을 멈췄습니다. 다시 물어봐 주세요."
MAX_UTTERANCE_LENGTH = 2000
MAX_STATEMENT_UTTERANCE_LENGTH = 500
INTERVIEW_RESPONSE_FIELDS = frozenset(
    {
        "sessionId",
        "requestId",
        "npcId",
        "status",
        "utterance",
        "basisRefs",
        "decision",
        "statementCandidateId",
    }
)

# 반환: 계약 InterviewResponse(dict) 또는 일반 답변 문자열(화면 확인용 Mock).
Responder = Callable[[dict[str, Any]], Any]

DEFAULT_PAGE_LIMIT = 50
MAX_PAGE_LIMIT = 200


def new_event_id(session_id: str, sequence: int) -> str:
    """서버 이벤트 ID. 순번과 분리된 무작위 값이다. 테스트는 결정적인 함수로 바꿔 끼운다."""
    return "ev-" + secrets.token_hex(6)


def utc_now() -> str:
    """이벤트 기록 시각. UTC ISO 8601, 밀리초, `Z` 표기."""
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


class CursorError(ValueError):
    """커서 조회 요청 오류. code는 계약 오류 코드다."""

    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


class SnapshotError(ValueError):
    """저장본의 버전이나 사건이 현재 서버와 맞지 않는다."""


def error(code: str, message: str | None = None) -> dict[str, str]:
    return {"code": code, "message": message or ERROR_MESSAGES[code]}


def _rejected(code: str, message: str | None = None) -> dict[str, Any]:
    return {"status": "rejected", "error": error(code, message)}


class RecordRequestError(ValueError):
    """수첩 기록 요청의 형식·세션 오류. 요청 ID를 신뢰할 수 없어 WriteReceipt로 답하지 않는다."""

    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


def is_id(value: Any) -> bool:
    return isinstance(value, str) and ID_PATTERN.fullmatch(value) is not None


def normalize_basis(refs: Any) -> list[dict[str, str]] | None:
    """계약 basisRefs(근거 종류·ID, 중복 없음)를 확인한다. 잘못되면 None."""
    if not isinstance(refs, list):
        return None
    normalized = []
    for ref in refs:
        if (
            not isinstance(ref, dict)
            or set(ref) != {"type", "id"}
            or not isinstance(ref["type"], str)
            or ref["type"] not in BASIS_TYPES
            or not is_id(ref["id"])
        ):
            return None
        item = {"type": ref["type"], "id": ref["id"]}
        if item in normalized:
            return None
        normalized.append(item)
    return normalized


def _normalize_deduction(action: dict[str, Any]) -> dict[str, Any] | None:
    claims = action.get("claims")
    if set(action) != {"type", "claims"} or not isinstance(claims, list) or len(claims) > 7:
        return None
    normalized = []
    for claim in claims:
        if not isinstance(claim, dict) or set(claim) != {"claimType", "valueId", "basisRefs"}:
            return None
        basis = normalize_basis(claim["basisRefs"])
        if (
            not isinstance(claim["claimType"], str)
            or claim["claimType"] not in CLAIM_TYPES
            or not is_id(claim["valueId"])
            or basis is None
        ):
            return None
        normalized.append(
            {"claimType": claim["claimType"], "valueId": claim["valueId"], "basisRefs": basis}
        )
    if len({claim["claimType"] for claim in normalized}) != len(normalized):
        return None
    return {"type": "submit_deduction", "claims": normalized}


def normalize_action(action: Any) -> dict[str, Any] | None:
    """계약의 PlayerAction 중 이 이슈가 처리하는 행동만 정규화한다. 잘못되면 None."""
    if not isinstance(action, dict) or not isinstance(action.get("type"), str):
        return None
    if action["type"] == "submit_deduction":
        return _normalize_deduction(action)
    fields = ACTION_FIELDS.get(action["type"])
    optional = OPTIONAL_ACTION_FIELDS.get(action["type"], ())
    if fields is None or not {"type", *fields} <= set(action) <= {"type", *fields, *optional}:
        return None
    normalized = {"type": action["type"]}
    for field in (*fields, *(name for name in optional if name in action)):
        value = action[field]
        if field == "text":
            if not isinstance(value, str) or len(value) > MAX_TEXT_LENGTH or not value.strip():
                return None
            normalized[field] = value.strip()
        elif is_id(value):
            normalized[field] = value
        else:
            return None
    return normalized


def _plain(value: Any) -> Any:
    """사건 원본의 읽기 전용 값(MappingProxyType·tuple)을 JSON으로 보낼 dict·list로 바꾼다."""
    if isinstance(value, Mapping):
        return {key: _plain(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_plain(item) for item in value]
    return value


def _text(value: Any, limit: int) -> str | None:
    if isinstance(value, str) and value.strip() and len(value.strip()) <= limit:
        return value.strip()
    return None


def parse_interview_reply(reply: Any, context: Mapping[str, Any]) -> dict[str, Any] | None:
    """응답기 결과를 `{kind, utterance, candidateId}`로 정리한다. 받을 수 없는 결과는 None이다.

    kind는 `dialogue`(일반 답변), `fallback`(대체 응답), `proposal`(공식 진술 제안)이다.
    `basisRefs`·`decision`은 형식만 확인한다. 근거는 화면·기록에 내보내지 않으므로 다시 공개하지 않는다.
    """
    if isinstance(reply, str):
        utterance = _text(reply, MAX_UTTERANCE_LENGTH)
        if utterance is None:
            # 긴 문자열은 Mock·이전 응답기 호환을 위해 잘라 쓴다. 빈 문자열만 거절한다.
            utterance = reply.strip()[:MAX_UTTERANCE_LENGTH] or None
        return None if utterance is None else {"kind": "dialogue", "utterance": utterance}
    if not isinstance(reply, Mapping) or not set(reply) <= INTERVIEW_RESPONSE_FIELDS:
        return None
    if any(reply.get(key) != context[key] for key in ("sessionId", "requestId", "npcId")):
        return None
    refs = reply.get("basisRefs")
    if (
        reply.get("status") not in ("proposed", "fallback")
        or not isinstance(refs, list)
        or not all(isinstance(ref, Mapping) and is_id(ref.get("id")) for ref in refs)
        or not isinstance(reply.get("decision"), Mapping)
    ):
        return None
    candidate_id = reply.get("statementCandidateId")
    if candidate_id is not None:
        if not is_id(candidate_id) or reply["status"] != "proposed":
            return None
        utterance = None
        if "utterance" in reply:
            utterance = _text(reply["utterance"], MAX_STATEMENT_UTTERANCE_LENGTH)
            if utterance is None:
                return None
        return {"kind": "proposal", "utterance": utterance, "candidateId": candidate_id}
    utterance = _text(reply.get("utterance"), MAX_UTTERANCE_LENGTH)
    if utterance is None:
        return None
    return {
        "kind": "fallback" if reply["status"] == "fallback" else "dialogue",
        "utterance": utterance,
    }


class GameSession:
    def __init__(self, case: CaseDefinition, session_id: str, state: dict[str, Any]):
        self.case = case
        self.session_id = session_id
        self._state = state

    # ---------- 생성·저장·복원 ----------

    @classmethod
    def new(cls, case: CaseDefinition, session_id: str) -> "GameSession":
        if not is_id(session_id):
            raise ValueError("세션 ID 형식이 올바르지 않습니다.")
        session = cls(
            case,
            session_id,
            {
                "locationId": case.start_location_id,
                "gameMinute": case.start_minute,
                "stateVersion": 0,
                "evidence": {},
                "inspected": [],
                "interviews": {},
                "events": [],
                "serverEvents": [],
                "receipts": {INVESTIGATOR: {}},
                "records": [],
                "verdict": None,
                "npcLocations": {},
                "statements": [],
                "evidenceFragments": {},
            },
        )
        # 도착은 서버가 만든 사건이다. 계약에 도착 이벤트 종류가 없어, 첫 초기 증거 획득 이벤트가
        # 도착 공개 요약과 같은 ID를 쓴다. 초기 증거의 획득 이벤트는 모두 이 도착을 가리킨다.
        arrival = session._log("arrival", case.arrival_source_id, case.arrival_text, None)
        for index, evidence_id in enumerate(case.initial_evidence):
            session._acquire(
                evidence_id,
                arrival,
                "dispatch",
                request_id=None,
                event_id=arrival["eventId"] if index == 0 else None,
            )
        return session

    def to_snapshot(self) -> dict[str, Any]:
        return {
            "snapshotVersion": SNAPSHOT_VERSION,
            "sessionId": self.session_id,
            "caseId": self.case.case_id,
            "caseVersion": self.case.case_version,
            "state": copy.deepcopy(self._state),
        }

    @classmethod
    def from_snapshot(cls, case: CaseDefinition, snapshot: Mapping[str, Any]) -> "GameSession":
        version = snapshot.get("snapshotVersion")
        if version != SNAPSHOT_VERSION:
            raise SnapshotError("지원하지 않는 저장본 버전입니다.")
        if (snapshot.get("caseId"), snapshot.get("caseVersion")) != (
            case.case_id,
            case.case_version,
        ):
            raise SnapshotError("현재 사건 버전과 다른 저장본입니다.")
        state = copy.deepcopy(snapshot["state"])
        # 수첩·판정 이전의 저장본도 그대로 이어서 쓸 수 있게 빈 값으로 채운다.
        state.setdefault("records", [])
        state.setdefault("verdict", None)
        # NPC 이동(#82) 이전의 형식 3 저장본은 덮어쓴 위치가 없다. 일정 위치를 그대로 쓴다.
        state.setdefault("npcLocations", {})
        # 공식 진술(#82) 이전 저장본은 승인된 진술이 없다.
        state.setdefault("statements", [])
        # 발췌별 확보 기록(#73·#119) 이전 저장본: E09를 얻는 경로는 두 발췌를 함께 주는 공식 조회뿐이었다.
        fragments = state.setdefault("evidenceFragments", {})
        for evidence_id in state["evidence"]:
            source = case.evidence.get(evidence_id, {})
            if "fragments" in source:
                fragments.setdefault(evidence_id, list(source["fragments"]))
        return cls(case, snapshot["sessionId"], state)

    # ---------- 공개 상태 ----------

    @property
    def location_id(self) -> str:
        return self._state["locationId"]

    @property
    def game_minute(self) -> int:
        return self._state["gameMinute"]

    @property
    def state_version(self) -> int:
        return self._state["stateVersion"]

    def npc_location(self, npc_id: str) -> str:
        """NPC의 현재 장소. 승인한 이동이 있으면 그 장소, 없으면 규칙 일정의 장소다."""
        moved = self._state["npcLocations"].get(npc_id)
        if moved is not None:
            return moved
        return placement_at(self.case.resident(npc_id), self.game_minute).location_id

    def resident_placements(self) -> dict[str, dict[str, str]]:
        placements = {}
        for npc in self.case.residents:
            placement = placement_at(npc, self.game_minute)
            moved = self._state["npcLocations"].get(npc.id)
            placements[npc.id] = {
                "locationId": moved or placement.location_id,
                "activity": MOVED_ACTIVITY if moved else placement.activity,
            }
        return placements

    def evidence_views(self) -> list[dict[str, str]]:
        """조사관이 확보한 증거의 계약 EvidenceView. 획득 경로(acquired)는 넣지 않는다."""
        return [
            {key: item[key] for key in ("id", "title", "source", "eventTime", "detail")}
            for item in self._state["evidence"].values()
        ]

    def presented_evidence_ids(self, npc_id: str) -> set[str]:
        """조사관이 이 NPC에게 제시한 증거 ID. 제시 이벤트는 면담 상대 NPC에게만 보인다."""
        presented = set()
        for event in self._state["serverEvents"]:
            action = event.get("payload", {}).get("action", {})
            if (
                event["type"] == "player_action_applied"
                and action.get("type") == "present_evidence"
                and action.get("npcId") == npc_id
                and self._can_view(event, npc_id)
            ):
                presented.add(action["evidenceId"])
        return presented

    def npc_evidence_views(self, npc_id: str) -> list[dict[str, str]]:
        """NPC가 조회할 수 있는 증거의 계약 EvidenceView(#14 A 답변 1번 안, 서버·계약 차이 2-4).

        - 조사관이 이 NPC에게 제시한 증거와, 사건 데이터에서 이 NPC가 `voluntaryHolders`인 자기 자료다.
        - 다른 NPC에게 제시된 자료, 조사관만 확보한 자료, 다른 NPC에게 전달받은 발췌는 넣지 않는다.
          전달받은 정보는 A의 NPC 기억이 관리한다.
        - 발췌가 있는 증거(E09)는 발췌별 공개 권한(`shareFragments`)을 따른다. 그 NPC가 처음부터 아는
          발췌(`knownBy`)와, 제시받았고 제시로 열리며(`openedByPresentation`) 조사관이 확보한 발췌만
          본문에 담는다. 볼 수 있는 발췌가 없으면 그 증거는 빠진다.
        - 사건 데이터 순서로 돌려준다. 상태를 바꾸지 않는다.
        """
        if self.case.resident(npc_id) is None:
            return []
        presented = self.presented_evidence_ids(npc_id)
        views = []
        for evidence_id, source in self.case.evidence.items():
            own = npc_id in source.get("voluntaryHolders", ())
            shown = evidence_id in presented
            if not (own or shown):
                continue
            detail = source["detail"]
            if "fragments" in source:
                held = set(self._state["evidenceFragments"].get(evidence_id, ()))
                rules = source.get("shareFragments", {})
                visible = [
                    fragment_id
                    for fragment_id in source["fragments"]
                    if npc_id in rules.get(fragment_id, {}).get("knownBy", ())
                    or (
                        shown
                        and rules.get(fragment_id, {}).get("openedByPresentation", False)
                        and fragment_id in held
                    )
                ]
                if not visible:
                    continue
                detail = " ".join(source["fragments"][fid] for fid in visible)
            views.append(
                {
                    "id": evidence_id,
                    "title": source["title"],
                    "source": source["source"],
                    "eventTime": source["eventTime"],
                    "detail": detail,
                }
            )
        return views

    @property
    def verdict(self) -> dict[str, Any] | None:
        return copy.deepcopy(self._state["verdict"])

    def interviewed_npc_ids(self) -> list[str]:
        """이 세션에서 조사관이 면담한 NPC. 처음 면담한 순서다(#84 마지막 대사 대상)."""
        return list(self._state["interviews"])

    def record_ending_reactions(
        self, verdict_id: str, reactions: list[dict[str, Any]], reaction_status: str
    ) -> bool:
        """판정의 마지막 대사를 한 번만 남긴다. 판정이 다르거나 이미 남겼으면 바꾸지 않고 False다.

        판정·엔딩·주장 입증 상태는 바꾸지 않는다. 공개 상태(PublicSession)에 없는 값이라
        `stateVersion`도 올리지 않는다.
        """
        verdict = self._state["verdict"]
        if verdict is None or verdict["verdictId"] != verdict_id or "reactions" in verdict:
            return False
        verdict["reactions"] = copy.deepcopy(reactions)
        verdict["reactionStatus"] = reaction_status
        return True

    def evidence_records(self) -> list[dict[str, Any]]:
        """확보한 증거의 계약 EvidenceRecord. 서버가 사건 시각 순서를 비교할 때 쓴다(차이 2-8).

        구조화 시각은 사건 원본에서 읽는다. 공개 상태(PublicSession)에는 아직 넣지 않는다.
        """
        records = []
        for item in self._state["evidence"].values():
            source = self.case.evidence[item["id"]]
            record = {
                "view": {
                    key: item[key] for key in ("id", "title", "source", "eventTime", "detail")
                },
                "eventTime": dict(source["eventAt"]),
                "acquired": dict(item["acquired"]),
            }
            if "recordedAt" in source:
                record["recordedTime"] = dict(source["recordedAt"])
            records.append(record)
        return records

    # ---------- 공식 진술(#76·#73 합의) ----------

    def official_statements(self) -> list[dict[str, Any]]:
        """승인된 계약 StatementRecord 목록. 승인 순서이며 정정 전 기록도 남는다."""
        return [copy.deepcopy(item["record"]) for item in self._state["statements"]]

    def acquired_fragments(self) -> dict[str, frozenset[str]]:
        """조사관이 확보한 발췌(#73 E09)의 `증거 ID → 발췌 ID 집합`. 판정의 발췌 근거에 쓴다."""
        return {
            evidence_id: frozenset(ids)
            for evidence_id, ids in self._state.get("evidenceFragments", {}).items()
        }

    def relationship_views(self) -> list[dict[str, Any]]:
        """조사관 수첩의 인물 관계(#13 3-14). 알려진 관계와 조사로 확인한 사실만 낸다.

        사실은 사건 데이터의 공개 조건(확보한 증거·발췌, 승인된 공식 진술 후보)을 모두 만족할 때만
        넣고, 근거는 수첩·판정과 같은 형식의 증거·공식 진술 참조다. NPC 내부 관계 상태는 읽지 않는다.
        """
        owned = self._state["evidence"]
        fragments = self.acquired_fragments()
        published = self._published()
        views = []
        for relationship in self.case.relationships:
            facts = []
            for fact in relationship["facts"]:
                requires = fact["requires"]
                evidence_ids = list(requires.get("evidenceIds", ()))
                evidence_ids += [
                    eid for eid in requires.get("fragments", {}) if eid not in evidence_ids
                ]
                candidate_ids = requires.get("statementCandidateIds", ())
                if (
                    any(eid not in owned for eid in evidence_ids)
                    or any(
                        not set(ids) <= fragments.get(eid, frozenset())
                        for eid, ids in requires.get("fragments", {}).items()
                    )
                    or any(cid not in published for cid in candidate_ids)
                ):
                    continue
                facts.append(
                    {
                        "id": fact["id"],
                        "title": fact["title"],
                        "text": fact["text"],
                        "basisRefs": [{"type": "evidence", "id": eid} for eid in evidence_ids]
                        + [{"type": "statement", "id": published[cid]} for cid in candidate_ids],
                    }
                )
            views.append(
                {
                    "id": relationship["id"],
                    "between": list(relationship["between"]),
                    "label": relationship["label"],
                    "facts": facts,
                }
            )
        return views

    def latest_statement_candidates(self) -> dict[str, str]:
        """정정 사슬마다 마지막으로 승인된 진술의 `statementId → candidateId`. 판정 집계(#15)에 쓴다."""
        corrected = {
            item["record"]["correctsStatementId"]
            for item in self._state["statements"]
            if item["record"]["correctsStatementId"] is not None
        }
        return {
            item["record"]["statementId"]: item["candidateId"]
            for item in self._state["statements"]
            if item["record"]["statementId"] not in corrected
        }

    def _published(self) -> dict[str, str]:
        """승인된 후보 ID → 진술 ID."""
        return {
            item["candidateId"]: item["record"]["statementId"] for item in self._state["statements"]
        }

    def statement_candidates(self, npc_id: str) -> list[dict[str, Any]]:
        """NPC가 지금 낼 수 있는 공식 진술 후보의 계약 StatementCandidate 투영(면담 문맥용)."""
        return [
            projected
            for candidate_id in self.case.statement_candidates
            if (projected := self._available_candidate(npc_id, candidate_id)) is not None
        ]

    def _available_candidate(self, npc_id: str, candidate_id: str) -> dict[str, Any] | None:
        """후보가 지금 이 NPC에게 열려 있으면 계약 투영을, 아니면 None을 돌려준다.

        이미 승인된 후보, 함께 성립할 수 없는 후보(`excludedBy`)가 승인된 후보, 공개 조건(`requires`)을
        채우지 못한 후보, 정정 대상이 없거나 이미 정정된 후보는 닫는다. 증거 조건은 조사관이 확보한
        증거, 이벤트 조건은 그 NPC가 볼 수 있는 서버 이벤트 종류로 본다.
        """
        candidate = self.case.statement_candidates.get(candidate_id)
        if candidate is None or candidate["speakerNpcId"] != npc_id:
            return None
        published = self._published()
        if candidate_id in published or any(
            other in published for other in candidate.get("excludedBy", ())
        ):
            return None
        requires = candidate["requires"]
        if any(eid not in self._state["evidence"] for eid in requires.get("evidenceIds", ())):
            return None
        if any(other not in published for other in requires.get("statementCandidateIds", ())):
            return None
        observed = {
            event["type"] for event in self._state["serverEvents"] if self._can_view(event, npc_id)
        }
        if any(kind not in observed for kind in requires.get("observedEventTypes", ())):
            return None
        basis = _plain(candidate["basisRefs"])
        if candidate["corrects"] is not None:
            target = published.get(candidate["corrects"])
            already = {item["record"]["correctsStatementId"] for item in self._state["statements"]}
            if target is None or target in already:
                return None
            basis.append({"type": "statement", "id": target})
        projected = {
            key: _plain(candidate[key])
            for key in ("candidateId", "speakerNpcId", "canonicalText", "requires", "corrects")
        }
        projected["basisRefs"] = basis
        if "topicRefs" in candidate:
            projected["topicRefs"] = _plain(candidate["topicRefs"])
        return projected

    def _publish_statement(
        self,
        candidate: Mapping[str, Any],
        utterance: str | None,
        request_id: str,
        causation: str | None,
        turn_event_id: str | None,
    ) -> dict[str, Any]:
        """검증을 마친 후보로 StatementRecord를 남긴다. 발화자와 같은 장소의 NPC가 이벤트를 본다."""
        npc_id = candidate["speakerNpcId"]
        location_id = self.npc_location(npc_id)
        published = self._published()
        sequence = len(self._state["serverEvents"]) + 1
        event_id = self._allocate_event_id(sequence)
        record = {
            "statementId": f"st-{candidate['candidateId']}",
            "speakerNpcId": npc_id,
            "eventId": event_id,
            "text": candidate["canonicalText"],
            "basisRefs": copy.deepcopy(candidate["basisRefs"]),
            "visibility": {"kind": "public"},
            "gameMinute": self.game_minute,
            "correctsStatementId": (
                published[candidate["corrects"]] if candidate["corrects"] is not None else None
            ),
        }
        if utterance is not None:
            record["utterance"] = utterance
        watchers = {npc_id} | {
            other
            for other, placement in self.resident_placements().items()
            if placement["locationId"] == location_id
        }
        npc = self.case.resident(npc_id)
        self._emit(
            "statement_published",
            record,
            request_id,
            visibility={"kind": "npc", "npcIds": sorted(watchers)},
            summary=f"{npc.name}{_particles(npc.name)['i']} 조사관에게 공식 진술을 남겼다.",
            actor_id=npc_id,
            causation_event_id=causation,
            event_id=event_id,
            location_id=location_id,
        )
        self._state["statements"].append(
            {
                "record": copy.deepcopy(record),
                "candidateId": candidate["candidateId"],
                "turnEventId": turn_event_id,
            }
        )
        return record

    def _owned_basis(self) -> set[tuple[str, str]]:
        """이 세션에서 플레이어에게 공개된 근거. 면담 답변은 공개 면담 기록의 이벤트 ID,
        공식 진술은 `statementId`다. 일반 답변은 수첩 연결·모순 근거로만 쓰인다(#76 합의)."""
        owned = {("evidence", evidence_id) for evidence_id in self._state["evidence"]}
        for turns in self._state["interviews"].values():
            owned.update(("statement", turn["eventId"]) for turn in turns)
        owned.update(
            ("statement", item["record"]["statementId"]) for item in self._state["statements"]
        )
        return owned

    def notebook_records(self) -> list[dict[str, Any]]:
        """계약 NotebookRecord 목록. 확보한 증거·공개 진술과 플레이어 기록만 시각순으로 낸다."""
        records = []
        for item in self._state["evidence"].values():
            records.append(
                {
                    "id": f"evidence.{item['id']}",
                    "kind": "evidence",
                    "summary": f"{item['title']} · {item['source']}",
                    "basisRefs": [{"type": "evidence", "id": item["id"]}],
                    "gameMinute": item["acquired"]["gameMinute"],
                }
            )
        # 공식 진술이 된 면담 답변은 아래 공식 진술 기록이 같은 말을 담으므로 따로 두지 않는다.
        official_turns = {
            item["turnEventId"] for item in self._state["statements"] if item["turnEventId"]
        }
        for npc_id, turns in self._state["interviews"].items():
            npc = self.case.resident(npc_id)
            for turn in turns:
                if turn["eventId"] in official_turns:
                    continue
                basis = [{"type": "statement", "id": turn["eventId"]}]
                if turn.get("presentedEvidenceId"):
                    basis.append({"type": "evidence", "id": turn["presentedEvidenceId"]})
                records.append(
                    {
                        "id": f"statement.{turn['eventId']}",
                        "kind": "statement",
                        "summary": f"{npc.name}: {turn['text']}"[:MAX_SUMMARY_LENGTH],
                        "basisRefs": basis,
                        "gameMinute": turn["gameMinute"],
                    }
                )
        for item in self._state["statements"]:
            statement = item["record"]
            # 공식 진술은 기준 문구로 남긴다. 면담 중 승인했으면 그 면담 답변도 근거로 이어 둔다.
            basis = [{"type": "statement", "id": statement["statementId"]}]
            if item["turnEventId"] is not None:
                basis.append({"type": "statement", "id": item["turnEventId"]})
            basis.extend(ref for ref in statement["basisRefs"] if ref not in basis)
            records.append(
                {
                    "id": f"official.{statement['statementId']}",
                    "kind": "statement",
                    "summary": statement["text"],
                    "basisRefs": basis,
                    "gameMinute": statement["gameMinute"],
                }
            )
        for record in self._state["records"]:
            records.append(
                {key: record[key] for key in ("id", "kind", "summary", "basisRefs", "gameMinute")}
            )
        # 정렬은 안정적이므로 같은 시각에서는 증거 → 면담 → 공식 진술 → 플레이어 기록 순서를 유지한다.
        return copy.deepcopy(sorted(records, key=lambda record: record["gameMinute"]))

    def receipt(self, actor: str, request_id: str) -> dict[str, Any] | None:
        """주체의 요청 기록 하나(`operation`·`result`). 결과 조회(`get_action_result`)용이며 읽기 전용이다."""
        prior = self._state["receipts"].get(actor, {}).get(request_id)
        if prior is None:
            return None
        return {"operation": prior.get("operation"), "result": copy.deepcopy(prior["result"])}

    def _receipts(self, actor: str) -> dict[str, Any]:
        """행동 주체별 요청 기록. 계약의 중복 처리 키는 (sessionId, actorId, requestId)다."""
        return self._state["receipts"].setdefault(actor, {})

    @staticmethod
    def _replay_conflicts(prior: Mapping[str, Any], operation: str, key: str) -> bool:
        """같은 주체·ID의 기존 기록과 요청 경로나 입력이 다르면 충돌이다.

        경로가 없는 기록(요청 경로를 남기기 전의 개발 중 형식 2 저장본)은 출처를 알 수 없다.
        어느 경로로 와도 재생하거나 다시 실행하지 않고 충돌로 거절한다. 플레이어는 새 요청 ID로 다시 보낸다.
        """
        recorded = prior.get("operation")
        return recorded is None or recorded != operation or prior["key"] != key

    def add_record(
        self,
        arguments: Any,
        actor: str = INVESTIGATOR,
        operation: str = HTTP_NOTEBOOK_OPERATION,
    ) -> dict[str, Any]:
        """계약 add_investigation_record 인자를 검증해 한 번만 저장하고 WriteReceipt를 돌려준다.

        형식·세션 오류는 RecordRequestError를 던진다. 규칙상 거절과 상태 버전 불일치(`STALE_STATE`)는
        요청 기록에 남겨 재전송에 같은 결과를 준다. 최신 상태로 다시 보낼 때는 새 요청 ID를 쓴다.
        """
        allowed = {"sessionId", "requestId", "expectedStateVersion", "causationEventId", "record"}
        required = allowed - {"expectedStateVersion"}
        if not isinstance(arguments, dict) or not required <= set(arguments) <= allowed:
            raise RecordRequestError("INVALID_REQUEST")
        request_id = arguments["requestId"]
        expected = arguments.get("expectedStateVersion")
        record = arguments["record"]
        if (
            not is_id(request_id)
            or not is_id(arguments["causationEventId"])
            or not (
                "expectedStateVersion" not in arguments
                or (isinstance(expected, int) and not isinstance(expected, bool) and expected >= 0)
            )
            or not isinstance(record, dict)
            or set(record) != {"kind", "summary", "basisRefs"}
            or not isinstance(record["kind"], str)
            or record["kind"] not in RECORD_KINDS
            or not isinstance(record["summary"], str)
            or not record["summary"].strip()
            or len(record["summary"].strip()) > MAX_SUMMARY_LENGTH
        ):
            raise RecordRequestError("INVALID_REQUEST")
        basis = normalize_basis(record["basisRefs"])
        if basis is None or len(basis) < RECORD_KINDS[record["kind"]]:
            raise RecordRequestError("INVALID_REQUEST")
        if arguments["sessionId"] != self.session_id:
            raise RecordRequestError("SESSION_MISMATCH")
        causation = arguments["causationEventId"]
        if causation not in self._visible_event_ids(INVESTIGATOR):
            raise RecordRequestError("INVALID_REQUEST")
        normalized = {
            "kind": record["kind"],
            "summary": record["summary"].strip(),
            "basisRefs": basis,
        }

        key = json.dumps(
            ["add_investigation_record", normalized, expected, causation],
            ensure_ascii=False,
            sort_keys=True,
        )
        prior = self._receipts(actor).get(request_id)
        if prior is not None:
            if self._replay_conflicts(prior, operation, key):
                return {"requestId": request_id, **_rejected("REQUEST_CONFLICT")}
            result = copy.deepcopy(prior["result"])
            if result["status"] == "accepted":
                result["replayed"] = True
            return result
        owned = self._owned_basis()
        if expected is not None and expected != self.state_version:
            result = {"requestId": request_id, **_rejected("STALE_STATE")}
        elif any((ref["type"], ref["id"]) not in owned for ref in basis):
            result = {
                "requestId": request_id,
                **_rejected("EVIDENCE_NOT_ACQUIRED", RECORD_BASIS_MESSAGE),
            }
        else:
            record_id = f"note-{len(self._state['records']) + 1}"
            self._state["records"].append(
                {
                    "id": record_id,
                    **normalized,
                    "gameMinute": self.game_minute,
                    "requestId": request_id,
                    "causationEventId": causation,
                }
            )
            self._state["stateVersion"] += 1
            result = {
                "status": "accepted",
                "requestId": request_id,
                "eventId": record_id,
                "replayed": False,
            }
        self._receipts(actor)[request_id] = {
            "operation": operation,
            "key": key,
            "result": copy.deepcopy(result),
        }
        return result

    def request_npc_action(
        self, npc_id: str, arguments: Any, operation: str = NPC_ACTION_OPERATION
    ) -> dict[str, Any]:
        """인증된 NPC의 계약 request_npc_action 인자를 검증해 한 번만 반영하고 WriteReceipt를 돌려준다.

        형식·세션·주체 오류는 요청 ID를 신뢰할 수 없어 RecordRequestError를 던진다. 사건에 없는 장소와
        NPC가 볼 수 없는 원인 이벤트도 형식 오류로 본다. 규칙상 거절과 `STALE_STATE`는 요청 기록에 남긴다.
        """
        if self.case.resident(npc_id) is None:
            raise RecordRequestError("FORBIDDEN")
        allowed = {"sessionId", "requestId", "expectedStateVersion", "causationEventId", "action"}
        required = allowed - {"expectedStateVersion"}
        if not isinstance(arguments, dict) or not required <= set(arguments) <= allowed:
            raise RecordRequestError("INVALID_REQUEST")
        request_id = arguments["requestId"]
        expected = arguments.get("expectedStateVersion")
        action = arguments["action"]
        if (
            not is_id(request_id)
            or not is_id(arguments["causationEventId"])
            or not (
                "expectedStateVersion" not in arguments
                or (isinstance(expected, int) and not isinstance(expected, bool) and expected >= 0)
            )
            or not isinstance(action, dict)
            # 배열·객체 같은 값은 해시할 수 없어 목록 조회에서 TypeError가 나므로 문자열만 받는다.
            or not isinstance(action.get("type"), str)
            or action["type"] not in NPC_ACTION_TYPES
            or not {"type"} | NPC_ACTION_TYPES[action["type"]]
            <= set(action)
            <= {"type"}
            | NPC_ACTION_TYPES[action["type"]]
            | NPC_ACTION_OPTIONAL.get(action["type"], set())
            or not all(
                is_id(value) for key, value in action.items() if key not in ("type", "utterance")
            )
            # utterance는 생략할 수 있지만 명시적인 null은 생략과 구분해 거절한다.
            or (
                "utterance" in action
                and (
                    action["utterance"] is None
                    or _text(action["utterance"], MAX_STATEMENT_UTTERANCE_LENGTH)
                    != action["utterance"]
                )
            )
            or ("locationId" in action and self.case.place(action["locationId"]) is None)
            or ("targetNpcId" in action and self.case.resident(action["targetNpcId"]) is None)
        ):
            raise RecordRequestError("INVALID_REQUEST")
        if arguments["sessionId"] != self.session_id:
            raise RecordRequestError("SESSION_MISMATCH")
        causation = arguments["causationEventId"]
        if causation not in self._visible_event_ids(npc_id):
            raise RecordRequestError("INVALID_REQUEST")

        action = dict(action)
        key = json.dumps(
            ["request_npc_action", action, expected, causation], ensure_ascii=False, sort_keys=True
        )
        prior = self._receipts(npc_id).get(request_id)
        if prior is not None:
            if self._replay_conflicts(prior, operation, key):
                return {"requestId": request_id, **_rejected("REQUEST_CONFLICT")}
            return {**copy.deepcopy(prior["result"]), "replayed": True}
        if expected is not None and expected != self.state_version:
            result = {"requestId": request_id, **_rejected("STALE_STATE")}
        elif self._state["verdict"] is not None:
            result = {"requestId": request_id, **_rejected("UNAVAILABLE", CASE_CLOSED_MESSAGE)}
        elif action["type"] not in SUPPORTED_NPC_ACTIONS:
            result = {
                "requestId": request_id,
                **_rejected("UNAVAILABLE", NPC_ACTION_PENDING_MESSAGE),
            }
        elif action["type"] == "offer_evidence":
            result = {
                "requestId": request_id,
                **self._npc_offer(npc_id, action["evidenceId"], request_id, causation),
            }
        elif action["type"] == "request_meeting":
            result = {
                "requestId": request_id,
                **self._npc_meeting(npc_id, action["targetNpcId"], request_id, causation),
            }
        elif action["type"] != "move":
            result = {
                "requestId": request_id,
                **self._npc_statement(npc_id, action, request_id, causation),
            }
        elif action["locationId"] == self.npc_location(npc_id):
            result = {
                "requestId": request_id,
                **_rejected("UNAVAILABLE", NPC_ALREADY_THERE_MESSAGE),
            }
        else:
            event = self._move_npc(npc_id, action, request_id, causation)
            result = {
                "status": "accepted",
                "requestId": request_id,
                "eventId": event["eventId"],
                "replayed": False,
            }
        self._receipts(npc_id)[request_id] = {
            "operation": operation,
            "key": key,
            "result": copy.deepcopy(result),
        }
        return result

    def _npc_offer(
        self, npc_id: str, evidence_id: str, request_id: str, causation: str
    ) -> dict[str, Any]:
        """NPC의 자발적 자료 제공(#16 합의)을 사실 조건으로 검증해 조사관이 확보하게 한다.

        사건에 없는 증거, 그 NPC가 건넬 수 없는 증거, 이미 확보한 증거는 모두 `UNAVAILABLE`이다. 증거의
        존재를 드러내지 않도록 같은 메시지를 쓴다. 조사관과 다른 장소면 `NOT_HERE`다.
        """
        source = self.case.evidence.get(evidence_id)
        if source is None or not self._offerable(npc_id, evidence_id):
            return _rejected("UNAVAILABLE", OFFER_UNAVAILABLE_MESSAGE)
        if self.npc_location(npc_id) != self.location_id:
            return _rejected("NOT_HERE", OFFER_NOT_HERE_MESSAGE)
        npc = self.case.resident(npc_id)
        location_id = self.location_id
        # 같은 장소의 다른 NPC에게는 어떤 자료인지 넘기지 않는다. 서버 이벤트는 제공한 NPC만 본다.
        event = self._emit(
            "npc_action_applied",
            {"npcId": npc_id, "action": {"type": "offer_evidence", "evidenceId": evidence_id}},
            request_id,
            visibility={"kind": "npc", "npcIds": [npc_id]},
            summary=f"{npc.name}{_particles(npc.name)['i']} 조사관에게 자료를 건넸다.",
            actor_id=npc_id,
            causation_event_id=causation,
            location_id=location_id,
        )
        title = source["title"]
        fragment = self._next_offer_fragment(npc_id, evidence_id)
        adding = evidence_id in self._state["evidence"]
        public = {
            "eventId": event["eventId"],
            "type": "npc_action_applied",
            "gameMinute": self.game_minute,
            "locationId": location_id,
            "sourceId": npc_id,
            "text": f"{npc.name} · 자료 제공 · {title} {'발췌 추가 ' if adding else ''}확보",
        }
        self._state["events"].append(public)
        fragments = None if fragment is None else [fragment]
        if adding:
            # 이미 확보한 증거의 남은 발췌다. 최초 획득 출처는 그대로 두고 발췌·본문만 늘린다.
            self._add_fragments(evidence_id, fragments)
        else:
            self._acquire(
                evidence_id,
                public,
                "voluntary_disclosure",
                request_id=request_id,
                fragment_ids=fragments,
            )
        self._state["stateVersion"] += 1
        return {
            "status": "accepted",
            "eventId": event["eventId"],
            "replayed": False,
        }

    def _npc_meeting(
        self, npc_id: str, target_id: str, request_id: str, causation: str
    ) -> dict[str, Any]:
        """NPC의 만남 요청(#16 합의)을 상대 주민에게 전한다. 위치·시각·공개 상태는 바꾸지 않는다."""
        if target_id == npc_id:
            return _rejected("UNAVAILABLE", MEETING_SELF_MESSAGE)
        location_id = self.npc_location(npc_id)
        if self.npc_location(target_id) == location_id:
            return _rejected("UNAVAILABLE", MEETING_TOGETHER_MESSAGE)
        npc = self.case.resident(npc_id)
        target = self.case.resident(target_id)
        place = self.case.place(location_id)
        event = self._emit(
            "npc_action_applied",
            {"npcId": npc_id, "action": {"type": "request_meeting", "targetNpcId": target_id}},
            request_id,
            visibility={"kind": "npc", "npcIds": sorted({npc_id, target_id})},
            summary=(
                f"{npc.name}{_particles(npc.name)['i']} {target.name}에게 "
                f"{place['name']}에서 만나자고 청했다."
            ),
            actor_id=npc_id,
            causation_event_id=causation,
            location_id=location_id,
        )
        return {"status": "accepted", "eventId": event["eventId"], "replayed": False}

    def offerable_evidence(self, npc_id: str) -> list[str]:
        """이 주민이 지금 건넬 수 있는 증거 ID. 위치·판정 조건은 보지 않는다(요청 때 다시 검증)."""
        return [
            evidence_id
            for evidence_id in self.case.evidence
            if self._offerable(npc_id, evidence_id)
        ]

    def _offerable(self, npc_id: str, evidence_id: str) -> bool:
        source = self.case.evidence.get(evidence_id)
        if source is None or npc_id not in source.get("voluntaryHolders", ()):
            return False
        if "fragments" in source:
            return self._next_offer_fragment(npc_id, evidence_id) is not None
        return evidence_id not in self._state["evidence"]

    def _next_offer_fragment(self, npc_id: str, evidence_id: str) -> str | None:
        """제공 가능 주민이 다음에 건넬 발췌. 발췌 순서대로 첫 미확보 발췌이며 그 주민이 알아야 한다."""
        source = self.case.evidence[evidence_id]
        if "fragments" not in source:
            return None
        held = set(self._state["evidenceFragments"].get(evidence_id, ()))
        for fragment_id in source["fragments"]:
            if fragment_id in held:
                continue
            rule = source.get("shareFragments", {}).get(fragment_id)
            return fragment_id if rule is None or npc_id in rule["knownBy"] else None
        return None

    def _missing_fragments(self, evidence_id: str | None) -> bool:
        """확보한 증거에 아직 확보하지 않은 발췌가 남았는지."""
        if evidence_id is None or evidence_id not in self._state["evidence"]:
            return False
        source = self.case.evidence[evidence_id]
        held = set(self._state["evidenceFragments"].get(evidence_id, ()))
        return "fragments" in source and not set(source["fragments"]) <= held

    def _add_fragments(self, evidence_id: str, fragment_ids: list[str] | None) -> None:
        """확보한 증거에 발췌를 더한다(None이면 남은 발췌 전부). 본문은 확보한 발췌만 순서대로 잇는다."""
        source = self.case.evidence[evidence_id]
        held = set(self._state["evidenceFragments"].get(evidence_id, ()))
        held |= set(source["fragments"]) if fragment_ids is None else set(fragment_ids)
        ordered = [fid for fid in source["fragments"] if fid in held]
        self._state["evidenceFragments"][evidence_id] = ordered
        self._state["evidence"][evidence_id]["detail"] = " ".join(
            source["fragments"][fid] for fid in ordered
        )

    def _npc_statement(
        self, npc_id: str, action: Mapping[str, Any], request_id: str, causation: str
    ) -> dict[str, Any]:
        """면담 밖의 공식 진술·정정 요청(#76 합의)을 후보 규칙과 위치로 검증해 반영한다.

        후보가 지금 열려 있지 않거나, `publish_statement`에 정정 후보를 쓰거나, `correct_statement`의
        `statementId`가 후보의 정정 대상 기록이 아니면 `UNAVAILABLE`이다. 공식 진술은 조사관에게 하는
        말이므로 조사관과 같은 장소에 있어야 한다(아니면 `NOT_HERE`).
        """
        candidate = self._available_candidate(npc_id, action["statementCandidateId"])
        correcting = action["type"] == "correct_statement"
        if (
            candidate is None
            or (candidate["corrects"] is not None) != correcting
            or (
                correcting and self._published().get(candidate["corrects"]) != action["statementId"]
            )
        ):
            return _rejected("UNAVAILABLE", STATEMENT_UNAVAILABLE_MESSAGE)
        if self.npc_location(npc_id) != self.location_id:
            return _rejected("NOT_HERE", STATEMENT_NOT_HERE_MESSAGE)
        record = self._publish_statement(
            candidate, action.get("utterance"), request_id, causation, turn_event_id=None
        )
        npc = self.case.resident(npc_id)
        self._state["events"].append(
            {
                "eventId": record["eventId"],
                "type": "statement_published",
                "gameMinute": self.game_minute,
                "locationId": self.location_id,
                "sourceId": npc_id,
                "text": f"{npc.name} · 공식 진술 기록",
            }
        )
        self._state["stateVersion"] += 1
        return {"status": "accepted", "eventId": record["eventId"], "replayed": False}

    def _move_npc(
        self, npc_id: str, action: Mapping[str, Any], request_id: str, causation: str
    ) -> dict[str, Any]:
        """승인한 NPC 이동을 반영한다. 출발·도착 장소에 있던 NPC와 이동한 NPC가 서버 이벤트를 본다.

        주민 위치는 조사관 지도에 공개되므로 공개 요약을 남기고 상태 버전을 올린다. 시각은 그대로다.
        """
        npc = self.case.resident(npc_id)
        origin = self.npc_location(npc_id)
        destination = action["locationId"]
        place = self.case.place(destination)
        watchers = {npc_id} | {
            other
            for other, placement in self.resident_placements().items()
            if placement["locationId"] in (origin, destination)
        }
        self._state["npcLocations"][npc_id] = destination
        particles = _particles(place["name"])
        text = f"{npc.name}{_particles(npc.name)['i']} {place['name']}{particles['euro']} 자리를 옮겼다."
        event = self._emit(
            "npc_action_applied",
            {"npcId": npc_id, "action": dict(action)},
            request_id,
            visibility={"kind": "npc", "npcIds": sorted(watchers)},
            summary=text,
            actor_id=npc_id,
            causation_event_id=causation,
            location_id=destination,
        )
        self._state["events"].append(
            {
                "eventId": event["eventId"],
                "type": "npc_action_applied",
                "gameMinute": self.game_minute,
                "locationId": destination,
                "sourceId": npc_id,
                "text": text,
            }
        )
        self._state["stateVersion"] += 1
        return event

    def _visible_objects(self, place: Mapping[str, Any]) -> list[Mapping[str, Any]]:
        """확보한 증거로 열린 조사 대상만 돌려준다. 잠긴 대상은 존재 여부도 드러내지 않는다."""
        acquired = self._state["evidence"]

        def has_all(ids: Any) -> bool:
            return all(item in acquired for item in ids)

        return [
            obj
            for obj in place["objects"]
            if has_all(obj.get("requires", ()))
            and (not obj.get("requiresAny") or any(has_all(group) for group in obj["requiresAny"]))
        ]

    def public_state(self) -> dict[str, Any]:
        """계약 PublicSession. 사건 원본의 비공개 필드는 넣지 않는다."""
        placements = self.resident_placements()
        inspected = set(self._state["inspected"])
        places = []
        for place in self.case.places:
            item = {
                key: place[key]
                for key in ("id", "name", "short", "art", "summary", "activity", "x", "y")
            }
            for key in ("residentX", "residentY"):
                if key in place:
                    item[key] = place[key]
            item["residents"] = [
                npc_id
                for npc_id, placement in placements.items()
                if placement["locationId"] == place["id"]
            ]
            item["objects"] = (
                [
                    {
                        "id": obj["id"],
                        "label": obj["label"],
                        "x": obj["x"],
                        "y": obj["y"],
                        "inspected": obj["id"] in inspected,
                    }
                    for obj in self._visible_objects(place)
                ]
                if place["id"] == self.location_id
                else []
            )
            places.append(item)
        residents = [
            {
                "id": npc.id,
                "locationId": placements[npc.id]["locationId"],
                "name": npc.name,
                "occupation": npc.occupation,
                "activity": placements[npc.id]["activity"],
                "attitude": npc.attitude,
                "portrait": npc.portrait,
                "opening": npc.opening,
            }
            for npc in self.case.residents
        ]
        return copy.deepcopy(
            {
                "sessionId": self.session_id,
                "caseId": self.case.case_id,
                "caseTitle": self.case.title,
                "caseVersion": self.case.case_version,
                "stateVersion": self.state_version,
                "locationId": self.location_id,
                "gameMinute": self.game_minute,
                "places": places,
                "residents": residents,
                "evidence": list(self._state["evidence"].values()),
                "interviews": self._state["interviews"],
                "events": self._state["events"],
                "contractVersion": CONTRACT_VERSION,
            }
        )

    # ---------- 행동 처리 ----------

    def act(
        self,
        request: Any,
        responder: Responder | None = None,
        actor: str = INVESTIGATOR,
        operation: str | None = None,
    ) -> dict[str, Any]:
        """계약 ActionRequest를 검증해 한 번만 반영하고 ActionResult를 돌려준다.

        actor는 인증된 행동 주체다. 같은 요청 ID라도 주체가 다르면 별개의 요청이다.
        operation은 요청 경로다. 생략하면 HTTP `action:<type>`이고, MCP 도구는 `tool:<이름>`을 넘긴다.
        지금 플레이어 행동의 주체는 조사관뿐이다. NPC 행동 요청은 #14·#16에서 연결한다.
        """
        if not isinstance(request, dict) or not set(request) <= {
            "sessionId",
            "requestId",
            "action",
            "expectedStateVersion",
        }:
            return _rejected("INVALID_REQUEST")
        request_id = request.get("requestId")
        action = normalize_action(request.get("action"))
        # 계약은 정수 또는 생략만 허용한다. 명시적인 null은 생략과 구분해 거절한다.
        expected = request.get("expectedStateVersion")
        expected_ok = "expectedStateVersion" not in request or (
            isinstance(expected, int) and not isinstance(expected, bool) and expected >= 0
        )
        if (
            not is_id(request_id)
            or action is None
            or not expected_ok
            or not self._known_targets(action)
        ):
            return _rejected("INVALID_REQUEST")
        if request.get("sessionId") != self.session_id:
            return _rejected("SESSION_MISMATCH")

        if operation is None:
            operation = f"action:{action['type']}"
        key = json.dumps([action, expected], ensure_ascii=False, sort_keys=True)
        prior = self._receipts(actor).get(request_id)
        if prior is not None:
            if self._replay_conflicts(prior, operation, key):
                return {"requestId": request_id, **_rejected("REQUEST_CONFLICT")}
            return {**copy.deepcopy(prior["result"]), "replayed": True}
        if expected is not None and expected != self.state_version:
            result = {"requestId": request_id, **_rejected("STALE_STATE")}
        else:
            result = {"requestId": request_id, **self._apply(action, request_id, responder)}
        if result["status"] != "failed":
            self._receipts(actor)[request_id] = {
                "operation": operation,
                "key": key,
                "result": copy.deepcopy(result),
            }
        return result

    def _known_targets(self, action: Mapping[str, Any]) -> bool:
        """행동이 가리키는 장소·NPC가 조사관에게 허용된 목록(사건의 장소·주민)에 있는지 확인한다.

        조사 대상과 증거는 여기서 보지 않는다. 잠긴 대상과 미획득 증거의 존재를 드러내지 않도록
        각각 `UNAVAILABLE`·`EVIDENCE_NOT_ACQUIRED`로 거절한다.
        """
        if "locationId" in action and self.case.place(action["locationId"]) is None:
            return False
        return "npcId" not in action or self.case.resident(action["npcId"]) is not None

    def _apply(
        self, action: dict[str, Any], request_id: str, responder: Responder | None
    ) -> dict[str, Any]:
        kind = action["type"]
        if kind == "submit_deduction":
            return self._deduce(action["claims"], request_id)
        if kind == "travel":
            return self._travel(action["locationId"], request_id)
        if kind == "inspect":
            return self._inspect(action["objectId"], request_id)
        return self._interview(action, request_id, responder)

    def _deduce(self, claims: list[dict[str, Any]], request_id: str) -> dict[str, Any]:
        """최종 추리를 한 번 판정한다. 확보하지 않은 근거가 하나라도 있으면 판정 전에 거절한다."""
        if self._state["verdict"] is not None:
            return _rejected("UNAVAILABLE", VERDICT_DONE_MESSAGE)
        owned = self._owned_basis()
        if any((ref["type"], ref["id"]) not in owned for c in claims for ref in c["basisRefs"]):
            return _rejected("EVIDENCE_NOT_ACQUIRED", DEDUCTION_BASIS_MESSAGE)
        decided = judge(
            self.case.deduction,
            claims,
            self.latest_statement_candidates(),
            self.acquired_fragments(),
        )
        verdict = {
            "verdictId": f"verdict-{self.session_id[:12]}",
            "ending": decided["ending"],
            "caseSolved": decided["caseSolved"],
            # 마지막 대사는 판정 뒤 별도 요청(#84 `POST /api/deduction/reactions`)으로 정한다.
            "reactionStatus": "pending",
            "claims": decided["claims"],
        }
        self._state["verdict"] = {**verdict, "gameMinute": self.game_minute}
        self._state["stateVersion"] += 1
        self._emit(
            "deduction_decided",
            {"verdictId": verdict["verdictId"]},
            request_id,
            visibility={"kind": "investigator"},
            summary="조사관이 최종 보고서를 제출했다.",
        )
        ending = self.case.deduction.endings[verdict["ending"]]
        return {
            "status": "accepted",
            "title": ending["title"],
            "message": ending["text"],
            "verdict": copy.deepcopy(verdict),
        }

    def _travel(self, location_id: str, request_id: str) -> dict[str, Any]:
        destination = self.case.place(location_id)
        if location_id == self.location_id:
            return {"status": "accepted", "message": "이미 이 장소에 있습니다."}
        self._state["locationId"] = location_id
        self._advance("travel")
        text = f"{destination['name']}에 도착했다."
        event = self._log(
            "travel",
            location_id,
            text,
            request_id,
            {"type": "travel", "locationId": location_id},
            summary=f"조사관이 {destination['name']}에 도착했다.",
            visibility=self._observers(location_id),
        )
        return {"status": "accepted", "eventId": event["eventId"], "message": event["text"]}

    def _inspect(self, object_id: str, request_id: str) -> dict[str, Any]:
        located = next(
            (
                (place["id"], obj)
                for place in self.case.places
                for obj in self._visible_objects(place)
                if obj["id"] == object_id
            ),
            None,
        )
        if located is None:
            return _rejected("UNAVAILABLE")
        location_id, target = located
        if location_id != self.location_id:
            return _rejected("NOT_HERE")
        evidence_id = target.get("evidenceId")
        result = {"status": "accepted", "title": target["label"], "message": target["detail"]}
        if evidence_id is not None:
            result["evidenceId"] = evidence_id
        if object_id in self._state["inspected"]:
            return result
        self._state["inspected"].append(object_id)
        self._advance("inspect")
        text = f"{target['label']} 확인"
        # 다른 경로로 이미 확보한 증거는 다시 등록하지 않고 최초 획득 출처를 보존한다.
        new_evidence = evidence_id is not None and evidence_id not in self._state["evidence"]
        # 자발적 제공으로 일부 발췌만 확보한 증거는 공식 조회가 남은 발췌를 채운다(#16 A 답변).
        more_fragments = self._missing_fragments(evidence_id)
        if new_evidence:
            text += f" · {self.case.evidence[evidence_id]['title']} 확보"
        elif more_fragments:
            text += f" · {self.case.evidence[evidence_id]['title']} 발췌 추가 확보"
        # 같은 장소 NPC가 보는 요약에는 증거 확보 여부를 넣지 않는다. 확보는 조사관만 보는 별도 이벤트다.
        event = self._log(
            "inspect",
            object_id,
            text,
            request_id,
            {"type": "inspect", "objectId": object_id},
            summary="조사관이 {name}{eul} 살펴봤다.".format(**_particles(target["label"])),
            visibility=self._observers(self.location_id),
        )
        if new_evidence:
            self._acquire(evidence_id, event, target["method"], request_id=request_id)
        elif more_fragments:
            self._add_fragments(evidence_id, None)
        return {**result, "eventId": event["eventId"]}

    def _interview(
        self, action: dict[str, str], request_id: str, responder: Responder | None
    ) -> dict[str, Any]:
        npc = self.case.resident(action["npcId"])
        evidence = self._state["evidence"]
        if action["type"] == "present_evidence" and action["evidenceId"] not in evidence:
            return _rejected("EVIDENCE_NOT_ACQUIRED")
        if action["type"] == "present_evidence" and not self._may_present(
            action["evidenceId"], npc.id
        ):
            # 제한 공유 자료(E14)는 공유한 범위 밖 주민에게 제시하지 않는다(#16 A 답변, 사건 설계).
            # 제시하면 응답기 문맥(`presentedEvidence`)으로 본문이 다른 주민에게 넘어가므로 그 전에 거절한다.
            return _rejected("UNAVAILABLE", RESTRICTED_EVIDENCE_MESSAGE)
        promised = action.get("promisedEvidenceId")
        if promised is not None:
            # 약속한 증거는 지금 제시할 수 있는 증거여야 이행 여부를 확인할 수 있다(#17).
            if promised not in evidence:
                return _rejected("EVIDENCE_NOT_ACQUIRED")
            if not self._may_present(promised, npc.id):
                return _rejected("UNAVAILABLE", RESTRICTED_EVIDENCE_MESSAGE)
        if self.npc_location(npc.id) != self.location_id:
            return _rejected("NOT_HERE")
        if action["type"] == "end_interview":
            self._advance("end_interview")
            event = self._log(
                "end_interview",
                npc.id,
                f"{npc.name} 면담 종료",
                request_id,
                action,
                summary=INTERVIEW_SUMMARIES["end_interview"].format(**_particles(npc.name)),
                visibility={"kind": "npc", "npcIds": [npc.id]},
            )
            return {"status": "accepted", "eventId": event["eventId"], "message": event["text"]}

        presented = evidence.get(action.get("evidenceId"))
        context = {
            "caseId": self.case.case_id,
            "caseVersion": self.case.case_version,
            "sessionId": self.session_id,
            "stateVersion": self.state_version,
            "requestId": request_id,
            "locationId": self.location_id,
            "npcId": npc.id,
            "gameMinute": self.game_minute,
            "action": dict(action),
            "previousTurns": copy.deepcopy(self._state["interviews"].get(npc.id, [])),
            "presentedEvidence": (
                {key: presented[key] for key in ("id", "title", "source", "eventTime", "detail")}
                if presented
                else None
            ),
            "statementCandidates": self.statement_candidates(npc.id),
        }
        raw = None
        if responder is not None:
            try:
                raw = responder(copy.deepcopy(context))
            except Exception:  # noqa: BLE001 - 응답기 장애는 상태를 바꾸지 않는 실패로 처리
                raw = None
        reply = parse_interview_reply(raw, context)
        if reply is None:
            # 응답기 장애·계약 불일치는 게임 상태에 적용 요청을 보내기 전 실패다(서버·계약 차이 1-5).
            return {
                "status": "failed",
                "error": error("RESPONSE_UNAVAILABLE"),
                "application": "not_sent",
            }
        candidate = None
        if reply["kind"] == "proposal":
            candidate = self._available_candidate(npc.id, reply["candidateId"])
            if candidate is None:
                # 승인하지 못한 제안은 대사가 있어도 서버 안내만 보인다(#129 계약, #133 리뷰).
                # 제안 대사는 승인하지 못한 진술의 표현이라 지금 공개 범위 안인지 서버가 확인할 수 없다.
                reply = {
                    "kind": "fallback",
                    "utterance": STATEMENT_WITHHELD_NOTICE.format(**_particles(npc.name)),
                }
        if reply["kind"] == "fallback":
            # 대체 응답은 면담 기록·시각·증거·판정 근거에 반영하지 않는다(#16 합의).
            return {"status": "accepted", "message": reply["utterance"], "displayKind": "notice"}
        # 여기까지 온 제안은 승인된 후보다. 대사가 없으면 기준 문구를 쓴다.
        message = reply["utterance"] or candidate["canonicalText"]

        self._advance("interview")
        label = " · 증거 제시" if action["type"] == "present_evidence" else " · 면담 기록"
        # 답변 본문은 서버 이벤트에 넣지 않는다. 공식 진술만 statement_published 이벤트에 담는다.
        # 질문 본문·제시한 증거 ID는 면담 상대만 본다. 같은 장소의 다른 NPC에게는 넘기지 않는다.
        fulfilled = (
            self._open_promise(npc.id, action["evidenceId"])
            if action["type"] == "present_evidence"
            else None
        )
        event = self._log(
            "statement",
            npc.id,
            npc.name + label,
            request_id,
            action,
            summary=INTERVIEW_SUMMARIES[action["type"]].format(**_particles(npc.name)),
            visibility={"kind": "npc", "npcIds": [npc.id]},
            fulfilled_promise=fulfilled,
        )
        self._state["interviews"].setdefault(npc.id, []).append(
            {
                "eventId": event["eventId"],
                "sourceId": npc.id,
                "gameMinute": self.game_minute,
                "kind": "testimony",
                "intent": action["type"],
                "question": action.get("text"),
                "presentedEvidenceId": action.get("evidenceId"),
                "text": message,
            }
        )
        if candidate is None:
            return {
                "status": "accepted",
                "eventId": event["eventId"],
                "message": message,
                "displayKind": "dialogue",
            }
        record = self._publish_statement(
            candidate,
            reply["utterance"],
            request_id,
            causation=event["eventId"],
            turn_event_id=event["eventId"],
        )
        # `title`은 공식 기록의 기준 문구다. 화면은 "공식 진술로 기록됨"과 함께 보여 준다.
        return {
            "status": "accepted",
            "eventId": event["eventId"],
            "message": message,
            "title": record["text"],
            "displayKind": "testimony",
            "statementId": record["statementId"],
        }

    def _open_promise(self, npc_id: str, evidence_id: str) -> str | None:
        """이 증거 제시가 이행하는 약속 이벤트 ID(#17). 없으면 None.

        같은 주민에게 같은 증거를 보여 주겠다고 한 승인된 약속(`promisedEvidenceId`) 가운데 아직 이행되지
        않은 가장 이른 약속이다. 약속 하나는 한 번만 이행된다. 자유 문장으로 이행을 추정하지 않는다.
        """
        promises = []
        fulfilled = set()
        for event in self._state["serverEvents"]:
            if event["type"] != "player_action_applied":
                continue
            payload = event["payload"]
            action = payload["action"]
            if (
                action["type"] == "promise"
                and action.get("npcId") == npc_id
                and action.get("promisedEvidenceId") == evidence_id
            ):
                promises.append(event["eventId"])
            if "fulfilledPromiseEventId" in payload:
                fulfilled.add(payload["fulfilledPromiseEventId"])
        return next((event_id for event_id in promises if event_id not in fulfilled), None)

    # ---------- 내부 기록 ----------

    def _advance(self, cost_key: str) -> None:
        self._state["gameMinute"] += self.case.time_costs[cost_key]

    def _log(
        self,
        kind: str,
        source_id: str,
        text: str,
        request_id: str | None,
        action: Mapping[str, Any] | None = None,
        *,
        summary: str | None = None,
        visibility: Mapping[str, Any] | None = None,
        fulfilled_promise: str | None = None,
    ) -> dict[str, Any]:
        """공개 요약을 남기고 상태 버전을 올린다. 조사관 행동이면 같은 ID의 서버 이벤트도 남긴다.

        공개 요약(`text`)은 조사관 화면용이고, 서버 이벤트의 `summary`는 `visibility`의 주체가 보는 문장이다.
        """
        if action is not None:
            payload: dict[str, Any] = {"action": dict(action)}
            if fulfilled_promise is not None:
                # 이 제시가 이행한 원 약속 이벤트(#17). 면담 상대만 보는 이벤트라 범위가 같다.
                payload["fulfilledPromiseEventId"] = fulfilled_promise
            applied = self._emit(
                "player_action_applied",
                payload,
                request_id,
                visibility=visibility or {"kind": "investigator"},
                summary=summary or text,
            )
            event_id = applied["eventId"]
        else:
            event_id = self._allocate_event_id(len(self._state["serverEvents"]) + 1)
        event = {
            "eventId": event_id,
            "type": PUBLIC_EVENT_TYPES[kind],
            "gameMinute": self.game_minute,
            "locationId": self.location_id,
            "sourceId": source_id,
            "text": text,
        }
        self._state["events"].append(event)
        self._state["stateVersion"] += 1
        return event

    def _observers(self, location_id: str) -> dict[str, Any]:
        """장소의 행동을 볼 수 있는 범위. 그 장소에 있는 NPC, 없으면 조사관만(#61 7절 관찰 범위)."""
        present = [
            npc_id
            for npc_id, placement in self.resident_placements().items()
            if placement["locationId"] == location_id
        ]
        return {"kind": "npc", "npcIds": present} if present else {"kind": "investigator"}

    def _allocate_event_id(self, sequence: int) -> str:
        used = {event["eventId"] for event in self._state["serverEvents"]}
        used.update(event["eventId"] for event in self._state["events"])
        while True:
            event_id = new_event_id(self.session_id, sequence)
            if event_id not in used:
                return event_id

    def _emit(
        self,
        kind: str,
        payload: Mapping[str, Any],
        request_id: str | None,
        *,
        visibility: Mapping[str, Any],
        summary: str,
        actor_id: str = INVESTIGATOR,
        causation_event_id: str | None = None,
        event_id: str | None = None,
        location_id: str | None = None,
    ) -> dict[str, Any]:
        """계약 GameEvent를 서버 이벤트 기록에 더한다. 공개 상태 버전은 바꾸지 않는다.

        location_id를 생략하면 조사관의 현재 장소다. NPC 행동은 그 NPC가 행동한 장소를 넘긴다.
        """
        sequence = len(self._state["serverEvents"]) + 1
        event = {
            "eventId": event_id or self._allocate_event_id(sequence),
            "sequence": sequence,
            "sessionId": self.session_id,
            "type": kind,
            "actorId": actor_id,
            "requestId": request_id,
            "causationEventId": causation_event_id,
            "locationId": location_id or self.location_id,
            "gameMinute": self.game_minute,
            "recordedAt": utc_now(),
            "visibility": copy.deepcopy(dict(visibility)),
            "payload": copy.deepcopy(dict(payload)),
            "summary": summary,
        }
        self._state["serverEvents"].append(event)
        return event

    @staticmethod
    def _can_view(event: Mapping[str, Any], viewer: str) -> bool:
        """조회 주체가 이벤트를 볼 수 있는지. 조사관은 자신이 행동 주체인 이벤트도 본다."""
        visibility = event["visibility"]
        kind = visibility["kind"]
        if kind == "public":
            return True
        if viewer == INVESTIGATOR:
            return kind == "investigator" or event["actorId"] == INVESTIGATOR
        return kind == "npc" and viewer in visibility["npcIds"]

    def _visible_event_ids(self, viewer: str) -> set[str]:
        ids = {
            event["eventId"]
            for event in self._state["serverEvents"]
            if self._can_view(event, viewer)
        }
        if viewer == INVESTIGATOR:
            ids.update(event["eventId"] for event in self._state["events"])
        return ids

    # ---------- 이벤트 커서(#61 4-3) ----------

    @property
    def latest_sequence(self) -> int:
        return len(self._state["serverEvents"])

    def event_page(
        self, viewer: str, after_sequence: Any, limit: Any = DEFAULT_PAGE_LIMIT
    ) -> dict[str, Any]:
        """viewer(조사관 또는 NPC ID)가 볼 수 있는 서버 이벤트를 afterSequence 다음부터 돌려준다.

        걸러진 이벤트도 검사한 것으로 보아 `scannedThroughSequence`가 전진한다. 페이지가 limit에 차면
        마지막으로 돌려준 이벤트에서 멈춘다. 소비자는 `scannedThroughSequence`를 다음 커서로 쓴다.
        """
        if viewer != INVESTIGATOR and self.case.resident(viewer) is None:
            raise CursorError("FORBIDDEN")
        for value, low, high in ((after_sequence, 0, None), (limit, 1, MAX_PAGE_LIMIT)):
            if (
                not isinstance(value, int)
                or isinstance(value, bool)
                or value < low
                or (high is not None and value > high)
            ):
                raise CursorError("INVALID_REQUEST")
        latest = self.latest_sequence
        if after_sequence > latest:
            raise CursorError("STALE_STATE")
        events: list[dict[str, Any]] = []
        scanned = after_sequence
        for event in self._state["serverEvents"][after_sequence:]:
            if len(events) == limit:
                break
            scanned = event["sequence"]
            if self._can_view(event, viewer):
                events.append(copy.deepcopy(event))
        return {
            "events": events,
            "lastDeliveredSequence": events[-1]["sequence"] if events else None,
            "scannedThroughSequence": scanned,
            "hasMore": scanned < latest,
            "latestSequence": latest,
        }

    def _may_present(self, evidence_id: str, npc_id: str) -> bool:
        """조사관이 이 증거를 이 주민에게 제시할 수 있는지. 제한 공유 자료는 `restrictedTo` 주민에게만."""
        restricted = self.case.evidence[evidence_id].get("restrictedTo")
        return restricted is None or npc_id in restricted

    def _acquire(
        self,
        evidence_id: str,
        event: Mapping[str, Any],
        method: str,
        request_id: str | None,
        event_id: str | None = None,
        fragment_ids: list[str] | None = None,
    ) -> None:
        """증거를 확보하고 원인 이벤트(event)를 가리키는 evidence_acquired 서버 이벤트를 남긴다.

        발췌가 있는 증거는 `fragment_ids`(None이면 전부, 공식 조회)만 확보하고 본문도 그 발췌만 담는다.
        판정은 발췌 기록(`evidenceFragments`)을 쓴다.
        """
        if evidence_id in self._state["evidence"]:
            return
        view = self.case.evidence[evidence_id]
        detail = view["detail"]
        if "fragments" in view:
            chosen = set(view["fragments"]) if fragment_ids is None else set(fragment_ids)
            ordered = [fid for fid in view["fragments"] if fid in chosen]
            self._state["evidenceFragments"][evidence_id] = ordered
            detail = " ".join(view["fragments"][fid] for fid in ordered)
        self._state["evidence"][evidence_id] = {
            "id": evidence_id,
            "title": view["title"],
            "kind": view["kind"],
            "source": view["source"],
            "eventTime": view["eventTime"],
            "detail": detail,
            "acquired": {
                "eventId": event["eventId"],
                "sourceId": event["sourceId"],
                "locationId": event["locationId"],
                "gameMinute": event["gameMinute"],
                "method": method,
            },
        }
        # 도착의 첫 초기 증거는 도착 요약과 같은 ID를 쓰므로 원인 이벤트가 없다.
        causation = None if event_id == event["eventId"] else event["eventId"]
        self._emit(
            "evidence_acquired",
            {
                "evidenceId": evidence_id,
                "acquisition": self._state["evidence"][evidence_id]["acquired"],
            },
            request_id,
            visibility={"kind": "investigator"},
            summary=f"{view['title']} 확보",
            actor_id=INVESTIGATOR if request_id is not None else SERVER_ACTOR,
            causation_event_id=causation,
            event_id=event_id,
        )
