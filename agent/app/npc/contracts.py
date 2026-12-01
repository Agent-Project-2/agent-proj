"""Python validation and principal types for the shared NPC contract."""

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator, FormatChecker, ValidationError
from referencing import Registry, Resource

Record = dict[str, Any]
CONTRACTS = Path(__file__).resolve().parents[3] / "shared/contracts/npc"


class ContractError(ValueError):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code

    @property
    def payload(self) -> dict[str, str]:
        return {"code": self.code, "message": str(self)}


class Contracts:
    def __init__(self):
        schemas = {
            path.name.split(".")[0]: json.loads(path.read_text(encoding="utf-8"))
            for path in (CONTRACTS / "schemas").glob("*.schema.json")
        }
        self._schemas = schemas
        self._registry = Registry().with_resources(
            (schema["$id"], Resource.from_contents(schema)) for schema in schemas.values()
        )

    def validate(self, group: str, name: str, value: object) -> None:
        schema_id = self._schemas[group]["$id"]
        try:
            Draft202012Validator(
                {"$ref": f"{schema_id}#/$defs/{name}"},
                registry=self._registry,
                format_checker=FormatChecker(),
            ).validate(value)
        except ValidationError as exc:
            raise ContractError("INVALID_REQUEST", "공통 계약에 맞는 입력이 필요합니다.") from exc


@dataclass(frozen=True)
class NpcPrincipal:
    """Identity supplied by the host outside all model/tool arguments."""

    session_id: str
    npc_id: str


def can_read(visibility: Record, npc_id: str) -> bool:
    return visibility["kind"] == "public" or (
        visibility["kind"] == "npc" and npc_id in visibility["npcIds"]
    )
