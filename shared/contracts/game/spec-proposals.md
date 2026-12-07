# 게임 서버 세부 규격 제안 (B 초안)

B(윤청우)가 TodoList 1-20(공동 검토)을 위해 작성한 제안이다. [서버·계약 차이 정리](server-contract-gaps.md)의 1·2절 항목 중 게임 서버가 원본을 갖는 부분의 세부 규격을 적었다. 결정되면 [공통 계약 README](../npc/README.md)·스키마·서버·예시를 함께 고친다.

**2026-12-05 개정.** #5의 [A 측 검토](https://github.com/Agent-Project-2/agent-proj/issues/5#issuecomment-7375427079), [B 측 답변](https://github.com/Agent-Project-2/agent-proj/issues/5#issuecomment-7427641079), A의 후속 의견([1](https://github.com/Agent-Project-2/agent-proj/issues/5#issuecomment-7428342223)·[2](https://github.com/Agent-Project-2/agent-proj/issues/5#issuecomment-7428378345))을 반영했다. 양쪽이 의견을 모은 항목은 A 안을 기준으로 고쳤고, 각 절에 근거를 적었다. 이 문서는 여전히 **B 제안서**이며 공동 확정은 #76에 따로 기록한다. A 측 문서·스키마는 #78, B 측 서버·예시는 #79에서 반영하고 #80에서 같은 예시로 Mock 호환을 검증한다. 이 개정은 구현이나 검증 완료를 뜻하지 않는다.

**2026-12-06 2차 개정.** #76의 [A 의견](https://github.com/Agent-Project-2/agent-proj/issues/76#issuecomment-7435526226)과 [B 답변](https://github.com/Agent-Project-2/agent-proj/issues/76#issuecomment-7435621259), [분담·일정 합의](https://github.com/Agent-Project-2/agent-proj/issues/76#issuecomment-7441261091)를 반영했다. `STALE_STATE`는 공개 상태 전제 불일치에만 쓰고, 적용 직전 내부 재검증 실패는 규칙상 거절 코드로 처리한다. 응답기 제한 시간 5초·미적용 종결 30초(환경변수), 개발용 명령으로만 종결, 새 세션 활성화 확인 조건, v1 저장본 거부를 확정 내용으로 적었다. 1절 판정 순서와 3-2 `STALE_STATE` 기록은 #79에서 서버·예시에 반영했다. 나머지 서버 반영은 #79·#10·#16에서 이어 간다.

## 한눈에 보기

| 번호 | 주제             | 제안 요지                                                                                                                  | 서버 변경 |
| ---- | ---------------- | -------------------------------------------------------------------------------------------------------------------------- | --------- |
| 1    | 오류 코드        | 판정 순서를 고정하고 `NOT_HERE`(위치)·`UNAVAILABLE`(비공개·잠금)·`INVALID_REQUEST`(호출 주체에게 허용된 목록 밖 ID)를 구분 | 있음      |
| 2    | 중복 요청 판별   | 키 `(sessionId, actorId, requestId)`, 비교값에 `operation`(HTTP 행동·MCP 도구 이름) 포함. `STALE_STATE`도 기록             | 있음      |
| 3    | 재시도           | 결과별 재시도 표, `STALE_STATE` 뒤에는 새 ID, 기록이 없으면 `unconfirmed`, 미적용은 명시적 종결로만 확정                   | 있음      |
| 4    | 서버 이벤트·커서 | `GameEvent`에 `sequence`·원인·UTC 시각·공개 범위, 공개 요약 분리, `lastDeliveredSequence`·`scannedThroughSequence` 커서    | 있음      |
| 5    | 저장·복원        | 게임 스냅샷 v2, 게임·NPC 저장소 분리와 커서 재생, 새 세션은 NPC 초기화 확인 뒤 활성화, v1은 거부(#76 합의)                 | 있음      |
| 6    | 버전 필드        | HTTP `PublicSession`과 MCP `Result` 봉투에 정수 `contractVersion: 1`                                                       | 있음      |
| 7    | A 제안 반영      | 면담 응답 `displayKind`, NPC 이벤트 `payload`, E09 발췌 분담, NPC 관찰 범위                                                | 있음      |

## 1. 오류 코드

### 판정 순서

앞 단계에서 걸리면 그 코드 하나만 돌려준다.

1. 형식·호출 주체에게 허용된 목록 밖 ID → `INVALID_REQUEST`
2. 세션 → `SESSION_MISMATCH`
3. 주체 권한 → `FORBIDDEN`
4. 요청 기록 확인 → 같은 입력이면 기존 결과(`replayed: true`), 다른 입력이면 `REQUEST_CONFLICT`
5. 상태 전제 → `STALE_STATE`
6. 공개 여부·존재 → `UNAVAILABLE`·`EVIDENCE_NOT_ACQUIRED`
7. 위치 → `NOT_HERE`
8. 적용

### 코드별 사용

| 코드                    | 쓰는 경우                                                                                                                                                                          | 현재 서버와의 차이                                                                |
| ----------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------- |
| `INVALID_REQUEST`       | 필드 누락·타입 오류, ID 형식 오류, 알 수 없는 행동 `type`, 잘못된 `expectedStateVersion`. 호출 주체에게 허용된 장소·NPC 목록 밖 ID도 포함(조사관과 NPC는 볼 수 있는 목록이 다르다) | 미등록 장소(현재 `UNAVAILABLE`)와 없는 NPC(현재 `NOT_HERE`)를 `INVALID_REQUEST`로 |
| `SESSION_MISMATCH`      | 요청의 `sessionId`가 인증된 세션(쿠키·MCP 주체)과 다름                                                                                                                             | 동일                                                                              |
| `FORBIDDEN`             | 주체가 쓸 수 없는 행동·도구. NPC가 조사관 전용 도구를, 조사관이 NPC 전용 도구를 호출                                                                                               | 동일(Mock 기준)                                                                   |
| `UNAVAILABLE`           | 공개되지 않은 조사 대상(선행 증거 미충족)과 사건에 없는 조사 대상. 존재를 드러내지 않도록 같은 코드                                                                                | 동일                                                                              |
| `NOT_HERE`              | 공개된 조사 대상·존재하는 NPC지만 현재 같은 장소에 없음                                                                                                                            | 다른 장소의 공개 대상(현재 `UNAVAILABLE`)을 `NOT_HERE`로                          |
| `EVIDENCE_NOT_ACQUIRED` | 미획득 증거와 존재하지 않는 증거(계약대로 같은 코드)                                                                                                                               | 동일                                                                              |
| `REQUEST_CONFLICT`      | 같은 키에 다른 입력(2절)                                                                                                                                                           | 동일                                                                              |
| `STALE_STATE`           | 공개 `expectedStateVersion` 불일치만. 요청 기록에 저장(3-2). 응답기 호출 뒤 내부 재검증 실패는 이 코드가 아니라 규칙상 거절(3-4)                                                   | 기록 추가(#79 반영)                                                               |
| `RESPONSE_UNAVAILABLE`  | 서버 안의 응답기(LLM) 실패. 상태 변경 없음                                                                                                                                         | `application: "not_sent"` 추가(3-6)                                               |
| `MCP_UNAVAILABLE`       | A의 MCP 클라이언트가 서버에 연결하지 못할 때 클라이언트가 만드는 코드. 게임 서버는 보내지 않음                                                                                     | 규격으로 명시                                                                     |

### HTTP 상태

결과 조회(3-3)도 호출 주체의 현재 권한 안에서만 결과를 돌려준다(#5 A 의견 1, 수락).

현행을 유지한다. 승인 200, `INVALID_REQUEST` 400, JSON이 아닌 본문 415, `SESSION_MISMATCH`·`REQUEST_CONFLICT`·`STALE_STATE` 409, `FORBIDDEN`·`UNAVAILABLE`·`NOT_HERE`·`EVIDENCE_NOT_ACQUIRED` 403, `RESPONSE_UNAVAILABLE` 503. 본문 상한 8 KiB. MCP는 업무 거절을 `isError: true`와 같은 결과 본문으로 보내고, 전송 장애만 프로토콜 오류로 처리한다.

## 2. 중복 요청 판별

- **키**: `(sessionId, actorId, requestId)`. `actorId`는 요청 본문이 아니라 서버가 인증 정보로 정한다. 브라우저·조사관 MCP 주체는 `"investigator"`, NPC 주체는 해당 NPC ID다.
- **비교값(지문)**: `operation`, 정규화한 입력(문자열 앞뒤 공백 제거, 허용 필드만), `expectedStateVersion`을 키 정렬 JSON으로 만든다. `operation`은 HTTP 행동이 `action:<type>`, HTTP 수첩 기록이 `http:notebook`, MCP가 `tool:<이름>`이다. 그래서 같은 ID를 HTTP와 MCP에 섞어 쓰면 `REQUEST_CONFLICT`가 된다. "처음 요청한 방식으로 재시도"를 규칙으로 강제한다.

| 결과                                                                      | 요청 기록 | 같은 키·같은 지문 재전송                  |
| ------------------------------------------------------------------------- | --------- | ----------------------------------------- |
| 승인                                                                      | 저장      | 원래 결과·`eventId`, `replayed: true`     |
| 규칙상 거절(`FORBIDDEN`·`UNAVAILABLE`·`NOT_HERE`·`EVIDENCE_NOT_ACQUIRED`) | 저장      | 같은 거절, `replayed: true`               |
| `INVALID_REQUEST`·`SESSION_MISMATCH`                                      | 안 함     | 다시 검사                                 |
| `REQUEST_CONFLICT`                                                        | 안 함     | 기존 기록 기준 다시 충돌                  |
| `STALE_STATE`                                                             | 저장      | 같은 `STALE_STATE`, `replayed: true`(3-2) |
| 실패(`RESPONSE_UNAVAILABLE`)                                              | 안 함     | 새로 처리                                 |

- 요청 기록은 세션 스냅샷에 있어 세션이 살아 있는 동안 유지되고, 새 조사(새 `sessionId`)에서 비운다.
- 키에 `actorId`가 들어가므로 게임 스냅샷을 v2로 올린다(5절). v1 저장본은 변환하지 않고 거부한다(5-4, #76 합의).
- 형식 2 저장본 중 `operation`이 없는 기록은 출처를 알 수 없으므로 어느 경로로 와도 재생·재실행하지 않고 `REQUEST_CONFLICT`로 거절한다(PR #69).

## 3. 재시도

### 3-1. 결과별 동작(HTTP·MCP 공통)

| 받은 결과                                                                                      | 동작                                                                                                                                   | 요청 ID                                   |
| ---------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------- |
| 승인·규칙상 거절                                                                               | 끝. 다시 보내도 `replayed`                                                                                                             | —                                         |
| `INVALID_REQUEST`                                                                              | 입력을 고쳐 다시 요청                                                                                                                  | 새 ID                                     |
| `SESSION_MISMATCH`                                                                             | 세션을 다시 불러오고(`GET /api/session`) 보류 중 요청은 버림                                                                           | 새 ID                                     |
| `REQUEST_CONFLICT`                                                                             | 클라이언트 버그로 기록                                                                                                                 | 새 ID                                     |
| `STALE_STATE`                                                                                  | 최신 상태를 받아 다시 판단. 같은 행동이면 새 `expectedStateVersion`으로                                                                | 새 ID                                     |
| 실패 + `application: "not_sent"`                                                               | 같은 요청 재전송. 브라우저는 "다시 시도" 버튼, 에이전트는 최대 2회(1초·3초 간격)                                                       | 같은 ID                                   |
| 실패 + `application: "unknown"`, 전송 장애(시간 초과, 연결 끊김, 본문 없는 5xx, MCP 전송 오류) | 적용 여부 불명. MCP는 `get_action_result`로 먼저 조회하고 `unconfirmed`면 계속 확인(자동 재전송 보류, #78). 원 요청 재확인은 최초 경로 | 같은 ID. `not_applied` 확인 전 새 ID 금지 |

### 3-2. `STALE_STATE`는 기록하고 새 ID로 다시 보낸다 (A 안 수락)

`STALE_STATE`도 요청 기록에 저장하고, 클라이언트는 최신 상태를 받은 뒤 **새 ID**로 다시 보낸다. stale 결과를 저장하지 않으면 원래 행동과 바뀐 행동을 구별할 수 없어 "같은 키에 다른 입력이면 충돌"을 예외 없이 지킬 수 없다. B가 처음 제안한 같은 ID 재시도안은 철회한다(#5 B 답변 3).

- 같은 ID·같은 입력을 다시 보내면 저장된 `STALE_STATE`를 `replayed: true`로 돌려준다.
- 비공개 이벤트만으로 공개 `stateVersion`이 바뀌지 않으므로(4-5) stale 응답으로 비공개 이벤트가 드러나지 않는다.

### 3-3. `get_action_result(requestId)` (A 안 수락)

| 응답          | 조건                                                                                                                  |
| ------------- | --------------------------------------------------------------------------------------------------------------------- |
| `found`       | 요청 기록이 있음. 기존 결과 반환                                                                                      |
| `pending`     | SQLite에 같은 키의 처리 중 기록이 있음(3-4)                                                                           |
| `not_applied` | 같은 키를 **미적용으로 종결**한 기록이 있음(3-5). 늦게 도착하는 요청과 기존 작업자의 뒤늦은 적용이 막힌 경우에만 쓴다 |
| `unconfirmed` | 기록·처리 중·종결이 모두 없음. #68부터 HTTP·MCP 서버가 같은 SQLite를 쓰는 별도 프로세스라 미적용을 확정할 수 없다     |

- #79에서 `found`·`unconfirmed`를 구현했다. 호출 주체 자신의 MCP(`tool:`) 기록만 돌려주고, HTTP로 보낸 요청이나 경로가 없는 기록은 2절 원칙에 따라 `REQUEST_CONFLICT`로 거절한다. 승인 기록은 원래 `eventId`와 `replayed: true`로 돌려준다. `unconfirmed`를 받은 호출 측은 자동 재전송이나 새 ID 제출을 보류하고 같은 ID로 결과를 계속 확인한다([#78 확정 계약](../npc/confirmed-contract.md)).
- 결과 조회는 읽기 전용이다. 조회가 요청을 종결하거나 상태를 바꾸지 않는다(#5 A 후속 의견 3).
- 호출 주체의 현재 권한 안에서만 결과를 돌려준다(1절).

### 3-4. 응답기 호출 위치

실제 응답기(#10) 연결 때 다음 순서로 바꾼다.

1. 쓰기 잠금(`BEGIN IMMEDIATE`) 안에서 검증하고, 요청 키를 SQLite에 `pending`으로 기록한다. 기록에는 작업자 토큰과 시작 시각을 둔다. 메모리가 아니라 SQLite에 두어 다른 프로세스도 처리 중임을 안다.
2. 잠금 밖에서 응답기를 호출한다.
3. 다시 쓰기 잠금을 잡고 **같은 트랜잭션에서** 그 요청이 여전히 자기 토큰의 `pending`인지 확인한다. 종결(3-5)됐거나 다른 작업자로 바뀌었으면 적용하지 않는다. 기존 작업자의 뒤늦은 적용을 막는 지점이다(#5 A 후속 의견 3).
4. 이어서 `sessionId`·공개 `stateVersion`·조사관 위치·NPC 위치·면담 진행 여부와 NPC 내부 상태·권한을 재검증한다(#5 A 후속 의견 2). 공개 버전이 같아도 내부 조건이 바뀌었을 수 있다.
5. 통과하면 적용·이벤트·요청 기록을 한 트랜잭션으로 쓰고 `pending`을 지운다. 공개 `stateVersion`이 바뀌었으면 `STALE_STATE`, 공개 버전은 같지만 내부 상태·위치·권한 재검증에 실패하면 1절 판정 순서에 따른 규칙상 거절(`FORBIDDEN`·`UNAVAILABLE`·`NOT_HERE`)을 비공개 사유가 드러나지 않는 문구로 요청 기록에 저장하고 `pending`을 지운다(#76 합의).

처리 중에 같은 키 요청이 오면 503 실패와 `application: "unknown"`을 돌려준다. 잠시 뒤 재시도하면 `replayed` 결과를 받는다.

응답기 전체 제한 시간은 5초다. 넘으면 작업자가 `pending`을 지우고 `failed`·`application: "not_sent"`로 답한다. 값은 환경변수로 두고 #10 측정 뒤 조정한다(#76 합의).

### 3-5. 남은 `pending`과 미적용 종결

- 프로세스 종료·장애로 `pending`이 남으면 같은 키 요청과 결과 조회는 `pending`·`unknown`을 계속 돌려준다. 자동으로 `not_applied`가 되지 않는다.
- 미적용 종결은 **개발용 명령**으로만 한다(#76 합의). 자동 종결은 하지 않는다. 기준은 최초 `pending` 기록 후 30초이며 환경변수로 둔다. 프로세스 비정상 종료로 남은 `pending`을 정리하는 용도다. 쓰기 잠금 안에서 기준보다 오래된 `pending`만 "미적용 종결"로 바꾸고 결과를 요청 기록에 남긴다. 이후 같은 키 요청은 종결 결과를 그대로 받고, 기존 작업자는 3-4의 3단계에서 막힌다.
- 종결된 요청은 이후 응답기 결과가 도착해도 적용하지 않고, `get_action_result`는 `not_applied`로 답한다. 명령과 차단 동작은 #10 응답기 연결 때 구현하며, 그 전에는 `not_applied`를 돌려주지 않고 `unconfirmed`로 둔다(#5 A 후속 의견 3).

### 3-6. 실패 결과 형식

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

- `session-new.json`·`http-actions.json` 예시의 이벤트 ID를 새 형식으로 다시 생성했다(#79). 회귀 비교를 위해 테스트는 ID와 기록 시각을 고정한다.
- #99 병합으로 확정된 `PublicEventSummary`에 맞춰 공개 세션에 `contractVersion: 1`을 넣고, 공개 요약에서 `requestId`를 뺐다. 종류는 `arrival`·`travelled`·`inspected`·`interview_turn`·`interview_ended`다. 조사관 화면의 `text`는 증거 확보처럼 조사관만 아는 내용을 담을 수 있어 NPC가 보는 서버 이벤트 `summary`와 다를 수 있다.

### 4-3. 커서 조회(서버와 NPC 상태 호스트 사이)

**#79 반영 상태.** `GameSession.event_page(viewer, afterSequence, limit)`와 [예시](examples/event-cursor.json)로 구현했다. viewer는 조사관 또는 NPC ID다. 서버 이벤트는 #78 확정 `GameEvent`(4-1의 모든 필드)와 종류(`player_action_applied`·`evidence_acquired`·`deduction_decided`)를 따른다. 공개 범위는 계약 `visibility`로 표현하고 열람 권한에 따라 정한다(A 리뷰 반영). 이동·조사는 그 장소에 있는 NPC(`kind: npc`, 없으면 `kind: investigator`), 면담 발화·증거 제시·면담 종료는 면담 상대 NPC만, 증거 획득·판정은 조사관만 본다. 그래서 같은 장소의 다른 NPC에게 질문 내용이나 제시한 증거 ID가 전달되지 않고, NPC가 보는 `summary`에도 질문 본문·증거 ID·확보 사실을 넣지 않는다. 조사관은 자신이 행동 주체인 이벤트를 항상 본다. 도착 때 인계받은 초기 증거는 서버가 만든 이벤트라 `actorId`가 `server`다. 조사로 증거를 얻으면 행동 이벤트 뒤에 같은 `requestId`의 `evidence_acquired`가 행동 이벤트를 원인으로 이어진다. 면담 진술 본문(`statement_published`)은 2-6 확정 뒤 넣고, 전송 경로는 #16에서 정한다.

필드 이름은 A 제안에 맞춰 `lastDeliveredSequence`·`scannedThroughSequence`로 통일한다(#5 B 답변 ①, A 동의).

- 요청: `afterSequence`(이 값 초과부터, 처음엔 0), `limit`(기본 50, 최대 200)
- 응답: `{ "events": [...], "lastDeliveredSequence": n | null, "scannedThroughSequence": k, "hasMore": bool, "latestSequence": m }`
  - `lastDeliveredSequence`: 이번에 **돌려준** 마지막 이벤트의 순번. 돌려준 이벤트가 없으면 `null`
  - `scannedThroughSequence`: 서버가 **검사를 마친** 마지막 순번. 돌려준 이벤트와 조회 주체가 볼 수 없어 걸러진 이벤트를 모두 포함한다. 검사한 이벤트가 없으면 `afterSequence`
  - `hasMore`: `scannedThroughSequence < latestSequence`
  - `latestSequence`: 세션 전체의 현재 마지막 순번
- 조회 주체가 볼 수 있는 이벤트만 돌려준다. 걸러진 이벤트도 검사한 것으로 보아 `scannedThroughSequence`는 그 순번까지 전진한다.
- 한 페이지가 `limit`에 차서 끊기면 검사 위치는 **마지막으로 반환한 이벤트**에서 멈춘다. 아직 돌려주지 않은 이벤트를 건너뛰지 않기 위해서다.
- 소비자는 `scannedThroughSequence`를 저장하고 다음 요청의 `afterSequence`로 보낸다. 빈 페이지(`events`가 빈 배열)에서도 같다. `lastDeliveredSequence`는 처리 확인·기록용이며 커서로 쓰지 않는다.
- 예: 커서 10 뒤의 11~12가 모두 볼 수 없는 이벤트이고 최신 순번이 12면 `{ "events": [], "lastDeliveredSequence": null, "scannedThroughSequence": 12, "hasMore": false, "latestSequence": 12 }`를 돌려주고, 소비자는 12를 저장한다.
- NPC 호스트는 받은 이벤트를 처리하고 **NPC 상태 저장이 끝난 뒤** 같은 체크포인트에 커서를 저장한다(5-2).
- 커서 조회와 내부 순번은 서버와 NPC 상태 호스트 사이에서만 쓴다. NPC MCP 도구와 모델, 브라우저에는 내보내지 않는다.
- `afterSequence`가 `latestSequence`보다 크면 `STALE_STATE`다. 소비자가 저장한 순번이 게임 상태보다 앞선 경우로, 자동 복원하지 않는다(5-2).

### 4-4. 전달 보장

- 최소 1회 전달이다. 소비자는 `eventId`로 중복을 거르고, 받은 이벤트를 처리한 뒤 응답의 `scannedThroughSequence`를 NPC 상태와 함께 저장한다.
- 서버는 같은 이벤트를 두 번 만들지 않는다. A의 NPC 로직은 게임 이벤트를 새로 만들지 않고 서버 이벤트를 근거로 기억을 반영한다(AGENTS.md 구현 경계).

### 4-5. 공개 `stateVersion`과 내부 순번 분리 (#5 B 답변 ②, A 동의)

- 공개 `stateVersion`은 **조사관에게 보이는 상태가 바뀔 때만** 올린다. 내부 처리 순서는 이벤트 `sequence`로 따로 관리한다.
- 비공개 이벤트(NPC 사이 전달 등)만 생기면 공개 버전, `STALE_STATE` 여부, 오류 코드·문구가 바뀌지 않아야 한다. 공개 상태가 같은 두 세션의 응답을 비교하는 검사로 확인한다.
- 공개 버전이 같아도 행동 적용 직전에는 내부 상태·위치·권한을 다시 검증한다(3-4).

## 5. 저장·복원

### 5-1. 게임 스냅샷 v2·v3

- 처음 합의는 2절의 `actorId`·`operation`과 4절의 `sequence`·`eventId`를 함께 담은 v2였다. 그런데 PR #69가 2절 부분만으로 v2를 먼저 배포했다. 같은 번호에 이벤트가 있는 형식과 없는 형식이 섞이지 않도록 #79에서 서버 이벤트 기록·무작위 `eventId`를 담은 형식을 v3으로 올렸다(B 제안).
- 5-4의 #76 합의는 v1 거부에 관한 것이다. v2 저장본도 v1과 같이 원본 행을 지우지 않고 거부한 뒤 새 세션을 시작하도록 했다. 과거 UTC 시각을 추정해 채우지 않는 원칙상 v2에 서버 이벤트를 소급해 만들 수 없기 때문이다. 양측 모두 보존할 v2 게임 저장본이 없음을 확인해 #104 리뷰에서 이 처리에 합의했다(2026-12-07).
- NPC 스냅샷 v2와 별도로 관리한다.

### 5-2. 게임·NPC 저장소 분리 (#5 B 답변 ④, A 동의)

- 게임 서버는 게임 스냅샷·요청 기록·승인 이벤트를 자기 저장소에 둔다. 세션이 살아 있는 동안 이벤트 기록을 지우지 않는다.
- NPC 호스트는 NPC 스냅샷과 처리 커서를 자기 저장소의 **같은 체크포인트**에 저장한다. 상대 저장소에 직접 접근하지 않는다(AGENTS.md 구현 경계).
- 복원할 때 NPC 호스트는 저장한 커서 이후 승인 이벤트를 4-3으로 받아 재생한다. 커서가 서버 `latestSequence`보다 앞서면 자동 복원하지 않는다.

### 5-3. 새 조사와 NPC 초기화 확인 (#5 A 후속 의견 4 조건 반영)

NPC 초기 상태는 `caseId`·`caseVersion`만 있으면 만들 수 있다. 두 서비스에 걸친 트랜잭션 없이 다음 순서로 확인한다.

1. 게임 서버가 새 `sessionId`의 게임 스냅샷을 **비활성**으로 저장한다. 기존 세션은 그대로 활성이다.
2. 게임 서버가 NPC 호스트에 `{sessionId, caseId, caseVersion}`으로 초기화를 요청한다. NPC 호스트는 처음 보는 `sessionId`면 초기 상태와 커서 0을 만들고, 이미 있으면 같은 결과를 돌려준다(같은 `sessionId` 재시도는 중복 없이 처리).
3. 초기화가 성공하고 응답의 `sessionId`·`caseId`·`caseVersion`이 요청과 모두 일치하면(#76 합의) 새 세션을 활성화(쿠키·MCP 권한 교체)한 뒤 이전 세션을 지운다.
4. 실패·시간 초과·`sessionId`·`caseId`·`caseVersion` 불일치면 새 세션을 활성화하지 않고 기존 세션을 유지한다. "새 조사"를 다시 누르면 같은 비활성 `sessionId`로 2단계부터 재시도한다.
5. 활성화 전에는 새 세션의 어떤 행동도 적용하지 않는다. 이전 세션 ID로 늦게 도착한 응답·행동 요청은 `SESSION_MISMATCH`로 거절해 새 세션에 적용되지 않는다.

- #79에서 이 순서로 고쳤다. 비활성 세션은 별도 표(`pending_sessions`)로 표시하고 HTTP·MCP 모두 불러오지 않는다. NPC 초기화는 주입 가능한 `npc_initializer`로 두었고, NPC 호스트 연결(#16) 전에는 2단계를 건너뛰고 1·3단계 순서만 지킨다. 초기화 실패는 기존 세션을 유지한 채 503·`RESPONSE_UNAVAILABLE`·`application: "not_sent"`로 답한다(B 제안). 첫 접속(이전 세션 없음)에서 실패하면 비활성 세션을 남기지 않는다.
- 같은 이전 세션의 "새 조사"가 동시에 들어와도 활성 세션은 하나만 생긴다(A 리뷰 반영). 초기화 중에 겹친 요청은 같은 비활성 세션을 함께 쓰고, 활성화 직전에 이전 세션이 아직 활성인지 다시 확인한다. 이전 세션을 대체한 기록(`session_replacements`)을 남겨, 대체가 끝난 뒤 이전 쿠키로 도착한 "새 조사"·복원 요청은 새 세션을 만들지 않고 대체한 세션을 돌려준다. 이 기록은 대체한 세션이 지워질 때 함께 지운다.

### 5-4. v1 저장본

- #76에서 양측 모두 보존할 저장본이 없음을 확인했다. 변환하지 않고 **v1 거부 후 새 세션 생성**으로 처리하며 원본 행은 지우지 않는다. PR #69에 반영했다.

## 6. 버전 필드

- `core.schema.json`의 정수 `ContractVersion`(`const: 1`)을 그대로 쓴다. HTTP `PublicSession`과 MCP 공통 `Result` 봉투에 `contractVersion: 1`을 넣는다(A 안 수락). B가 처음 제안한 문자열 `0.1.0`은 철회한다.
- 값이 다르면 클라이언트·에이전트가 연결을 중단하고 경고한다.

## 7. A 제안 반영 (#5 B 답변 ⑤, A 후속 의견 5)

| 항목                     | 합의 방향                                                                                                                                                                                                                                                             | 담당                                      |
| ------------------------ | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------- |
| 면담 응답 `displayKind`  | 기존 `InterviewResponse`는 유지하고, 서버가 공개 응답을 만들 때 `dialogue`·`testimony`·`notice`를 붙인다. `testimony`는 승인된 `StatementRecord`의 `statementId`와 연결한다. 의도적인 답변 보류는 `dialogue`, 장애 안내는 `notice`이며 증언·증거·시간을 바꾸지 않는다 | 스키마·예시 A(#78), 서버 투영·화면 B(#79) |
| NPC 내부 상태            | 서버 승인 이벤트를 근거로 하고 같은 이벤트는 한 번만 반영한다                                                                                                                                                                                                         | A                                         |
| NPC 이벤트 필드          | 출처·발췌·수신자(`originSourceRef`·`fragmentId`·수신자)는 전달 이벤트의 `payload`에 둔다. 기존 `SharedInformationEvent`를 활용하고 `eventId`·`sequence`·`causationEventId`는 봉투에 유지한다. 이벤트 종류별 필수 필드를 검증한다                                      | 스키마 A, 서버 검증 B                     |
| 자료 열람·전달 권한(E09) | 열람·제시·전달·제공 권한을 나눈다. 최소 발췌 문구·ID와 공개 조건은 A가 정리하고, B가 사건 데이터와 서버 권한 검증에 반영한다                                                                                                                                          | 발췌 A, 데이터·검증 B                     |
| NPC 관찰 범위            | `get_world_state`는 NPC 자신의 위치만 돌려주는 현재 범위를 유지한다. 4-3 커서도 같은 필터를 쓴다                                                                                                                                                                      | B                                         |

## 남은 확인 사항

5-3 활성화 순서, 5-4 v1 거부, 3-5 종결 기준 시간은 #76에서 합의했다(2차 개정 참조). 5초·30초 값은 #10 측정 뒤 조정할 수 있다.

1. E12 치명상 추정 구간의 구체적인 값은 #73 사건 설계 공동 검토에서 확정한다(PR #69의 19:50~20:10은 B 초안).
