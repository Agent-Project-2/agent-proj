"""Verify CASE 01 disclosure with host-approved grants in one mock session."""

from collections.abc import Mapping, Set
from dataclasses import dataclass

from .contracts import ContractError, Contracts, Record


@dataclass(frozen=True)
class FragmentGrant:
    purpose: str
    sender: str
    recipient: str
    fragment_id: str


class E09ContractMock:
    def __init__(self, policy: Record, *, contracts: Contracts | None = None):
        self._contracts = contracts or Contracts()
        evidence = policy["evidence"]
        self._title = evidence["title"]
        self._fragments = dict(evidence["fragments"])
        self._official_lookup = policy["officialLookup"]
        self._deduction_basis = {row["claimType"]: row for row in policy["deductionBasis"]}
        self._voluntary_provider = policy["voluntaryProviderNpcId"]
        self._acquired: set[str] = set()

    def public_evidence(self) -> list[Record]:
        """Project one notebook item and only the investigator's acquired fragments."""
        if not self._acquired:
            return []
        return [
            {
                "id": "E09",
                "title": self._title,
                "fragments": {
                    fragment_id: text
                    for fragment_id, text in self._fragments.items()
                    if fragment_id in self._acquired
                },
            }
        ]

    def acquire_official(
        self, *, location_id: str, acquired_ids: Set[str], official_ids: Set[str]
    ) -> None:
        rule = self._official_lookup
        if location_id != rule["locationId"]:
            raise ContractError("NOT_HERE", "공식 조회 장소에서 시도해 주세요.")
        if rule["requiredEvidenceId"] not in acquired_ids or not any(
            item["id"] in acquired_ids and (not item.get("official") or item["id"] in official_ids)
            for item in rule["alternativeEvidence"]
        ):
            raise ContractError("UNAVAILABLE", "현재 조회할 수 없는 자료입니다.")
        self._acquired.update(rule["fragmentIds"])

    def _authorized_excerpt(
        self, disclosure: FragmentGrant, *, held: Set[str], grants: Set[FragmentGrant]
    ) -> str:
        self._contracts.validate("game", "E09FragmentId", disclosure.fragment_id)
        if disclosure not in grants:
            raise ContractError("FORBIDDEN", "이 발췌를 공개할 권한이 없습니다.")
        if disclosure.fragment_id not in held:
            raise ContractError("EVIDENCE_NOT_ACQUIRED", "현재 사용할 수 없는 발췌입니다.")
        return self._fragments[disclosure.fragment_id]

    def transfer(
        self,
        sender: str,
        recipient: str,
        fragment_id: str,
        *,
        locations: Mapping[str, str],
        held: Set[str],
        grants: Set[FragmentGrant],
    ) -> Record:
        if sender == recipient or recipient == "investigator" or sender == "investigator":
            raise ContractError("FORBIDDEN", "허용된 NPC 간 전달만 처리할 수 있습니다.")
        disclosure = FragmentGrant("transfer", sender, recipient, fragment_id)
        text = self._authorized_excerpt(disclosure, held=held, grants=grants)
        if sender not in locations or locations[sender] != locations.get(recipient):
            raise ContractError("NOT_HERE", "현재 장소에서 전달할 수 없습니다.")
        return {
            "senderNpcId": sender,
            "recipientNpcId": recipient,
            "originSourceRef": {"type": "evidence", "id": "E09"},
            "fragmentId": fragment_id,
            "visibility": {"kind": "npc", "npcIds": [recipient]},
            "summary": text,
        }

    def acquire_voluntary(
        self, sender: str, fragment_id: str, *, held: Set[str], grants: Set[FragmentGrant]
    ) -> None:
        if sender != self._voluntary_provider:
            raise ContractError("FORBIDDEN", "이 발췌를 공개할 권한이 없습니다.")
        disclosure = FragmentGrant("voluntary", sender, "investigator", fragment_id)
        self._authorized_excerpt(disclosure, held=held, grants=grants)
        self._acquired.add(fragment_id)

    def check_basis(self, claim_type: str, basis: Record, *, acquired_ids: Set[str]) -> bool:
        self._contracts.validate("game", "E09FragmentBasis", basis)
        if basis["fragmentId"] not in self._acquired:
            raise ContractError("EVIDENCE_NOT_ACQUIRED", "현재 사용할 수 없는 발췌입니다.")
        rule = self._deduction_basis.get(claim_type)
        return (
            rule is not None
            and rule["basis"] == basis
            and set(rule["requiredEvidenceIds"]) <= acquired_ids
        )
