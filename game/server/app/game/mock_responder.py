"""화면 확인용 고정 면담 응답(TodoList 1-21)과 마지막 대사(#84).

A(김민경)의 #10 응답기와 #83 마지막 대사 생성을 대신하지 않는다. 대화 진입과 면담 기록 표시를 확인할 때만
`GAME_MOCK_RESPONDER=1`로 켠다. 문장 앞에 `[Mock 응답]`을 붙여 실제 NPC 응답과 구분한다.
"""

from collections.abc import Mapping
from typing import Any

PREFIX = "[Mock 응답] "
REPLIES = {
    "question": "질문을 받았습니다. 실제 답변은 NPC 응답(#10)을 연결한 뒤 표시됩니다.",
    "persuade": "설득을 들었습니다. 협조 여부는 NPC 판단(#10)을 연결한 뒤 정해집니다.",
    "promise": "약속을 기억해 두겠습니다. 약속 이행 여부는 이후 판단에 반영됩니다.",
}


def mock_responder(context: dict[str, Any]) -> str:
    """계약 InterviewContext를 받아 행동 종류별 고정 문장을 돌려준다."""
    presented = context.get("presentedEvidence")
    if presented is not None:
        return f"{PREFIX}제시한 「{presented['title']}」을 확인했습니다. 실제 반응은 #10 연결 후 표시됩니다."
    return PREFIX + REPLIES.get(context["action"]["type"], REPLIES["question"])


ENDING_LINES = {
    "true": "끝까지 확인해 주셨군요.",
    "normal": "여기까지 밝혀 주셨네요.",
    "bad": "그렇게 정리하시는군요.",
    "incomplete": "아직 확인할 게 남았네요.",
}


def mock_ending_reactor(request: Mapping[str, Any]) -> dict[str, Any]:
    """판정별 고정 마지막 대사. 실제 생성 대사(#83)와 구분하도록 `[Mock 응답]`을 붙인다."""
    verdict = request["verdict"]
    return {
        "verdictId": verdict["verdictId"],
        "npcId": request["npcId"],
        "status": "generated",
        "text": PREFIX + ENDING_LINES[verdict["ending"]],
        "basisRefs": [],
    }
