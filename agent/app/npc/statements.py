"""Consume the game host's current official statement projection."""

from .contracts import ContractError, Record

STATEMENT_ACTIONS = frozenset({"publish_statement", "correct_statement"})
# These introductions add no claim to the host-certified text.
_INTRODUCTIONS = ("", "말씀드리겠습니다. ", "제가 아는 것은 이렇습니다. ")


def scoped_statements(
    npc_id: str, interview: Record, context: Record | None = None
) -> dict[str, Record]:
    """Resolve an authenticated projection after schema validation."""
    inner = interview.get("statementCandidates")
    outer = (context or {}).get("statementCandidates")
    if inner is not None and outer is not None and inner != outer:
        raise ContractError("INVALID_REQUEST", "공식 진술 후보 문맥이 서로 다릅니다.")
    candidates = outer if outer is not None else inner or []
    if any(row["speakerNpcId"] != npc_id for row in candidates):
        raise ContractError("FORBIDDEN", "현재 NPC에게 허용된 진술 후보만 사용할 수 있습니다.")
    by_id = {row["candidateId"]: row for row in candidates}
    if len(by_id) != len(candidates):
        raise ContractError("INVALID_REQUEST", "공식 진술 후보 ID가 중복되었습니다.")
    return by_id


def verified_utterance(candidate: Record, proposal: object) -> str | None:
    """Allow the exact approved claim with an optional reviewed introduction."""
    if isinstance(proposal, str) and 1 <= len(proposal) <= 500:
        if any(proposal == prefix + candidate["canonicalText"] for prefix in _INTRODUCTIONS):
            return proposal
    return None
