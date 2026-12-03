"""규칙 기반 일상 일정.

게임 시각만으로 NPC의 위치·활동을 계산한다. 모델 호출이나 외부 입력을 사용하지 않으므로
같은 시각에는 항상 같은 결과가 나온다. 주요 행동(#16)은 이 일정 위에 별도로 승인된다.
"""

from dataclasses import dataclass

from app.game.case_data import MINUTES_PER_DAY, Resident


@dataclass(frozen=True)
class Placement:
    location_id: str
    activity: str


def placement_at(resident: Resident, game_minute: int) -> Placement:
    """수사 첫날 자정 기준 누적 분을 하루 안의 시각으로 바꿔 해당 일정 칸을 찾는다."""
    minute_of_day = game_minute % MINUTES_PER_DAY
    for slot in resident.schedule:
        if slot.from_minute <= minute_of_day < slot.to_minute:
            return Placement(slot.location_id, slot.activity)
    raise LookupError(f"{resident.id}: {minute_of_day}분의 일정이 없습니다.")
