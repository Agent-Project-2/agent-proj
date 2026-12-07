import hashlib
import json
from pathlib import Path

import pytest
from app.game.case_data import load_case
from jsonschema import Draft202012Validator
from referencing import Registry, Resource

FIXED_RECORDED_AT = "2026-12-06T05:00:00.000Z"


def stable_event_id(session_id, sequence):
    """테스트용 결정적 이벤트 ID. 실제 서버는 무작위 값을 쓴다(#61 4-1)."""
    digest = hashlib.sha256(f"{session_id}:{sequence}".encode()).hexdigest()
    return f"ev-{digest[:12]}"


@pytest.fixture(scope="session", autouse=True)
def deterministic_events():
    """예시·회귀 비교를 위해 같은 프로세스의 이벤트 ID와 기록 시각을 고정한다.

    모듈 범위 fixture보다 먼저 적용되도록 세션 범위로 둔다. 하위 프로세스(MCP 서버)는 무작위 값을 쓴다.
    """
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr("app.game.session.new_event_id", stable_event_id)
        patch.setattr("app.game.session.utc_now", lambda: FIXED_RECORDED_AT)
        yield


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
