# 게임 서버 세부 규격 제안 (B 초안)

B(윤청우)가 TodoList 1-20(공동 검토)을 위해 작성한 제안이다. [서버·계약 차이 정리](server-contract-gaps.md)의 1·2절 항목 중 게임 서버가 원본을 갖는 부분의 세부 규격을 적었다. 2026-12-03 기준 **제안 단계**이며 A(김민경)의 검토와 공동 결정 전이다. 결정되면 [공통 계약 README](../npc/README.md)·스키마·서버·예시를 함께 고친다.

A가 먼저 제안하는 편이 맞는 항목은 7절에 보류로 모았다.

## 한눈에 보기

| 번호 | 주제              | 제안 요지                                                                                                      | 서버 변경 |
| ---- | ----------------- | -------------------------------------------------------------------------------------------------------------- | --------- |
| 1    | 오류 코드         | 판정 순서를 고정하고 `NOT_HERE`(위치)·`UNAVAILABLE`(비공개·잠금)·`INVALID_REQUEST`(공개 목록에 없는 ID)를 구분 | 있음      |
| 2    | 중복 요청 판별    | 키 `(sessionId, actorId, requestId)`, 비교값에 `operation`(HTTP 행동·MCP 도구 이름) 포함                       | 있음      |
| 3    | 재시도            | 결과별 재시도 표, `STALE_STATE`는 같은 ID 재시도 허용, 실패 결과에 `application`, 응답기는 잠금 밖 호출        | 있음      |
| 4    | 서버 이벤트·커서  | `GameEvent`에 `sequence`·원인·UTC 시각·공개 범위, 공개 요약 분리, `afterSequence` 커서 조회                    | 있음      |
| 5    | 게임 스냅샷 버전  | `actorId`·`sequence` 추가에 맞춰 게임 스냅샷 v2, v1 저장본 변환 규칙. NPC와 함께 저장·복원하는 방식은 보류     | 있음      |
| 6    | 버전 필드         | 세션 상태와 MCP 결과에 `contractVersion` 포함                                                                  | 있음      |
| 7    | 보류(A 제안 대기) | 면담 구조화 응답, NPC 내부 이벤트, 게임·NPC 상태 함께 저장·복원, 자료 전달 권한, NPC 관찰 범위                 | —         |

## 1. 오류 코드

### 판정 순서

앞 단계에서 걸리면 그 코드 하나만 돌려준다.

1. 형식 → `INVALID_REQUEST`
2. 세션 → `SESSION_MISMATCH`
3. 주체 권한 → `FORBIDDEN`
4. 요청 기록 확인 → 같은 입력이면 기존 결과(`replayed: true`), 다른 입력이면 `REQUEST_CONFLICT`
5. 상태 전제 → `STALE_STATE`
6. 공개 여부·존재 → `UNAVAILABLE`·`EVIDENCE_NOT_ACQUIRED`
7. 위치 → `NOT_HERE`
8. 적용

### 코드별 사용

| 코드                    | 쓰는 경우                                                                                                                                | 현재 서버와의 차이                                                                |
| ----------------------- | ---------------------------------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------- |
| `INVALID_REQUEST`       | 필드 누락·타입 오류, ID 형식 오류, 알 수 없는 행동 `type`, 잘못된 `expectedStateVersion`. 처음부터 공개된 장소·NPC 목록에 없는 ID도 포함 | 미등록 장소(현재 `UNAVAILABLE`)와 없는 NPC(현재 `NOT_HERE`)를 `INVALID_REQUEST`로 |
| `SESSION_MISMATCH`      | 요청의 `sessionId`가 인증된 세션(쿠키·MCP 주체)과 다름                                                                                   | 동일                                                                              |
| `FORBIDDEN`             | 주체가 쓸 수 없는 행동·도구. NPC가 조사관 전용 도구를, 조사관이 NPC 전용 도구를 호출                                                     | 동일(Mock 기준)                                                                   |
| `UNAVAILABLE`           | 공개되지 않은 조사 대상(선행 증거 미충족)과 사건에 없는 조사 대상. 존재를 드러내지 않도록 같은 코드                                      | 동일                                                                              |
| `NOT_HERE`              | 공개된 조사 대상·존재하는 NPC지만 현재 같은 장소에 없음                                                                                  | 다른 장소의 공개 대상(현재 `UNAVAILABLE`)을 `NOT_HERE`로                          |
| `EVIDENCE_NOT_ACQUIRED` | 미획득 증거와 존재하지 않는 증거(계약대로 같은 코드)                                                                                     | 동일                                                                              |
| `REQUEST_CONFLICT`      | 같은 키에 다른 입력(2절)                                                                                                                 | 동일                                                                              |
| `STALE_STATE`           | `expectedStateVersion` 불일치, 응답기 호출 뒤 재검증 실패(3-4)                                                                           | 재검증 사례 추가                                                                  |
| `RESPONSE_UNAVAILABLE`  | 서버 안의 응답기(LLM) 실패. 상태 변경 없음                                                                                               | `application: "not_sent"` 추가(3-5)                                               |
| `MCP_UNAVAILABLE`       | A의 MCP 클라이언트가 서버에 연결하지 못할 때 클라이언트가 만드는 코드. 게임 서버는 보내지 않음                                           | 규격으로 명시                                                                     |

### HTTP 상태

현행을 유지한다. 승인 200, `INVALID_REQUEST` 400, JSON이 아닌 본문 415, `SESSION_MISMATCH`·`REQUEST_CONFLICT`·`STALE_STATE` 409, `FORBIDDEN`·`UNAVAILABLE`·`NOT_HERE`·`EVIDENCE_NOT_ACQUIRED` 403, `RESPONSE_UNAVAILABLE` 503. 본문 상한 8 KiB. MCP는 업무 거절을 `isError: true`와 같은 결과 본문으로 보내고, 전송 장애만 프로토콜 오류로 처리한다.

## 2. 중복 요청 판별

- **키**: `(sessionId, actorId, requestId)`. `actorId`는 요청 본문이 아니라 서버가 인증 정보로 정한다. 브라우저·조사관 MCP 주체는 `"investigator"`, NPC 주체는 해당 NPC ID다.
- **비교값(지문)**: `operation`, 정규화한 입력(문자열 앞뒤 공백 제거, 허용 필드만), `expectedStateVersion`을 키 정렬 JSON으로 만든다. `operation`은 HTTP가 `action:<type>`, MCP가 `tool:<이름>`이다. 그래서 같은 ID를 HTTP와 MCP에 섞어 쓰면 `REQUEST_CONFLICT`가 된다. "처음 요청한 방식으로 재시도"를 규칙으로 강제한다.

| 결과                                                                      | 요청 기록 | 같은 키·같은 지문 재전송              |
| ------------------------------------------------------------------------- | --------- | ------------------------------------- |
| 승인                                                                      | 저장      | 원래 결과·`eventId`, `replayed: true` |
| 규칙상 거절(`FORBIDDEN`·`UNAVAILABLE`·`NOT_HERE`·`EVIDENCE_NOT_ACQUIRED`) | 저장      | 같은 거절, `replayed: true`           |
| `INVALID_REQUEST`·`SESSION_MISMATCH`                                      | 안 함     | 다시 검사                             |
| `REQUEST_CONFLICT`                                                        | 안 함     | 기존 기록 기준 다시 충돌              |
| `STALE_STATE`                                                             | 안 함     | 새로 처리(3-2)                        |
| 실패(`RESPONSE_UNAVAILABLE`)                                              | 안 함     | 새로 처리                             |

- 요청 기록은 세션 스냅샷에 있어 세션이 살아 있는 동안 유지되고, 새 조사(새 `sessionId`)에서 비운다.
- 키에 `actorId`가 들어가므로 게임 스냅샷을 v2로 올린다(5절). v1 저장본은 기존 기록의 주체를 모두 `"investigator"`로 읽는다.

## 3. 재시도

### 3-1. 결과별 동작(HTTP·MCP 공통)

| 받은 결과                                                     | 동작                                                                                        | 요청 ID                                   |
| ------------------------------------------------------------- | ------------------------------------------------------------------------------------------- | ----------------------------------------- |
| 승인·규칙상 거절                                              | 끝. 다시 보내도 `replayed`                                                                  | —                                         |
| `INVALID_REQUEST`                                             | 입력을 고쳐 다시 요청                                                                       | 새 ID                                     |
| `SESSION_MISMATCH`                                            | 세션을 다시 불러오고(`GET /api/session`) 보류 중 요청은 버림                                | 새 ID                                     |
| `REQUEST_CONFLICT`                                            | 클라이언트 버그로 기록                                                                      | 새 ID                                     |
| `STALE_STATE`                                                 | 최신 상태를 받아 다시 판단. 같은 행동이면 새 `expectedStateVersion`으로                     | 같은 ID 허용                              |
| 실패 + `application: "not_sent"`                              | 같은 요청 재전송. 브라우저는 "다시 시도" 버튼, 에이전트는 최대 2회(1초·3초 간격)            | 같은 ID                                   |
| 전송 장애(시간 초과, 연결 끊김, 본문 없는 5xx, MCP 전송 오류) | 적용 여부 불명(`unknown`). 같은 방식으로 재전송. MCP는 `get_action_result`로 먼저 조회 가능 | 같은 ID. `not_applied` 확인 전 새 ID 금지 |

### 3-2. `STALE_STATE` 예외

현행처럼 저장하지 않고, 최신 상태를 받은 뒤 같은 ID로 다시 보낼 수 있게 한다. 아무것도 적용되지 않았으므로 클라이언트가 ID를 새로 만들 필요가 없다. 계약 README의 "같은 키의 다른 입력은 충돌"에 예외로 적는다.

- 반대안: `STALE_STATE`도 기록하고 반드시 새 ID를 쓴다. 규칙은 일관되지만 클라이언트 처리가 하나 늘어난다.

### 3-3. `get_action_result(requestId)`

| 응답          | 조건                                                                                    |
| ------------- | --------------------------------------------------------------------------------------- |
| `found`       | 요청 기록이 있음. 기존 결과 반환                                                        |
| `pending`     | 같은 키 요청을 처리 중(응답기 호출 중)                                                  |
| `not_applied` | 기록도 없고 처리 중도 아님. 적용과 기록을 한 트랜잭션으로 쓰므로 적용되지 않았음이 확정 |
| `unconfirmed` | 단일 서버에서는 쓰지 않음. 계약 호환을 위해 유지                                        |

### 3-4. 응답기 호출 위치

실제 응답기(#10) 연결 때 다음 순서로 바꾼다.

1. 잠금 안에서 검증하고 요청을 처리 중으로 표시한 뒤 잠금을 푼다.
2. 잠금 밖에서 응답기를 호출한다.
3. 다시 잠금을 잡고 `sessionId`·`stateVersion`·조사관 위치·NPC 위치·면담 진행 여부를 재검증한다.
4. 통과하면 적용·이벤트·요청 기록을 한 트랜잭션으로 쓴다. 실패하면 `STALE_STATE`를 돌려주고 저장하지 않는다.

처리 중에 같은 키 요청이 오면 503 실패와 `application: "unknown"`을 돌려준다. 잠시 뒤 재시도하면 `replayed` 결과를 받는다.

### 3-5. 실패 결과 형식

```json
{
  "status": "failed",
  "error": { "code": "RESPONSE_UNAVAILABLE", "message": "..." },
  "application": "not_sent"
}
```

## 4. 서버 이벤트와 이벤트 커서

### 4-1. `GameEvent` 공통 필드

| 필드               | 규격                                                                              |
| ------------------ | --------------------------------------------------------------------------------- |
| `eventId`          | `ev-` + 소문자 16진수 12자리 무작위 값. 순번과 분리                               |
| `sequence`         | 세션마다 1부터 증가하는 정수. 건너뛰거나 다시 쓰지 않음                           |
| `sessionId`        | 세션 ID                                                                           |
| `type`             | `travelled`·`inspected`·`evidence_acquired`·`interview_turn`·`interview_ended` 등 |
| `actorId`          | 행동 주체                                                                         |
| `requestId`        | 원인 요청. 서버가 스스로 만든 이벤트는 `null`                                     |
| `causationEventId` | 원인 이벤트. 없으면 `null`                                                        |
| `locationId`       | 장소                                                                              |
| `gameMinute`       | 게임 시각                                                                         |
| `recordedAt`       | UTC ISO 8601, 밀리초, `Z` 표기                                                    |
| `visibility`       | `core.schema`의 `Visibility`                                                      |
| `payload`          | 타입별 데이터                                                                     |
| `summary`          | 공개용 문장                                                                       |

- 승인 하나에서 이벤트가 여러 개 나오면(예: 조사 → 증거 획득) 같은 `requestId`를 쓰고 뒤 이벤트의 `causationEventId`가 앞 이벤트를 가리킨다.
- 재전송(`replayed`)은 새 이벤트를 만들지 않고 원래 `eventId`를 돌려준다.

### 4-2. 브라우저 공개 요약

`state.events`에는 `visibility`에 조사관이 포함된 이벤트만 넣고 `eventId`·`type`·`gameMinute`·`locationId`·`sourceId`·`text`(= `summary`)만 내보낸다. `sequence`·`actorId`·`causationEventId`·`recordedAt`·`payload`는 내보내지 않는다. `eventId`가 순번과 분리돼 있어 공개 목록의 번호 빈칸으로 비공개 이벤트가 드러나지 않는다.

- 현재 `ev-N` 형식이 바뀌므로 `session-new.json`·`http-actions.json` 예시를 다시 생성한다.

### 4-3. 커서 조회(NPC 모듈용)

- 요청: `afterSequence`(이 값 초과부터, 처음엔 0), `limit`(기본 50, 최대 200)
- 응답: `{ "events": [...], "lastSequence": n | null, "nextAfterSequence": k, "hasMore": bool, "latestSequence": m }`
  - `lastSequence`: 이번에 **돌려준** 마지막 이벤트의 순번. 돌려준 이벤트가 없으면 `null`
  - `nextAfterSequence`: 서버가 **검사를 마친** 마지막 순번. 돌려준 이벤트와 조회 주체가 볼 수 없어 걸러진 이벤트를 모두 포함한다. 검사한 이벤트가 없으면 `afterSequence`
  - `hasMore`: `nextAfterSequence < latestSequence`
  - `latestSequence`: 세션 전체의 현재 마지막 순번
- 조회 주체가 볼 수 있는 이벤트만 돌려준다. 걸러진 이벤트도 검사한 것으로 보아 `nextAfterSequence`는 그 순번까지 전진한다. NPC가 어떤 이벤트를 관찰하는지는 7절에서 A와 정한다.
- 소비자는 `lastSequence`가 아니라 `nextAfterSequence`를 저장하고 다음 요청의 `afterSequence`로 보낸다. 빈 페이지(`events`가 빈 배열)에서도 같다. `lastSequence`는 처리 확인·기록용이며 커서로 쓰지 않는다.
- 예: 커서 10 뒤의 11~12가 모두 볼 수 없는 이벤트이고 최신 순번이 12면 `{ "events": [], "lastSequence": null, "nextAfterSequence": 12, "hasMore": false, "latestSequence": 12 }`를 돌려주고, 소비자는 12를 저장한다.
- `afterSequence`가 `latestSequence`보다 크면 `STALE_STATE`다. 소비자가 저장한 순번이 게임 상태보다 앞선 경우로, 처리 방법은 7절의 저장·복원 제안에서 정한다.

### 4-4. 전달 보장

- 최소 1회 전달이다. 소비자는 `eventId`로 중복을 거르고, 받은 이벤트를 처리한 뒤 응답의 `nextAfterSequence`를 자기 상태에 저장한다.
- 서버는 같은 이벤트를 두 번 만들지 않는다. A의 NPC 로직은 게임 이벤트를 새로 만들지 않고 서버 이벤트를 근거로 기억을 반영한다(AGENTS.md 구현 경계).

## 5. 게임 스냅샷 버전

- 2절의 `actorId`와 4절의 `sequence`·`eventId`가 저장본에 들어가므로 게임 스냅샷을 v1에서 v2로 올린다.
- v1 저장본을 불러오면 요청 기록의 주체를 모두 `"investigator"`로, 이벤트 순번을 기록 순서대로 1부터 매기고 `eventId`는 기존 값을 유지한다.
- NPC 스냅샷 v2와 게임 상태를 **어떻게 함께 저장·복원할지는 7절에서 A의 제안을 기다린다.** 게임 서버는 그때 `latestSequence`(4-3)를 일관성 확인 값으로 제공한다.

## 6. 버전 필드

- 세션 상태(`GET/POST /api/session`, `/api/actions`의 `state`)와 MCP 도구 결과에 `contractVersion`을 넣는다. 형식은 `0.1.0`처럼 `주.부.수` 문자열을 제안한다.
- 주 버전이 다르면 클라이언트·에이전트가 연결을 중단하고 경고한다. 부 버전 차이는 허용한다.

## 7. 보류 — A(김민경)의 제안을 기다리는 항목

| 항목                                  | 이유                                                                                             | 게임 서버가 맞출 부분                              |
| ------------------------------------- | ------------------------------------------------------------------------------------------------ | -------------------------------------------------- |
| 면담 구조화 응답(`InterviewResponse`) | 대사·판단 결과·근거를 반환하는 에이전트 형식은 A가 구현함. 대체 안내와 실제 증언의 구분 포함     | 응답기 형식 변경, 화면 표시 필드, 진술 기록 저장   |
| NPC 내부 이벤트(기억·관계 변화)       | 이벤트 종류와 `payload`는 NPC 로직의 원본 데이터                                                 | 4-1 봉투와 `visibility`로 담는 방식만 제공         |
| 게임·NPC 상태 함께 저장·복원          | A가 제기했고 NPC 스냅샷 v2·반영 시점의 원본은 A. 저장 위치·트랜잭션 범위·불일치 처리도 함께 정함 | 게임 스냅샷 v2(5절)와 `latestSequence`(4-3) 제공   |
| 자료 열람·전달 권한 분리(E09 등)      | A가 제기했고 사건 설정과 NPC 정보 공유 규칙에 걸림                                               | 전달 가능 범위가 정해지면 `send_message` 검증 추가 |
| NPC의 관찰 범위                       | 같은 장소 다른 NPC·이벤트를 NPC가 보는지(차이 정리 3절)                                          | `get_world_state`와 4-3 커서의 필터                |

## 결정이 필요한 질문

1. 1절: 공개 목록에 없는 장소·NPC ID를 `INVALID_REQUEST`로 바꾸는 데 동의하는가?
2. 2절: HTTP와 MCP의 같은 ID 혼용을 `REQUEST_CONFLICT`로 막는 데 동의하는가?
3. 3-2: `STALE_STATE` 같은 ID 재시도(권장)와 새 ID 강제 중 어느 쪽인가?
4. 4-2: `eventId`를 무작위 값으로 바꾸고 예시를 다시 생성하는 데 동의하는가?
5. 5절: 게임 스냅샷을 v2로 올리고 v1 저장본을 변환해 읽는 데 동의하는가?
6. 6절: `contractVersion`의 시작 값과 위치.
7. 4-3: 커서 조회에서 반환한 마지막 순번(`lastSequence`)과 검사 완료 지점(`nextAfterSequence`)을 나누고, 소비자가 빈 페이지에서도 `nextAfterSequence`를 저장하는 방식에 동의하는가?
