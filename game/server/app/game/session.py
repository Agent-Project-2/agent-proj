"""게임 세션: 위치·시간·이벤트와 행동 검증.

- 사건 정의(CaseDefinition)는 읽기 전용이고, 세션은 진행 중 바뀌는 상태만 가진다.
- 행동은 `(sessionId, requestId)`로 한 번만 반영한다. 같은 요청의 재전송은 기존 결과를
  `replayed: true`로 돌려주고, 같은 ID에 다른 행동이 오면 `REQUEST_CONFLICT`로 거절한다.
- NPC 위치·활동은 schedule 모듈의 규칙으로만 계산한다. 일상 이동은 LLM을 호출하지 않는다.
- 면담 응답은 주입된 responder(#10 A 담당)가 만든다. 없거나 실패하면 상태를 바꾸지 않고
  `RESPONSE_UNAVAILABLE`을 돌려준다.
"""

import copy
import json
import re
from typing import Any, Callable, Mapping

from app.game.case_data import CaseDefinition
from app.game.schedule import placement_at

SNAPSHOT_VERSION = 1
ID_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,119}$")
MAX_TEXT_LENGTH = 240
SPEECH_ACTIONS = frozenset({"question", "persuade", "promise"})
INTERVIEW_ACTIONS = SPEECH_ACTIONS | {"present_evidence"}
ACTION_FIELDS = {
    "travel": ("locationId",),
    "inspect": ("objectId",),
    "question": ("npcId", "text"),
    "persuade": ("npcId", "text"),
    "promise": ("npcId", "text"),
    "present_evidence": ("npcId", "evidenceId"),
    "end_interview": ("npcId",),
}
ERROR_MESSAGES = {
    "INVALID_REQUEST": "요청 내용을 확인해 주세요.",
    "SESSION_MISMATCH": "조사 세션이 바뀌었습니다. 현재 기록을 다시 불러오세요.",
    "REQUEST_CONFLICT": "같은 요청 번호에 다른 행동이 담겼습니다.",
    "STALE_STATE": "조사 상태가 바뀌었습니다. 최신 상태를 확인해 주세요.",
    "NOT_HERE": "먼저 해당 장소로 이동해 주세요.",
    "UNAVAILABLE": "현재 이용할 수 없는 대상입니다.",
    "EVIDENCE_NOT_ACQUIRED": "이 수사에서 확보한 증거만 제시할 수 있습니다.",
    "RESPONSE_UNAVAILABLE": "면담 응답을 받지 못했습니다. 다시 시도해 주세요.",
}

Responder = Callable[[dict[str, Any]], str]


class SnapshotError(ValueError):
    """저장본의 버전이나 사건이 현재 서버와 맞지 않는다."""


def error(code: str) -> dict[str, str]:
    return {"code": code, "message": ERROR_MESSAGES[code]}


def _rejected(code: str) -> dict[str, Any]:
    return {"status": "rejected", "error": error(code)}


def is_id(value: Any) -> bool:
    return isinstance(value, str) and ID_PATTERN.fullmatch(value) is not None


def normalize_action(action: Any) -> dict[str, str] | None:
    """계약의 PlayerAction 중 이 이슈가 처리하는 행동만 정규화한다. 잘못되면 None."""
    if not isinstance(action, dict) or not isinstance(action.get("type"), str):
        return None
    fields = ACTION_FIELDS.get(action["type"])
    if fields is None or set(action) != {"type", *fields}:
        return None
    normalized = {"type": action["type"]}
    for field in fields:
        value = action[field]
        if field == "text":
            if not isinstance(value, str) or len(value) > MAX_TEXT_LENGTH or not value.strip():
                return None
            normalized[field] = value.strip()
        elif is_id(value):
            normalized[field] = value
        else:
            return None
    return normalized


class GameSession:
    def __init__(self, case: CaseDefinition, session_id: str, state: dict[str, Any]):
        self.case = case
        self.session_id = session_id
        self._state = state

    # ---------- 생성·저장·복원 ----------

    @classmethod
    def new(cls, case: CaseDefinition, session_id: str) -> "GameSession":
        if not is_id(session_id):
            raise ValueError("세션 ID 형식이 올바르지 않습니다.")
        session = cls(
            case,
            session_id,
            {
                "locationId": case.start_location_id,
                "gameMinute": case.start_minute,
                "stateVersion": 0,
                "evidence": {},
                "inspected": [],
                "interviews": {},
                "events": [],
                "receipts": {},
            },
        )
        arrival = session._log("arrival", case.arrival_source_id, case.arrival_text, None)
        for evidence_id in case.initial_evidence:
            session._acquire(evidence_id, arrival, "dispatch")
        return session

    def to_snapshot(self) -> dict[str, Any]:
        return {
            "snapshotVersion": SNAPSHOT_VERSION,
            "sessionId": self.session_id,
            "caseId": self.case.case_id,
            "caseVersion": self.case.case_version,
            "state": copy.deepcopy(self._state),
        }

    @classmethod
    def from_snapshot(cls, case: CaseDefinition, snapshot: Mapping[str, Any]) -> "GameSession":
        if snapshot.get("snapshotVersion") != SNAPSHOT_VERSION:
            raise SnapshotError("지원하지 않는 저장본 버전입니다.")
        if (snapshot.get("caseId"), snapshot.get("caseVersion")) != (
            case.case_id,
            case.case_version,
        ):
            raise SnapshotError("현재 사건 버전과 다른 저장본입니다.")
        return cls(case, snapshot["sessionId"], copy.deepcopy(snapshot["state"]))

    # ---------- 공개 상태 ----------

    @property
    def location_id(self) -> str:
        return self._state["locationId"]

    @property
    def game_minute(self) -> int:
        return self._state["gameMinute"]

    @property
    def state_version(self) -> int:
        return self._state["stateVersion"]

    def resident_placements(self) -> dict[str, dict[str, str]]:
        placements = {}
        for npc in self.case.residents:
            placement = placement_at(npc, self.game_minute)
            placements[npc.id] = {
                "locationId": placement.location_id,
                "activity": placement.activity,
            }
        return placements

    def evidence_views(self) -> list[dict[str, str]]:
        """조사관이 확보한 증거의 계약 EvidenceView. 획득 경로(acquired)는 넣지 않는다."""
        return [
            {key: item[key] for key in ("id", "title", "source", "eventTime", "detail")}
            for item in self._state["evidence"].values()
        ]

    def _visible_objects(self, place: Mapping[str, Any]) -> list[Mapping[str, Any]]:
        """확보한 증거로 열린 조사 대상만 돌려준다. 잠긴 대상은 존재 여부도 드러내지 않는다."""
        acquired = self._state["evidence"]

        def has_all(ids: Any) -> bool:
            return all(item in acquired for item in ids)

        return [
            obj
            for obj in place["objects"]
            if has_all(obj.get("requires", ()))
            and (not obj.get("requiresAny") or any(has_all(group) for group in obj["requiresAny"]))
        ]

    def public_state(self) -> dict[str, Any]:
        """계약 PublicSession. 사건 원본의 비공개 필드는 넣지 않는다."""
        placements = self.resident_placements()
        inspected = set(self._state["inspected"])
        places = []
        for place in self.case.places:
            item = {
                key: place[key]
                for key in ("id", "name", "short", "art", "summary", "activity", "x", "y")
            }
            for key in ("residentX", "residentY"):
                if key in place:
                    item[key] = place[key]
            item["residents"] = [
                npc_id
                for npc_id, placement in placements.items()
                if placement["locationId"] == place["id"]
            ]
            item["objects"] = (
                [
                    {
                        "id": obj["id"],
                        "label": obj["label"],
                        "x": obj["x"],
                        "y": obj["y"],
                        "inspected": obj["id"] in inspected,
                    }
                    for obj in self._visible_objects(place)
                ]
                if place["id"] == self.location_id
                else []
            )
            places.append(item)
        residents = [
            {
                "id": npc.id,
                "locationId": placements[npc.id]["locationId"],
                "name": npc.name,
                "occupation": npc.occupation,
                "activity": placements[npc.id]["activity"],
                "attitude": npc.attitude,
                "portrait": npc.portrait,
                "opening": npc.opening,
            }
            for npc in self.case.residents
        ]
        return copy.deepcopy(
            {
                "sessionId": self.session_id,
                "caseId": self.case.case_id,
                "caseTitle": self.case.title,
                "caseVersion": self.case.case_version,
                "stateVersion": self.state_version,
                "locationId": self.location_id,
                "gameMinute": self.game_minute,
                "places": places,
                "residents": residents,
                "evidence": list(self._state["evidence"].values()),
                "interviews": self._state["interviews"],
                "events": self._state["events"],
            }
        )

    # ---------- 행동 처리 ----------

    def act(self, request: Any, responder: Responder | None = None) -> dict[str, Any]:
        """계약 ActionRequest를 검증해 한 번만 반영하고 ActionResult를 돌려준다."""
        if not isinstance(request, dict) or not set(request) <= {
            "sessionId",
            "requestId",
            "action",
            "expectedStateVersion",
        }:
            return _rejected("INVALID_REQUEST")
        if request.get("sessionId") != self.session_id:
            return _rejected("SESSION_MISMATCH")
        request_id = request.get("requestId")
        action = normalize_action(request.get("action"))
        # 계약은 정수 또는 생략만 허용한다. 명시적인 null은 생략과 구분해 거절한다.
        expected = request.get("expectedStateVersion")
        expected_ok = "expectedStateVersion" not in request or (
            isinstance(expected, int) and not isinstance(expected, bool) and expected >= 0
        )
        if not is_id(request_id) or action is None or not expected_ok:
            return _rejected("INVALID_REQUEST")

        key = json.dumps([action, expected], ensure_ascii=False, sort_keys=True)
        prior = self._state["receipts"].get(request_id)
        if prior is not None:
            if prior["key"] != key:
                return {"requestId": request_id, **_rejected("REQUEST_CONFLICT")}
            return {**copy.deepcopy(prior["result"]), "replayed": True}
        if expected is not None and expected != self.state_version:
            return {"requestId": request_id, **_rejected("STALE_STATE")}

        result = {"requestId": request_id, **self._apply(action, request_id, responder)}
        if result["status"] != "failed":
            self._state["receipts"][request_id] = {"key": key, "result": copy.deepcopy(result)}
        return result

    def _apply(
        self, action: dict[str, str], request_id: str, responder: Responder | None
    ) -> dict[str, Any]:
        kind = action["type"]
        if kind == "travel":
            return self._travel(action["locationId"], request_id)
        if kind == "inspect":
            return self._inspect(action["objectId"], request_id)
        return self._interview(action, request_id, responder)

    def _travel(self, location_id: str, request_id: str) -> dict[str, Any]:
        destination = self.case.place(location_id)
        if destination is None:
            return _rejected("UNAVAILABLE")
        if location_id == self.location_id:
            return {"status": "accepted", "message": "이미 이 장소에 있습니다."}
        self._state["locationId"] = location_id
        self._advance("travel")
        event = self._log("travel", location_id, f"{destination['name']}에 도착했다.", request_id)
        return {"status": "accepted", "eventId": event["eventId"], "message": event["text"]}

    def _inspect(self, object_id: str, request_id: str) -> dict[str, Any]:
        place = self.case.place(self.location_id)
        target = next((obj for obj in self._visible_objects(place) if obj["id"] == object_id), None)
        if target is None:
            return _rejected("UNAVAILABLE")
        evidence_id = target.get("evidenceId")
        result = {"status": "accepted", "title": target["label"], "message": target["detail"]}
        if evidence_id is not None:
            result["evidenceId"] = evidence_id
        if object_id in self._state["inspected"]:
            return result
        self._state["inspected"].append(object_id)
        self._advance("inspect")
        text = f"{target['label']} 확인"
        # 다른 경로로 이미 확보한 증거는 다시 등록하지 않고 최초 획득 출처를 보존한다.
        new_evidence = evidence_id is not None and evidence_id not in self._state["evidence"]
        if new_evidence:
            text += f" · {self.case.evidence[evidence_id]['title']} 확보"
        event = self._log("inspect", object_id, text, request_id)
        if new_evidence:
            self._acquire(evidence_id, event, target["method"])
        return {**result, "eventId": event["eventId"]}

    def _interview(
        self, action: dict[str, str], request_id: str, responder: Responder | None
    ) -> dict[str, Any]:
        npc = self.case.resident(action["npcId"])
        if npc is None or placement_at(npc, self.game_minute).location_id != self.location_id:
            return _rejected("NOT_HERE")
        evidence = self._state["evidence"]
        if action["type"] == "present_evidence" and action["evidenceId"] not in evidence:
            return _rejected("EVIDENCE_NOT_ACQUIRED")
        if action["type"] == "end_interview":
            self._advance("end_interview")
            event = self._log("end_interview", npc.id, f"{npc.name} 면담 종료", request_id)
            return {"status": "accepted", "eventId": event["eventId"], "message": event["text"]}

        presented = evidence.get(action.get("evidenceId"))
        context = {
            "caseId": self.case.case_id,
            "caseVersion": self.case.case_version,
            "sessionId": self.session_id,
            "stateVersion": self.state_version,
            "requestId": request_id,
            "locationId": self.location_id,
            "npcId": npc.id,
            "gameMinute": self.game_minute,
            "action": dict(action),
            "previousTurns": copy.deepcopy(self._state["interviews"].get(npc.id, [])),
            "presentedEvidence": (
                {key: presented[key] for key in ("id", "title", "source", "eventTime", "detail")}
                if presented
                else None
            ),
        }
        statement = None
        if responder is not None:
            try:
                statement = responder(context)
            except Exception:  # noqa: BLE001 - 응답기 장애는 상태를 바꾸지 않는 실패로 처리
                statement = None
        if not isinstance(statement, str) or not statement.strip():
            return {"status": "failed", "error": error("RESPONSE_UNAVAILABLE")}
        statement = statement.strip()[:2000]

        self._advance("interview")
        label = " · 증거 제시" if action["type"] == "present_evidence" else " · 면담 기록"
        event = self._log("statement", npc.id, npc.name + label, request_id)
        self._state["interviews"].setdefault(npc.id, []).append(
            {
                "eventId": event["eventId"],
                "sourceId": npc.id,
                "gameMinute": self.game_minute,
                "kind": "testimony",
                "intent": action["type"],
                "question": action.get("text"),
                "presentedEvidenceId": action.get("evidenceId"),
                "text": statement,
            }
        )
        return {"status": "accepted", "eventId": event["eventId"], "message": statement}

    # ---------- 내부 기록 ----------

    def _advance(self, cost_key: str) -> None:
        self._state["gameMinute"] += self.case.time_costs[cost_key]

    def _log(self, kind: str, source_id: str, text: str, request_id: str | None) -> dict[str, Any]:
        events = self._state["events"]
        event = {
            "eventId": f"ev-{len(events) + 1}",
            "requestId": request_id,
            "type": kind,
            "locationId": self.location_id,
            "gameMinute": self.game_minute,
            "sourceId": source_id,
            "text": text,
        }
        events.append(event)
        self._state["stateVersion"] += 1
        return event

    def _acquire(self, evidence_id: str, event: Mapping[str, Any], method: str) -> None:
        if evidence_id in self._state["evidence"]:
            return
        view = self.case.evidence[evidence_id]
        self._state["evidence"][evidence_id] = {
            "id": evidence_id,
            "title": view["title"],
            "kind": view["kind"],
            "source": view["source"],
            "eventTime": view["eventTime"],
            "detail": view["detail"],
            "acquired": {
                "eventId": event["eventId"],
                "sourceId": event["sourceId"],
                "locationId": event["locationId"],
                "gameMinute": event["gameMinute"],
                "method": method,
            },
        }
