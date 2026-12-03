"""읽기 전용 사건 정의를 불러온다.

사건 원본은 서버 안에서만 읽고, 공개 상태는 session 모듈이 허용 필드만 직렬화한다.
"""

import json
from dataclasses import dataclass
from functools import cache
from pathlib import Path
from types import MappingProxyType
from typing import Any, Mapping

DATA_DIR = Path(__file__).with_name("data")
MINUTES_PER_DAY = 1440
# 계약 EvidenceAcquisition.method 중 조사 대상이 쓰는 값. 자발적 제공은 NPC 행동 요청(#16)으로 처리한다.
ACQUISITION_METHODS = frozenset({"dispatch", "inspection", "official_record"})


@dataclass(frozen=True)
class ScheduleSlot:
    from_minute: int
    to_minute: int
    location_id: str
    activity: str


@dataclass(frozen=True)
class Resident:
    id: str
    name: str
    occupation: str
    attitude: str
    portrait: str
    opening: str
    schedule: tuple[ScheduleSlot, ...]


@dataclass(frozen=True)
class CaseDefinition:
    case_id: str
    case_version: str
    title: str
    start_location_id: str
    start_minute: int
    initial_evidence: tuple[str, ...]
    arrival_source_id: str
    arrival_text: str
    time_costs: Mapping[str, int]
    places: tuple[Mapping[str, Any], ...]
    residents: tuple[Resident, ...]
    evidence: Mapping[str, Mapping[str, str]]

    def place(self, location_id: str) -> Mapping[str, Any] | None:
        return next((place for place in self.places if place["id"] == location_id), None)

    def resident(self, npc_id: str) -> Resident | None:
        return next((npc for npc in self.residents if npc.id == npc_id), None)


class CaseDataError(ValueError):
    pass


def _freeze(value: Any) -> Any:
    if isinstance(value, dict):
        return MappingProxyType({key: _freeze(item) for key, item in value.items()})
    if isinstance(value, list):
        return tuple(_freeze(item) for item in value)
    return value


def _check_schedule(resident_id: str, slots: list[ScheduleSlot], place_ids: set[str]) -> None:
    """하루(0~1440분)를 빈틈과 겹침 없이 덮어야 규칙 이동이 항상 한 위치를 낸다."""
    cursor = 0
    for slot in sorted(slots, key=lambda item: item.from_minute):
        if slot.from_minute != cursor or slot.to_minute <= slot.from_minute:
            raise CaseDataError(f"{resident_id}: 일정은 하루를 연속으로 덮어야 합니다.")
        if slot.location_id not in place_ids:
            raise CaseDataError(f"{resident_id}: 등록되지 않은 장소 {slot.location_id}")
        cursor = slot.to_minute
    if cursor != MINUTES_PER_DAY:
        raise CaseDataError(f"{resident_id}: 일정이 하루 끝까지 이어지지 않습니다.")


def _check_object(obj: Mapping[str, Any], evidence: Mapping[str, Any]) -> None:
    """조사 대상의 증거·획득 방식·해금 조건이 사건 정의와 맞는지 확인한다."""
    groups = [obj.get("requires", []), *obj.get("requiresAny", [])]
    if "requiresAny" in obj and not obj["requiresAny"]:
        raise CaseDataError(f"{obj['id']}: requiresAny가 비어 있습니다.")
    unknown = [item for group in groups for item in group if item not in evidence]
    if unknown:
        raise CaseDataError(f"{obj['id']}: 정의되지 않은 해금 증거 {unknown}")
    evidence_id = obj.get("evidenceId")
    if evidence_id is None:
        if "method" in obj:
            raise CaseDataError(f"{obj['id']}: 증거 없는 대상에 획득 방식이 있습니다.")
        return
    if evidence_id not in evidence:
        raise CaseDataError(f"{obj['id']}: 정의되지 않은 증거 {evidence_id}")
    if obj.get("method") not in ACQUISITION_METHODS:
        raise CaseDataError(f"{obj['id']}: 획득 방식이 올바르지 않습니다.")
    if any(evidence_id in group for group in groups):
        raise CaseDataError(f"{obj['id']}: 자기 증거를 해금 조건으로 쓸 수 없습니다.")


def parse_case(raw: Mapping[str, Any]) -> CaseDefinition:
    place_ids = {place["id"] for place in raw["places"]}
    if len(place_ids) != len(raw["places"]):
        raise CaseDataError("장소 ID가 중복됩니다.")
    if raw["startLocationId"] not in place_ids:
        raise CaseDataError("시작 장소가 등록되지 않았습니다.")
    object_ids = [obj["id"] for place in raw["places"] for obj in place["objects"]]
    if len(set(object_ids)) != len(object_ids):
        raise CaseDataError("조사 대상 ID가 중복됩니다.")
    missing = [item for item in raw["initialEvidence"] if item not in raw["evidence"]]
    if missing:
        raise CaseDataError(f"초기 증거 정의가 없습니다: {missing}")
    for place in raw["places"]:
        for obj in place["objects"]:
            _check_object(obj, raw["evidence"])

    residents = []
    for npc in raw["residents"]:
        slots = [
            ScheduleSlot(
                from_minute=slot["fromMinute"],
                to_minute=slot["toMinute"],
                location_id=slot["locationId"],
                activity=slot["activity"],
            )
            for slot in npc["schedule"]
        ]
        _check_schedule(npc["id"], slots, place_ids)
        residents.append(
            Resident(
                id=npc["id"],
                name=npc["name"],
                occupation=npc["occupation"],
                attitude=npc["attitude"],
                portrait=npc["portrait"],
                opening=npc["opening"],
                schedule=tuple(sorted(slots, key=lambda item: item.from_minute)),
            )
        )
    if len({npc.id for npc in residents}) != len(residents):
        raise CaseDataError("NPC ID가 중복됩니다.")

    return CaseDefinition(
        case_id=raw["caseId"],
        case_version=raw["caseVersion"],
        title=raw["title"],
        start_location_id=raw["startLocationId"],
        start_minute=raw["startMinute"],
        initial_evidence=tuple(raw["initialEvidence"]),
        arrival_source_id=raw["arrival"]["sourceId"],
        arrival_text=raw["arrival"]["text"],
        time_costs=_freeze(raw["timeCosts"]),
        places=_freeze(raw["places"]),
        residents=tuple(residents),
        evidence=_freeze(raw["evidence"]),
    )


@cache
def load_case(case_id: str = "case-01") -> CaseDefinition:
    path = DATA_DIR / f"{case_id}.json"
    return parse_case(json.loads(path.read_text(encoding="utf-8")))
