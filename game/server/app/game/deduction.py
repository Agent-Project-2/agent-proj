"""최종 추리 판정(#15, TodoList 3-27).

사건의 고정 진실과 플레이어가 이 세션에서 확보한 근거만으로 결말을 정한다. 모델·Skill 출력은
입력으로 받지 않으므로 AI가 판정이나 사건 진실을 바꿀 수 없다.

- 주장은 선택 값이 정답이고, 제출한 근거가 인정 조합 하나를 모두 포함해야 `proven`이다.
  조합 밖의 근거를 덧붙여도 되지만 무관한 근거만으로는 입증되지 않는다.
- 다른 주장의 입증이 필요한 주장(동기)은 같은 제출에서 그 주장이 입증돼야 한다.
- 범인으로 Bad 대상(태석)을 고르면 Bad, 현재 사건 주장이 모두 입증되면 Normal,
  일곱 주장이 모두 입증되면 True, 그 밖에는 Incomplete다.
- 진술(`statement`) 근거는 소유 여부만 확인한다. 진술 조합의 채점은 공개 진술 기록(#10·#16)이
  생긴 뒤 연결한다.
"""

from typing import Any, Mapping

from app.game.case_data import DeductionRules


def judge(rules: DeductionRules, claims: list[Mapping[str, Any]]) -> dict[str, Any]:
    """검증을 마친 주장 목록으로 엔딩과 주장별 입증 상태를 정한다. 근거 소유 확인은 호출한 쪽 몫이다."""
    submitted = {claim["claimType"]: claim for claim in claims}
    proven: set[str] = set()

    def evidence_ids(claim: Mapping[str, Any]) -> set[str]:
        return {ref["id"] for ref in claim["basisRefs"] if ref["type"] == "evidence"}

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
