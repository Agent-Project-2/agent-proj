"""최종 추리 판정(#15, TodoList 3-27).

사건의 고정 진실과 플레이어가 이 세션에서 확보한 근거만으로 결말을 정한다. 모델·Skill 출력은
입력으로 받지 않으므로 AI가 판정이나 사건 진실을 바꿀 수 없다.

- 주장은 선택 값이 정답이고, 제출한 근거가 인정 조합 하나를 모두 포함해야 `proven`이다.
  조합 밖의 근거를 덧붙여도 되지만 무관한 근거만으로는 입증되지 않는다.
- 다른 주장의 입증이 필요한 주장(동기)은 같은 제출에서 그 주장이 입증돼야 한다.
- 범인으로 Bad 대상(태석)을 고르면 Bad, 현재 사건 주장이 모두 입증되면 Normal,
  일곱 주장이 모두 입증되면 True, 그 밖에는 Incomplete다.
- 진술 근거는 승인된 공식 진술(`statementId`)만 채점에 쓴다(#76·#73 합의). 근거 조합의
  `statement:<후보 ID>` 항목은 그 후보로 승인된 진술이 제출 근거에 있어야 채워진다. 정정 사슬은
  마지막 승인 진술만 센다(호출한 쪽이 넘기는 `statements`가 사슬의 마지막 기록만 담는다). 일반 면담
  답변(면담 이벤트 ID)은 소유 여부만 확인하고 채점하지 않는다.
- 발췌 근거(#73·#119 합의): 근거 조합의 `<증거 ID>#<발췌 ID>` 항목은 그 증거를 제출했고 조사관이 그
  발췌를 확보했을 때만 채워진다. 제출 형식은 증거 단위(`{"type": "evidence", "id": "E09"}`) 그대로다.
  과거 사건은 E07과 `E09#e09-protection`, 실제 신원은 `E09#e09-identity`로 본다. 증거 보유만으로 발췌의
  입증을 대신하지 않는다.
"""

from typing import Any, Mapping

from app.game.case_data import FRAGMENT_PROOF_SEPARATOR, STATEMENT_PROOF_PREFIX, DeductionRules


def judge(
    rules: DeductionRules,
    claims: list[Mapping[str, Any]],
    statements: Mapping[str, str] | None = None,
    fragments: Mapping[str, frozenset[str]] | None = None,
) -> dict[str, Any]:
    """검증을 마친 주장 목록으로 엔딩과 주장별 입증 상태를 정한다. 근거 소유 확인은 호출한 쪽 몫이다.

    statements는 채점에 쓸 공식 진술의 `statementId → 후보 ID`다(정정 사슬의 마지막 기록만).
    fragments는 조사관이 확보한 발췌의 `증거 ID → 발췌 ID 집합`이다.
    """
    statements = statements or {}
    fragments = fragments or {}
    submitted = {claim["claimType"]: claim for claim in claims}
    proven: set[str] = set()

    def evidence_ids(claim: Mapping[str, Any]) -> set[str]:
        """채점 가능한 근거: 증거 ID, 확보한 발췌의 `<증거 ID>#<발췌 ID>`, 승인된 공식 진술."""
        basis = {ref["id"] for ref in claim["basisRefs"] if ref["type"] == "evidence"}
        basis.update(
            f"{evidence_id}{FRAGMENT_PROOF_SEPARATOR}{fragment_id}"
            for evidence_id in list(basis)
            for fragment_id in fragments.get(evidence_id, ())
        )
        basis.update(
            STATEMENT_PROOF_PREFIX + statements[ref["id"]]
            for ref in claim["basisRefs"]
            if ref["type"] == "statement" and ref["id"] in statements
        )
        return basis

    # 선행 주장이 없는 주장을 먼저 채점해야 동기처럼 다른 입증에 기대는 주장을 판단할 수 있다.
    ordered = sorted(rules.claims.values(), key=lambda rule: rule.requires_proven is not None)
    for rule in ordered:
        claim = submitted.get(rule.claim_type)
        if claim is None or claim["valueId"] != rule.answer:
            continue
        basis = evidence_ids(claim)
        if not any(proof <= basis for proof in rule.proofs):
            continue
        if rule.requires_proven is not None and rule.requires_proven not in proven:
            continue
        proven.add(rule.claim_type)

    culprit = submitted.get("culprit")
    if culprit is not None and culprit["valueId"] == rules.bad_culprit:
        ending = "bad"
    elif set(rules.current_claims) <= proven:
        ending = "true" if proven >= set(rules.claims) else "normal"
    else:
        ending = "incomplete"

    return {
        "ending": ending,
        "caseSolved": ending in ("true", "normal"),
        "claims": [
            {
                "claimType": claim["claimType"],
                "basisRefs": [dict(ref) for ref in claim["basisRefs"]],
                "status": "proven" if claim["claimType"] in proven else "unproven",
            }
            for claim in claims
        ],
    }
