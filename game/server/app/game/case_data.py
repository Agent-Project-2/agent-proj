"""읽기 전용 사건 정의를 불러온다.

사건 원본은 서버 안에서만 읽고, 공개 상태는 session 모듈이 허용 필드만 직렬화한다.
"""

import json
from dataclasses import dataclass, field
from functools import cache
from pathlib import Path
from types import MappingProxyType
from typing import Any, Mapping

DATA_DIR = Path(__file__).with_name("data")
MINUTES_PER_DAY = 1440
# 계약 EvidenceAcquisition.method 중 조사 대상이 쓰는 값. 자발적 제공은 NPC 행동 요청(#16)으로 처리한다.
ACQUISITION_METHODS = frozenset({"dispatch", "inspection", "official_record"})
# 계약 Deduction.claims[].claimType과 Verdict.ending의 값.
CLAIM_TYPES = (
    "culprit",
    "method",
    "motive",
    "victim",
    "pastIncident",
    "actualIdentity",
    "protectionMotive",
)
ENDINGS = ("true", "normal", "bad", "incomplete")
# 엔딩마다 필요한 문구. reactionFallback은 적응형 마지막 대사(#39)가 없거나 실패할 때의 주민 기본 대사다(#84).
ENDING_TEXT_FIELDS = ("title", "text", "reactionFallback")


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
class ClaimRule:
    """주장 하나의 정답과 인정하는 근거 조합. 정답·조합은 서버 밖으로 내보내지 않는다."""

    claim_type: str
    label: str
    question: str
    options: tuple[Mapping[str, str], ...]
    answer: str
    proofs: tuple[frozenset[str], ...]
    requires_proven: str | None
    # 필요한 근거의 종류만 적은 안내(플레이 테스트 피드백). 정답·증거 ID는 담지 않는다.
    basis_hint: str = ""


@dataclass(frozen=True)
class DeductionRules:
    claims: Mapping[str, ClaimRule]
    current_claims: tuple[str, ...]
    bad_culprit: str
    endings: Mapping[str, Mapping[str, str]]

    def public_options(self) -> list[dict[str, Any]]:
        """화면에 보여 줄 주장·선택지. 정답과 근거 조합은 넣지 않는다."""
        return [
            {
                "claimType": rule.claim_type,
                "label": rule.label,
                "question": rule.question,
                "current": rule.claim_type in self.current_claims,
                "options": [dict(option) for option in rule.options],
                "basisHint": rule.basis_hint,
                "requiresProven": rule.requires_proven,
            }
            for rule in self.claims.values()
        ]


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
    deduction: DeductionRules
    # 공식 진술 후보(#76 합의 StatementCandidate + B 서버 규칙 `excludedBy`). 후보 ID → 후보.
    statement_candidates: Mapping[str, Mapping[str, Any]] = field(default_factory=dict)
    # 인물 관계(#13 3-14). 알려진 관계와 조사로 드러나는 사실. 공개 범위는 session이 거른다.
    relationships: tuple[Mapping[str, Any], ...] = ()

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


def _is_fragment_id(value: Any) -> bool:
    """발췌 ID는 계약 Id 형식(core.schema.json `^[A-Za-z0-9][A-Za-z0-9_.-]{0,119}$`)을 따른다."""
    return (
        isinstance(value, str)
        and 0 < len(value) <= 120
        and value.isascii()
        and value[0].isalnum()
        and all(char.isalnum() or char in "_.-" for char in value)
    )


def _check_fragments(evidence_id: str, item: Mapping[str, Any]) -> None:
    """발췌(#73 E09)는 공개·전달 단위다. 본문은 발췌를 순서대로 이은 것과 같아야 한다.

    증거 하나를 여러 발췌로 나눠도 획득·판정은 증거 단위로 센다. 발췌 원문을 한 곳에서만
    고치도록 본문과 발췌가 어긋나면 사건 데이터를 불러오지 않는다.
    """
    fragments = item["fragments"]
    if (
        not isinstance(fragments, dict)
        or not fragments
        or not all(
            _is_fragment_id(key) and isinstance(text, str) and text
            for key, text in fragments.items()
        )
    ):
        raise CaseDataError(
            f"{evidence_id}: 발췌(fragments)는 ID별 비어 있지 않은 문구여야 합니다."
        )
    if item["detail"] != " ".join(fragments.values()):
        raise CaseDataError(f"{evidence_id}: 본문(detail)이 발췌를 이은 문구와 다릅니다.")


SHARE_FRAGMENT_FIELDS = frozenset({"summary", "knownBy", "openedByPresentation"})


def _check_share_fragments(
    evidence_id: str, item: Mapping[str, Any], resident_ids: set[str]
) -> None:
    """NPC 간 전달 발췌(#82 합의 5). 서버가 사실 조건·권한을 확인해 후보를 공급하는 근거다.

    - `knownBy`: 처음부터 이 발췌를 직접 아는 주민.
    - `openedByPresentation`: 조사관이 이 증거를 제시한 주민도 전달할 수 있는지.
    - `summary`: 승인 이벤트에 남길 문장. 증거에 같은 ID의 발췌(`fragments`)가 있으면 그 문구를 쓰고
      따로 적지 않는다.
    """
    own = item.get("fragments", {})
    shares = item["shareFragments"]
    if not isinstance(shares, dict) or not shares:
        raise CaseDataError(f"{evidence_id}: 전달 발췌(shareFragments)가 비어 있습니다.")
    for fragment_id, share in shares.items():
        where = f"{evidence_id} 전달 발췌 {fragment_id}"
        if not _is_fragment_id(fragment_id) or not isinstance(share, dict):
            raise CaseDataError(f"{where}: 형식이 올바르지 않습니다.")
        if not {"knownBy", "openedByPresentation"} <= set(share) <= SHARE_FRAGMENT_FIELDS:
            raise CaseDataError(f"{where}: 필드가 올바르지 않습니다.")
        if not isinstance(share["knownBy"], list) or not set(share["knownBy"]) <= resident_ids:
            raise CaseDataError(f"{where}: 사건에 없는 주민이 있습니다.")
        if not isinstance(share["openedByPresentation"], bool):
            raise CaseDataError(f"{where}: openedByPresentation은 참·거짓이어야 합니다.")
        if fragment_id in own:
            if "summary" in share:
                raise CaseDataError(f"{where}: 증거 발췌 문구를 쓰므로 summary를 두지 않습니다.")
        elif not isinstance(share.get("summary"), str) or not share["summary"].strip():
            raise CaseDataError(f"{where}: 승인 이벤트에 남길 summary가 필요합니다.")


def check_time_point(point: Any) -> bool:
    """계약 core TimePoint(label·day·range) 형식인지 확인한다."""
    if not isinstance(point, Mapping):
        return False
    kind = point.get("kind")

    def minute(value: Any) -> bool:
        return (
            isinstance(value, int) and not isinstance(value, bool) and 0 <= value < MINUTES_PER_DAY
        )

    def offset(value: Any) -> bool:
        return isinstance(value, int) and not isinstance(value, bool)

    if kind == "label":
        label = point.get("label")
        return (
            set(point) == {"kind", "label"}
            and isinstance(label, str)
            and 0 < len(label.strip()) <= 120
        )
    if kind == "day":
        return (
            set(point) == {"kind", "dayOffset", "minute"}
            and offset(point["dayOffset"])
            and minute(point["minute"])
        )
    if kind == "range":
        return (
            set(point) == {"kind", "dayOffset", "fromMinute", "toMinute"}
            and offset(point["dayOffset"])
            and minute(point["fromMinute"])
            and minute(point["toMinute"])
            and point["fromMinute"] <= point["toMinute"]
        )
    return False


def time_order(point: Mapping[str, Any]) -> tuple[int, int] | None:
    """시각을 비교할 수 있는 (일 차이, 시작 분). 순서를 정할 수 없는 label은 None이다."""
    if point["kind"] == "day":
        return (point["dayOffset"], point["minute"])
    if point["kind"] == "range":
        return (point["dayOffset"], point["fromMinute"])
    return None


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


# 판정 근거 조합에서 공식 진술 후보를 가리키는 접두사. 예: "statement:haewon-push-and-fall".
STATEMENT_PROOF_PREFIX = "statement:"
# 판정 근거 조합에서 증거의 발췌를 가리키는 구분자(#73·#119 합의). 예: "E09#e09-identity".
FRAGMENT_PROOF_SEPARATOR = "#"


def _parse_deduction(
    raw: Mapping[str, Any],
    evidence: Mapping[str, Any],
    candidates: Mapping[str, Any] | None = None,
) -> DeductionRules:
    """판정 규칙이 계약의 주장 종류·엔딩을 모두 덮고 정의된 증거·진술 후보만 쓰는지 확인한다.

    근거 조합의 항목은 증거 ID, `<증거 ID>#<발췌 ID>`(확보한 발췌, #73·#119 합의) 또는
    `statement:<후보 ID>`(승인된 공식 진술, #76·#73 합의)다. 발췌를 가진 증거는 발췌로만 쓴다.
    """
    candidates = candidates or {}

    def known(item: str) -> bool:
        if item.startswith(STATEMENT_PROOF_PREFIX):
            return item[len(STATEMENT_PROOF_PREFIX) :] in candidates
        evidence_id, separator, fragment_id = item.partition(FRAGMENT_PROOF_SEPARATOR)
        source = evidence.get(evidence_id)
        if source is None:
            return False
        if separator:
            return fragment_id in source.get("fragments", {})
        # 발췌가 있는 증거를 증거 단위로 쓰면 보유 표시만으로 발췌 입증을 대신하게 된다.
        return "fragments" not in source

    claims = {}
    for item in raw["claims"]:
        claim_type = item["claimType"]
        if claim_type not in CLAIM_TYPES or claim_type in claims:
            raise CaseDataError(f"판정: 주장 종류 {claim_type}가 올바르지 않거나 중복됩니다.")
        option_ids = [option["id"] for option in item["options"]]
        if len(set(option_ids)) != len(option_ids) or item["answer"] not in option_ids:
            raise CaseDataError(f"판정: {claim_type}의 선택지와 정답이 맞지 않습니다.")
        if not item["proofs"] or any(not proof for proof in item["proofs"]):
            raise CaseDataError(f"판정: {claim_type}에 근거 조합이 없습니다.")
        unknown = [eid for proof in item["proofs"] for eid in proof if not known(eid)]
        if unknown:
            raise CaseDataError(f"판정: {claim_type}에 정의되지 않은 증거·진술 후보 {unknown}")
        claims[claim_type] = ClaimRule(
            claim_type=claim_type,
            label=item["label"],
            question=item["question"],
            options=_freeze(item["options"]),
            answer=item["answer"],
            proofs=tuple(frozenset(proof) for proof in item["proofs"]),
            requires_proven=item.get("requiresProven"),
            basis_hint=item.get("basisHint", ""),
        )
    if set(claims) != set(CLAIM_TYPES):
        raise CaseDataError("판정: 모든 주장 종류의 규칙이 필요합니다.")
    for rule in claims.values():
        if rule.requires_proven not in (None, *claims) or rule.requires_proven == rule.claim_type:
            raise CaseDataError(f"판정: {rule.claim_type}의 선행 주장이 올바르지 않습니다.")
    current = tuple(raw["currentClaims"])
    if not current or not set(current) <= set(claims):
        raise CaseDataError("판정: 현재 사건 주장이 올바르지 않습니다.")
    if raw["badCulprit"] not in [option["id"] for option in claims["culprit"].options]:
        raise CaseDataError("판정: Bad 엔딩의 범인 선택지가 없습니다.")
    if set(raw["endings"]) != set(ENDINGS):
        raise CaseDataError("판정: 네 가지 기본 엔딩 문구가 필요합니다.")
    for ending_id, ending in raw["endings"].items():
        if not all(
            isinstance(ending.get(key), str) and ending[key].strip() for key in ENDING_TEXT_FIELDS
        ):
            raise CaseDataError(
                f"판정: {ending_id} 엔딩의 제목·설명·기본 마지막 대사가 필요합니다."
            )
    return DeductionRules(
        claims=MappingProxyType(
            dict(sorted(claims.items(), key=lambda i: CLAIM_TYPES.index(i[0])))
        ),
        current_claims=current,
        bad_culprit=raw["badCulprit"],
        endings=_freeze(raw["endings"]),
    )


CANDIDATE_FIELDS = frozenset(
    {"candidateId", "speakerNpcId", "canonicalText", "basisRefs", "requires", "corrects"}
)
CANDIDATE_OPTIONAL = frozenset({"topicRefs", "excludedBy"})
REQUIRE_KEYS = frozenset({"evidenceIds", "statementCandidateIds", "observedEventTypes"})


def _parse_statement_candidates(
    items: list[Mapping[str, Any]], resident_ids: set[str], evidence: Mapping[str, Any]
) -> dict[str, Mapping[str, Any]]:
    """공식 진술 후보를 검증한다. 참조하는 NPC·증거·후보가 모두 사건 데이터에 있어야 한다."""
    candidates: dict[str, Mapping[str, Any]] = {}
    for item in items:
        candidate_id = item.get("candidateId")
        if not CANDIDATE_FIELDS <= set(item) <= CANDIDATE_FIELDS | CANDIDATE_OPTIONAL:
            raise CaseDataError(f"진술 후보 {candidate_id}: 필드가 올바르지 않습니다.")
        if candidate_id in candidates:
            raise CaseDataError(f"진술 후보 {candidate_id}: ID가 중복됩니다.")
        if item["speakerNpcId"] not in resident_ids:
            raise CaseDataError(f"진술 후보 {candidate_id}: 사건에 없는 발화자입니다.")
        if not isinstance(item["canonicalText"], str) or not item["canonicalText"].strip():
            raise CaseDataError(f"진술 후보 {candidate_id}: 기준 문구가 비어 있습니다.")
        if any(
            ref.get("type") != "evidence" or ref.get("id") not in evidence
            for ref in item["basisRefs"]
        ):
            raise CaseDataError(f"진술 후보 {candidate_id}: 근거는 사건의 증거만 둘 수 있습니다.")
        if not set(item["requires"]) <= REQUIRE_KEYS or any(
            eid not in evidence for eid in item["requires"].get("evidenceIds", ())
        ):
            raise CaseDataError(f"진술 후보 {candidate_id}: 공개 조건이 올바르지 않습니다.")
        candidates[candidate_id] = item
    for candidate_id, item in candidates.items():
        linked = [
            *item["requires"].get("statementCandidateIds", ()),
            *item.get("excludedBy", ()),
            *([item["corrects"]] if item["corrects"] is not None else []),
        ]
        if any(other not in candidates or other == candidate_id for other in linked):
            raise CaseDataError(f"진술 후보 {candidate_id}: 정의되지 않은 후보를 참조합니다.")
        corrected = candidates.get(item["corrects"]) if item["corrects"] else None
        if corrected is not None and corrected["speakerNpcId"] != item["speakerNpcId"]:
            raise CaseDataError(
                f"진술 후보 {candidate_id}: 다른 발화자의 진술은 정정할 수 없습니다."
            )
    return candidates


RELATIONSHIP_FIELDS = frozenset({"id", "between", "label", "facts"})
FACT_FIELDS = frozenset({"id", "title", "text", "requires"})
FACT_REQUIRE_KEYS = frozenset({"evidenceIds", "fragments", "statementCandidateIds"})


def _filled(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _check_fact_requires(
    where: str, requires: Any, evidence: Mapping[str, Any], candidates: Mapping[str, Any]
) -> None:
    if not isinstance(requires, Mapping) or not requires or not set(requires) <= FACT_REQUIRE_KEYS:
        raise CaseDataError(f"{where}: 공개 조건(requires)이 올바르지 않습니다.")
    if any(eid not in evidence for eid in requires.get("evidenceIds", ())):
        raise CaseDataError(f"{where}: 정의되지 않은 증거를 조건으로 씁니다.")
    for evidence_id, ids in requires.get("fragments", {}).items():
        known = evidence.get(evidence_id, {}).get("fragments", {})
        if not ids or any(fragment_id not in known for fragment_id in ids):
            raise CaseDataError(f"{where}: 정의되지 않은 증거 발췌를 조건으로 씁니다.")
    if any(cid not in candidates for cid in requires.get("statementCandidateIds", ())):
        raise CaseDataError(f"{where}: 정의되지 않은 진술 후보를 조건으로 씁니다.")


def _parse_relationships(
    items: list[Mapping[str, Any]],
    resident_ids: set[str],
    evidence: Mapping[str, Any],
    candidates: Mapping[str, Any],
) -> list[Mapping[str, Any]]:
    """인물 관계를 검증한다. 관계는 사건의 서로 다른 두 주민 사이이고, 사실마다 공개 조건이 있어야 한다."""
    relationship_ids: set[str] = set()
    fact_ids: set[str] = set()
    pairs: set[frozenset[str]] = set()
    for item in items:
        where = f"관계 {item.get('id')}"
        if (
            set(item) != RELATIONSHIP_FIELDS
            or not _filled(item["label"])
            or not isinstance(item["facts"], list)
        ):
            raise CaseDataError(f"{where}: 필드가 올바르지 않습니다.")
        between = item["between"]
        pair = frozenset(between) if isinstance(between, list) else frozenset()
        if len(pair) != 2 or len(between) != 2 or not pair <= resident_ids:
            raise CaseDataError(f"{where}: 사건의 서로 다른 주민 두 명이어야 합니다.")
        if item["id"] in relationship_ids or pair in pairs:
            raise CaseDataError(f"{where}: 관계 ID나 주민 쌍이 중복됩니다.")
        relationship_ids.add(item["id"])
        pairs.add(pair)
        for fact in item["facts"]:
            fact_where = f"{where} 사실 {fact.get('id')}"
            if set(fact) != FACT_FIELDS or not (_filled(fact["title"]) and _filled(fact["text"])):
                raise CaseDataError(f"{fact_where}: 필드가 올바르지 않습니다.")
            if fact["id"] in fact_ids:
                raise CaseDataError(f"{fact_where}: 사실 ID가 중복됩니다.")
            fact_ids.add(fact["id"])
            _check_fact_requires(fact_where, fact["requires"], evidence, candidates)
    return items


def parse_case(raw: Mapping[str, Any]) -> CaseDefinition:
    place_ids = {place["id"] for place in raw["places"]}
    if len(place_ids) != len(raw["places"]):
        raise CaseDataError("장소 ID가 중복됩니다.")
    if raw["startLocationId"] not in place_ids:
        raise CaseDataError("시작 장소가 등록되지 않았습니다.")
    object_ids = [obj["id"] for place in raw["places"] for obj in place["objects"]]
    if len(set(object_ids)) != len(object_ids):
        raise CaseDataError("조사 대상 ID가 중복됩니다.")
    for evidence_id, item in raw["evidence"].items():
        if "fragments" in item:
            _check_fragments(evidence_id, item)
        if "shareFragments" in item:
            _check_share_fragments(evidence_id, item, {npc["id"] for npc in raw["residents"]})
        if not check_time_point(item.get("eventAt")):
            raise CaseDataError(f"{evidence_id}: 사건 시각(eventAt)이 TimePoint 형식이 아닙니다.")
        if "recordedAt" in item and not check_time_point(item["recordedAt"]):
            raise CaseDataError(
                f"{evidence_id}: 기록 시각(recordedAt)이 TimePoint 형식이 아닙니다."
            )
        # 자발적 제공(#16 합의): 그 증거를 건넬 수 있는 주민. 제공 여부는 A의 NPC 판단이 정한다.
        holders = item.get("voluntaryHolders", [])
        known = {npc["id"] for npc in raw["residents"]}
        if not isinstance(holders, list) or any(holder not in known for holder in holders):
            raise CaseDataError(f"{evidence_id}: 자발적 제공 주민이 사건에 없습니다.")
        # 제한 공유 자료(E14, #16 A 답변): 조사관이 제시해 보여 줄 수 있는 주민. 없으면 제한이 없다.
        restricted = item.get("restrictedTo")
        if restricted is not None and (
            not isinstance(restricted, list)
            or not restricted
            or any(npc_id not in known for npc_id in restricted)
        ):
            raise CaseDataError(f"{evidence_id}: 제한 공유 주민이 사건에 없습니다.")
    missing = [item for item in raw["initialEvidence"] if item not in raw["evidence"]]
    if missing:
        raise CaseDataError(f"초기 증거 정의가 없습니다: {missing}")
    for place in raw["places"]:
        for obj in place["objects"]:
            _check_object(obj, raw["evidence"])

    residents = []
    resident_ids = {npc["id"] for npc in raw["residents"]}
    candidates = _parse_statement_candidates(
        raw.get("statementCandidates", []), resident_ids, raw["evidence"]
    )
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
    relationships = _parse_relationships(
        raw.get("relationships", []), resident_ids, raw["evidence"], candidates
    )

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
        deduction=_parse_deduction(raw["deduction"], raw["evidence"], candidates),
        statement_candidates=_freeze(candidates),
        relationships=_freeze(relationships),
    )


@cache
def load_case(case_id: str = "case-01") -> CaseDefinition:
    path = DATA_DIR / f"{case_id}.json"
    return parse_case(json.loads(path.read_text(encoding="utf-8")))
