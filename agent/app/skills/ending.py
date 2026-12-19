"""Read-only host entry point for adaptive ending reactions."""

from collections.abc import Callable, Sequence
from copy import deepcopy

from agent.app.npc.contracts import ContractError, NpcPrincipal, Record
from agent.app.npc.state import NpcSession
from agent.app.skills.runtime import (
    ENDING_FALLBACK,
    INTERVIEW_SKILL,
    GameSkills,
    Judgment,
)


def fallback_ending(principal: NpcPrincipal, verdict: Record) -> Record:
    return {
        "verdictId": verdict["verdictId"],
        "npcId": principal.npc_id,
        "status": "fallback",
        "text": ENDING_FALLBACK[verdict["ending"]],
        "basisRefs": [],
    }


async def ending_reaction(
    skills: GameSkills,
    state: NpcSession,
    principal: NpcPrincipal,
    ending: Record,
    *,
    verdict: Record,
    interview: Record,
    approved_statements: Sequence[Record] = (),
    pressure: int = 0,
    on_judgment: Callable[[Judgment], None] | None = None,
) -> Record:
    """Use the host's session-bound verdict, interview, and approved statement records.

    The host must obtain these records from its authorized session data. Only
    the public reaction is returned. The optional hook is internal to the host.
    """
    ending, verdict = deepcopy((ending, verdict))
    skills.contracts.validate("game", "EndingContext", ending)
    skills.contracts.validate("game", "Verdict", verdict)
    skills.contracts.validate("agent", "InterviewContext", interview)
    state.require_owner(principal, ending["sessionId"], ending["npcId"])
    state.require_owner(principal, interview["sessionId"], interview["npcId"])
    if (
        ending["caseVersion"] != interview.get("caseVersion")
        or ending["verdictId"] != verdict["verdictId"]
        or ending["ending"] != verdict["ending"]
        or any(row not in approved_statements for row in ending["visibleStatements"])
    ):
        raise ContractError("FORBIDDEN", "현재 판정과 승인된 문맥만 사용할 수 있습니다.")

    try:
        context = state.context(
            principal,
            interview,
            relationships=ending["relationships"],
            pressure=pressure,
        )
        result = await skills.ending(principal, context, ending)
    except OSError as exc:
        result = Judgment(
            fallback_ending(principal, verdict),
            INTERVIEW_SKILL,
            failure="timeout" if isinstance(exc, TimeoutError) else "context_error",
            stage="context",
            result_source="host_fallback",
        )
    if on_judgment is not None:
        on_judgment(result)
    return result.value
