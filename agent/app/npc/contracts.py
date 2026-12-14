"""Python validation and principal types for the shared NPC contract."""

import json
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator, FormatChecker, ValidationError
from referencing import Registry, Resource

Record = dict[str, Any]
CONTRACTS = Path(__file__).resolve().parents[3] / "shared/contracts/npc"
CONTRACT_VERSION = 1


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
        if (group, name) in {("mcp", "VersionedResult"), ("game", "VersionedPublicSession")}:
            version = value.get("contractVersion") if isinstance(value, dict) else None
            if type(version) is not int or version != CONTRACT_VERSION:
                raise ContractError("INVALID_REQUEST", "지원되는 공통 계약 버전이 필요합니다.")
        schema_id = self._schemas[group]["$id"]
        try:
            Draft202012Validator(
                {"$ref": f"{schema_id}#/$defs/{name}"},
                registry=self._registry,
                format_checker=FormatChecker(),
            ).validate(value)
        except ValidationError as exc:
            raise ContractError("INVALID_REQUEST", "공통 계약에 맞는 입력이 필요합니다.") from exc

    def mcp_result(self, name: str, outcome: Record) -> Record:
        result = {"contractVersion": CONTRACT_VERSION, "name": name, "outcome": outcome}
        self.validate("mcp", "VersionedResult", result)
        return result

    def validate_npc_event(self, event: Record) -> None:
        """Read existing journal inputs and require full metadata on host envelopes."""
        if (
            isinstance(event, dict)
            and {"actorId", "locationId", "visibility", "summary"} & event.keys()
        ):
            self.validate_host_event(event)
        else:
            self.validate("game", "NpcJournalEvent", event)

    def validate_host_event(self, event: Record) -> None:
        self.validate("game", "GameEvent", event)
        try:
            datetime.fromisoformat(event["recordedAt"])
        except ValueError as exc:
            raise ContractError(
                "INVALID_REQUEST", "유효한 UTC 이벤트 기록 시각이 필요합니다."
            ) from exc
        if event["type"] == "information_shared":
            payload = event["payload"]
            recipient = payload["recipientNpcId"]
            if (
                event["actorId"] != payload["senderNpcId"]
                or recipient not in event["visibility"]["npcIds"]
                or recipient not in payload["visibility"]["npcIds"]
                or not set(event["visibility"]["npcIds"]) <= set(payload["visibility"]["npcIds"])
            ):
                raise ContractError("FORBIDDEN", "허용된 수신 기억에만 적용할 수 있습니다.")


@dataclass(frozen=True)
class NpcPrincipal:
    """Identity supplied by the host outside all model/tool arguments."""

    session_id: str
    npc_id: str


def can_read(visibility: Record, npc_id: str) -> bool:
    return visibility["kind"] == "public" or (
        visibility["kind"] == "npc" and npc_id in visibility["npcIds"]
    )


def meeting_target(event: Record) -> str | None:
    """Return the addressee of a server-approved meeting request."""
    if event["type"] == "npc_action_applied":
        action = event["payload"]["action"]
        if action["type"] == "request_meeting":
            return action["targetNpcId"]
    return None
