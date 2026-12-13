"""확정 판정 뒤 주민의 마지막 대사(#84, 상위 #39).

- 대상은 이 세션에서 조사관이 실제로 면담한 주민이다. 처음 면담한 순서로 보여 준다. 면담한 주민이
  없으면 마지막 대사도 없다(사건 설계 "현재 세션에서 실제로 접한 NPC 반응을 연동 우선").
- 대사는 주입된 반응기(`EndingReactor`, A의 #83 `ending_reaction()`을 #39에서 연결)가 만든다.
  반응기는 주민마다 아래 요청을 받아 계약 `EndingReaction`을 돌려준다.
  `{sessionId, caseId, caseVersion, npcId, verdict, previousTurns, approvedStatements}`
  `verdict`는 계약 `Verdict`, `previousTurns`는 그 주민과의 면담 기록(면담 문맥의 `previousTurns`와 같은
  형식)이다. `approvedStatements`는 이 세션에서 승인된 계약 `StatementRecord` 중 그 주민이 열람할 수 있는
  것(공개 범위 `public`, 또는 `npc`에 그 주민 포함)을 승인 순서대로 담는다. 정정 전 기록도 남기며,
  정정 관계는 `correctsStatementId`로 알 수 있다. A `ending_reaction()`의 `visibleStatements`는 이 목록
  안에서만 고를 수 있다(#84 댓글).
  기억·관계·수사 요약으로 `EndingContext`를 채우는 일은 A의 NPC 상태 호스트 몫이다.
- 반응기가 없거나, 예외를 내거나, 계약에 맞지 않는 값을 돌려주면 그 주민만 사건 데이터의 엔딩별
  기본 대사(`reactionFallback`, `status: "fallback"`)로 바꾼다. 다른 주민의 생성 대사는 유지한다.
- 판정 ID·엔딩·주장 입증 상태는 대사 결과와 관계없이 그대로다. 대사는 판정마다 한 번만 정해 저장하고,
  다시 요청하거나 재접속하면 저장한 대사를 돌려준다.
- 판정의 `reactionStatus`는 대사를 정한 뒤 모든 대사가 생성됐으면 `generated`, 하나라도 기본 대사이거나
  대상 주민이 없으면 `fallback`이다.
"""

import copy
import re
from collections.abc import Callable, Mapping, Sequence
from typing import Any

from app.game.case_data import CaseDefinition

EndingReactor = Callable[[dict[str, Any]], Mapping[str, Any]]

REACTION_FIELDS = frozenset({"verdictId", "npcId", "status", "text", "basisRefs"})
REACTION_STATUSES = frozenset({"generated", "fallback"})
# 계약 `SourceRef`(core.schema.json)의 필드·종류·식별자 형식.
SOURCE_REF_FIELDS = frozenset({"type", "id"})
SOURCE_REF_TYPES = frozenset({"evidence", "statement", "memory", "case_record", "event"})
SOURCE_REF_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,119}")
MAX_TEXT_LENGTH = 2000
VERDICT_FIELDS = ("verdictId", "ending", "caseSolved", "reactionStatus", "claims")
# 브라우저에 보내는 마지막 대사 필드. 근거 참조(basisRefs)는 NPC 기억의 내부 참조라 보내지 않는다.
PUBLIC_REACTION_FIELDS = ("npcId", "status", "text")
NON_SPACE = re.compile(r"\S")


def public_verdict(verdict: Mapping[str, Any]) -> dict[str, Any]:
    """저장된 판정에서 계약 `Verdict` 필드만 고른다."""
    return {key: copy.deepcopy(verdict[key]) for key in VERDICT_FIELDS}


def public_reactions(verdict: Mapping[str, Any]) -> list[dict[str, Any]] | None:
    """화면용 마지막 대사. 아직 정하지 않았으면 None이다."""
    reactions = verdict.get("reactions")
    if reactions is None:
        return None
    return [{key: item[key] for key in PUBLIC_REACTION_FIELDS} for item in reactions]


def readable_by(visibility: Mapping[str, Any], npc_id: str) -> bool:
    """계약 `Visibility`를 그 주민이 열람할 수 있는지. 조사관·서버 전용은 주민이 볼 수 없다."""
    return visibility.get("kind") == "public" or (
        visibility.get("kind") == "npc" and npc_id in visibility.get("npcIds", [])
    )


def reaction_requests(
    case: CaseDefinition,
    session_id: str,
    verdict: Mapping[str, Any],
    interviews: Mapping[str, list[Mapping[str, Any]]],
    npc_ids: list[str],
    statements: Sequence[Mapping[str, Any]] = (),
) -> list[dict[str, Any]]:
    """면담한 주민마다 반응기에 넘길 요청을 만든다. 사건 진실·비공개 증거는 넣지 않는다.

    `statements`는 세션의 승인된 `StatementRecord` 목록(`GameSession.official_statements()`)이다.
    """
    return [
        {
            "sessionId": session_id,
            "caseId": case.case_id,
            "caseVersion": case.case_version,
            "npcId": npc_id,
            "verdict": public_verdict(verdict),
            "previousTurns": copy.deepcopy(list(interviews.get(npc_id, []))),
            "approvedStatements": [
                copy.deepcopy(dict(record))
                for record in statements
                if readable_by(record["visibility"], npc_id)
            ],
        }
        for npc_id in npc_ids
        if case.resident(npc_id) is not None
    ]


def _fallback(case: CaseDefinition, request: Mapping[str, Any]) -> dict[str, Any]:
    verdict = request["verdict"]
    return {
        "verdictId": verdict["verdictId"],
        "npcId": request["npcId"],
        "status": "fallback",
        "text": case.deduction.endings[verdict["ending"]]["reactionFallback"],
        "basisRefs": [],
    }


def _valid_source_ref(value: Any) -> bool:
    return (
        isinstance(value, Mapping)
        and set(value) == SOURCE_REF_FIELDS
        and isinstance(value["type"], str)
        and value["type"] in SOURCE_REF_TYPES
        and isinstance(value["id"], str)
        and SOURCE_REF_ID.fullmatch(value["id"]) is not None
    )


def _valid(value: Any, request: Mapping[str, Any]) -> bool:
    """반응기 결과가 이 판정·주민의 계약 `EndingReaction`인지 확인한다. 모델 출력은 신뢰하지 않는다.

    필드 값의 형식부터 확인하므로 배열·객체 같은 잘못된 값도 예외 없이 False가 된다.
    """
    if not isinstance(value, Mapping) or set(value) != REACTION_FIELDS:
        return False
    status, text, basis_refs = value["status"], value["text"], value["basisRefs"]
    return (
        isinstance(value["verdictId"], str)
        and value["verdictId"] == request["verdict"]["verdictId"]
        and isinstance(value["npcId"], str)
        and value["npcId"] == request["npcId"]
        and isinstance(status, str)
        and status in REACTION_STATUSES
        and isinstance(text, str)
        and 0 < len(text) <= MAX_TEXT_LENGTH
        and NON_SPACE.search(text) is not None
        and isinstance(basis_refs, list)
        and all(_valid_source_ref(item) for item in basis_refs)
    )


def settle_reactions(
    case: CaseDefinition,
    requests: list[dict[str, Any]],
    reactor: EndingReactor | None,
) -> tuple[list[dict[str, Any]], str]:
    """주민별 마지막 대사와 판정의 reactionStatus를 정한다. 게임 상태는 바꾸지 않는다."""
    reactions = []
    for request in requests:
        reaction = None
        if reactor is not None:
            try:
                value = reactor(copy.deepcopy(request))
                if _valid(value, request):
                    reaction = copy.deepcopy(dict(value))
                    reaction["text"] = reaction["text"].strip()
            except Exception:  # noqa: BLE001 - 반응기 장애·시간 초과·검증 중 오류는 그 주민의 기본 대사로 처리
                reaction = None
        if reaction is None:
            reaction = _fallback(case, request)
        reactions.append(reaction)
    generated = bool(reactions) and all(item["status"] == "generated" for item in reactions)
    return reactions, "generated" if generated else "fallback"
