import json
from pathlib import Path

import pytest
from app.game.case_data import load_case
from jsonschema import Draft202012Validator
from referencing import Registry, Resource

CONTRACTS = Path(__file__).resolve().parents[3] / "shared" / "contracts" / "npc" / "schemas"
SCHEMA_BASE = "https://github.com/Agent-Project-2/agent-proj/contracts/npc"


@pytest.fixture(scope="session")
def case():
    return load_case("case-01")


@pytest.fixture(scope="session")
def contract():
    """#5 공통 계약 스키마(`<schema>.schema.json#/$defs/<이름>`)로 검증하는 함수."""
    resources = []
    for path in sorted(CONTRACTS.glob("*.schema.json")):
        schema = json.loads(path.read_text(encoding="utf-8"))
        resources.append((schema["$id"], Resource.from_contents(schema)))
    registry = Registry().with_resources(resources)

    def validate(instance, definition, schema="game"):
        ref = f"{SCHEMA_BASE}/{schema}.schema.json#/$defs/{definition}"
        validator = Draft202012Validator({"$ref": ref}, registry=registry)
        errors = sorted(validator.iter_errors(instance), key=lambda item: list(item.path))
        assert not errors, [f"{list(e.path)}: {e.message}" for e in errors]

    return validate
