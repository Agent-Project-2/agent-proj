import json

import pytest

from agent.app.npc.case_01 import CASE_ID, CASE_VERSION
from agent.app.npc.contracts import CONTRACTS, ContractError, Contracts
from agent.app.npc.e09_contract_mock import E09ContractMock, FragmentGrant

PROTECTION = "e09-protection"
IDENTITY = "e09-identity"


@pytest.fixture
def policy():
    return json.loads((CONTRACTS / "examples/e09-disclosure.json").read_text(encoding="utf-8"))


@pytest.fixture
def mock(policy):
    return E09ContractMock(policy)


def test_fixture_uses_current_case_and_provenance(policy):
    assert (policy["caseId"], policy["caseVersion"]) == (CASE_ID, CASE_VERSION)
    assert policy["voluntaryProviderNpcId"] == "seonwoo"
    assert policy["evidence"]["title"] == "보호기관 한정 회신"
    assert "한지우와 이선우는 동일인" in policy["evidence"]["fragments"][IDENTITY]
    assert "이선우" not in policy["evidence"]["fragments"][PROTECTION]
    for row in policy["deductionBasis"]:
        Contracts().validate("game", "E09FragmentBasis", row["basis"])


@pytest.mark.parametrize(
    ("acquired", "official"),
    [({"E07", "E08"}, set()), ({"E07", "E06"}, {"E06"})],
)
def test_official_lookup_acquires_both_fragments_one_evidence(mock, policy, acquired, official):
    assert mock.public_evidence() == []
    for _ in range(2):
        mock.acquire_official(location_id="archive", acquired_ids=acquired, official_ids=official)
    assert mock.public_evidence() == [policy["evidence"]]
    rules = policy["deductionBasis"]
    for row in rules:
        assert mock.check_basis(row["claimType"], row["basis"], acquired_ids=acquired)
    past, identity = rules
    assert not mock.check_basis(past["claimType"], identity["basis"], acquired_ids=acquired)
    assert not mock.check_basis(identity["claimType"], past["basis"], acquired_ids=acquired)
    assert not mock.check_basis(past["claimType"], past["basis"], acquired_ids=set())


def test_official_lookup_requires_relevant_records(mock):
    for acquired, official in (({"E07", "E06"}, set()), ({"E08"}, set())):
        with pytest.raises(ContractError) as error:
            mock.acquire_official(
                location_id="archive", acquired_ids=acquired, official_ids=official
            )
        assert error.value.code == "UNAVAILABLE"
    assert mock.public_evidence() == []


def test_voluntary_acquisition_requires_matching_grant_and_possession(mock, policy):
    grant = FragmentGrant("voluntary", "seonwoo", "investigator", PROTECTION)
    for fragment_id, held, expected in (
        (IDENTITY, {PROTECTION, IDENTITY}, "FORBIDDEN"),
        (PROTECTION, {IDENTITY}, "EVIDENCE_NOT_ACQUIRED"),
    ):
        with pytest.raises(ContractError) as error:
            mock.acquire_voluntary("seonwoo", fragment_id, held=held, grants={grant})
        assert error.value.code == expected
    assert mock.public_evidence() == []
    mock.acquire_voluntary("seonwoo", PROTECTION, held={PROTECTION}, grants={grant})
    notebook = mock.public_evidence()
    assert [row["id"] for row in notebook] == ["E09"]
    assert "이선우" not in json.dumps(notebook, ensure_ascii=False)
    assert list(notebook[0]["fragments"]) == [PROTECTION]
    past, identity = policy["deductionBasis"]
    assert mock.check_basis("pastIncident", past["basis"], acquired_ids={"E07"})
    with pytest.raises(ContractError) as error:
        mock.check_basis("actualIdentity", identity["basis"], acquired_ids={"E07"})
    assert error.value.code == "EVIDENCE_NOT_ACQUIRED"
    mock.acquire_official(location_id="archive", acquired_ids={"E07", "E08"}, official_ids=set())
    assert mock.public_evidence() == [policy["evidence"]]


def test_transfer_checks_fragment_purpose_recipient_and_location(mock, policy):
    grant = FragmentGrant("transfer", "seonwoo", "haewon", PROTECTION)
    locations = {"seonwoo": "clinic", "haewon": "clinic", "yeojin": "clinic"}
    for recipient, fragment, approved, code in (
        ("haewon", IDENTITY, grant, "FORBIDDEN"),
        ("yeojin", PROTECTION, grant, "FORBIDDEN"),
        (
            "haewon",
            PROTECTION,
            FragmentGrant("voluntary", "seonwoo", "haewon", PROTECTION),
            "FORBIDDEN",
        ),
    ):
        with pytest.raises(ContractError) as error:
            mock.transfer(
                "seonwoo",
                recipient,
                fragment,
                locations=locations,
                held={PROTECTION, IDENTITY},
                grants={approved},
            )
        assert error.value.code == code
    with pytest.raises(ContractError) as error:
        mock.transfer(
            "seonwoo",
            "haewon",
            PROTECTION,
            locations={**locations, "haewon": "cafe"},
            held={PROTECTION},
            grants={grant},
        )
    assert error.value.code == "NOT_HERE"
    payload = mock.transfer(
        "seonwoo", "haewon", PROTECTION, locations=locations, held={PROTECTION}, grants={grant}
    )
    assert payload["visibility"] == {"kind": "npc", "npcIds": ["haewon"]}
    assert payload["summary"] == policy["evidence"]["fragments"][PROTECTION]
    assert payload["originSourceRef"] == {"type": "evidence", "id": "E09"}
    assert mock.public_evidence() == []


def test_fragment_cannot_be_used_as_standalone_evidence_id():
    with pytest.raises(ContractError) as error:
        Contracts().validate(
            "game",
            "E09FragmentBasis",
            {"type": "evidence", "id": PROTECTION, "fragmentId": PROTECTION},
        )
    assert error.value.code == "INVALID_REQUEST"
