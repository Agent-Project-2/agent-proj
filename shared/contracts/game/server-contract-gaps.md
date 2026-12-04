# 게임 서버와 #5 공통 계약의 차이·수정 필요 사항

B(윤청우)가 TodoList 1-19(게임 계약 Mock)를 마무리하며 정리한 목록이다. 비교 기준은 A(김민경)의 [공통 계약 초안](../npc/README.md)과 JSON Schema, 대상은 main의 `game/server`([PR #53](https://github.com/Agent-Project-2/agent-proj/pull/53))와 게임 도구 Mock([PR #56](https://github.com/Agent-Project-2/agent-proj/pull/56))이다. 조사·증거 획득([PR #57](https://github.com/Agent-Project-2/agent-proj/pull/57))은 병합 전이라 영향만 적었다.

현재 서버의 공개 상태·행동 결과·면담 문맥·도구 결과는 스키마 검증을 통과한다. 아래 항목은 스키마가 허용하지만 계약 README의 규칙과 다르거나, 계약에 정의됐지만 서버에 아직 없는 부분이다. 2026-12-03 기준 B의 정리이며 A의 검토와 공동 결정(TodoList 1-20) 전이다.

## 1. 서버 수정이 필요한 차이

계약 규칙과 서버 동작이 다르다. 고치면 계약 예시(`examples/`)와 회귀 검사도 함께 바뀐다.

| 번호 | 계약                                                                        | 현재 서버                                                                                                                                                                           | 제안                                                                                                                                                                          | 담당·시점               |
| ---- | --------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ----------------------- |
| 1-1  | 오류 코드 의미: `NOT_HERE`는 위치 조건, `UNAVAILABLE`은 조사 대상 잠금      | 다른 장소의 조사 대상을 조사하면 `UNAVAILABLE`. 등록되지 않은 장소로 이동해도 `UNAVAILABLE`. 존재하지 않는 NPC와 면담하면 `NOT_HERE`                                                | 존재 여부를 드러내지 않으려는 현재 방식을 유지할지, 계약 의미에 맞출지 공동 결정. 맞출 경우 미등록 대상은 `INVALID_REQUEST` 또는 `UNAVAILABLE`, 다른 장소의 대상은 `NOT_HERE` | B 구현, 공동 결정(1-20) |
| 1-2  | 중복 처리 키는 인증된 `(sessionId, actorId, requestId)`                     | 반영. 요청 기록을 행동 주체별로 나눴다(`act`·`add_record`의 `actor`, 기본 조사관). 저장본 형식 2, 형식 1은 조사관 기록으로 옮겨 읽는다. NPC 주체는 #14·#16에서 인증 문맥으로 넘긴다 | NPC 행동 요청(#16)을 받기 전에 요청 기록 키에 행동 주체를 넣는다. 저장본 형식(`snapshotVersion`)도 올린다                                                                     | B, 반영(PR {PR})        |
| 1-3  | 같은 키의 다른 입력은 충돌                                                  | `STALE_STATE`·`REQUEST_CONFLICT` 거절은 저장하지 않는다. 그래서 `STALE_STATE`를 받은 요청 ID를 다른 `expectedStateVersion`으로 다시 보내면 새 요청으로 처리된다                     | 최신 상태를 받은 뒤 같은 ID로 재시도할 수 있는 현재 방식이 의도라면 계약 README에 예외로 적는다. 아니면 `STALE_STATE`도 저장한다                                              | 공동 결정(1-20)         |
| 1-4  | 모델·Skill 호출이 끝난 뒤 세션 버전·위치·권한을 다시 검증                   | 세션 잠금 안에서 응답기를 동기 호출한다. 재검증은 필요 없지만 응답을 기다리는 동안 같은 서버의 다른 요청이 막힌다                                                                   | 실제 응답기(#10) 연결 때 잠금 밖에서 호출하고, 적용 직전에 `stateVersion`·위치를 다시 확인한다. PR #53 리뷰에서 A가 지적한 항목                                               | B, #10·#16 연동         |
| 1-5  | 쓰기 실패 결과는 `application`(`not_sent`·`unknown`)으로 적용 여부를 알린다 | 반영. 응답기 장애 `failed`에 `"application": "not_sent"`를 넣는다. `http-actions.json` 예시도 갱신                                                                                  | 서버 안의 실패는 적용되지 않았음이 확실하므로 `"application": "not_sent"`를 넣는다                                                                                            | B, 반영(PR {PR})        |

## 2. 계약에 있지만 서버에 아직 없는 기능

| 번호 | 계약                                                                                                                       | 현재 서버                                                                                                                                                                                | 담당 이슈            |
| ---- | -------------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | -------------------- |
| 2-1  | `submit_deduction` 행동과 `Verdict`                                                                                        | 구현(3-27). 증거 근거 조합으로 채점한다. 진술(`statement`) 근거는 소유만 확인하고 채점 조합에는 아직 없다(2-6 이후)                                                                      | #15                  |
| 2-2  | `get_investigation_records`·`add_investigation_record`, `NotebookRecord`                                                   | 구현(2-3). 진술 기록 ID는 공개 면담 기록의 이벤트 ID(`ev-N`)를 임시로 쓴다. `StatementRecord` 확정 시 바꾼다                                                                             | #6(2-3)              |
| 2-3  | `send_message`·`request_npc_action`·`get_action_result`, `WriteReceipt`·`ReceiptLookup`, `information_shared` 승인 이벤트  | 없음. Mock은 `FORBIDDEN`                                                                                                                                                                 | #14·#16              |
| 2-4  | NPC의 `get_accessible_evidence`는 공유가 승인된 자료를 포함                                                                | 공유 승인 흐름이 없어 NPC 목록은 항상 빈 배열                                                                                                                                            | #14·#16              |
| 2-5  | 증거 획득 방식 `voluntary_disclosure`                                                                                      | 조사 대상의 `dispatch`·`inspection`·`official_record`만 지원(PR #57)                                                                                                                     | #16                  |
| 2-6  | `InterviewResponse`(`proposed`·`fallback`, `basisRefs`, `decision`)와 `StatementRecord`(진술 ID·공개 범위·정정)            | 응답기가 문자열만 돌려주고 면담 기록은 `InterviewTurn`으로만 남는다. `fallback`을 정상 응답으로 기록할지 정하지 않았다                                                                   | 공동 검토 후 #10·#16 |
| 2-7  | 서버 이벤트 `GameEvent`(`sequence`·`causationEventId`·`recordedAt`)와 브라우저 공개 요약의 분리                            | 공개 요약 형식의 이벤트(`ev-N`)만 있다. 순번·원인 이벤트·UTC 기록 시각이 없다                                                                                                            | 공동 결정(1-20) 후 B |
| 2-8  | 증거의 구조화 시각 `EvidenceRecord.eventTime`·`recordedTime`(`TimePoint`)                                                  | 반영. 사건 원본 증거에 `eventAt`·`recordedAt`(TimePoint)을 두고 `GameSession.evidence_records()`가 계약 `EvidenceRecord`를 낸다. 공개 상태에는 넣지 않는다. 구간 값은 1-9 검토 대상 초안 | B, 반영(PR {PR})     |
| 2-9  | MCP 전송 매핑(`tools/call`, `structuredContent`, 업무 거절 `isError: true`)                                                | 구현(#12). stdio 서버가 계약 인자 스키마로 도구를 등록한다. 호출 주체는 `_meta` 토큰(`GAME_MCP_GRANTS`)으로 정한다. 토큰 발급·NPC 도구 등록은 1-20                                       | #12                  |
| 2-10 | 운영 필수 버전(`contractVersion` 등)                                                                                       | 서버가 `contractVersion`을 보내지 않는다. 계약은 지금 버전 없는 예시도 허용                                                                                                              | 공동 결정(1-20)      |
| 2-11 | A의 [#51 인계](../../../docs/npc-social-state-handoff.md#후속-인계) "#7": 서버 이벤트 커서와 NPC 비공개 스냅샷을 함께 저장 | 세션 스냅샷에 이벤트 커서·NPC 스냅샷 자리가 없다. NPC 상태는 아직 게임 세션 저장과 묶여 있지 않다                                                                                        | #7·#9 연동(공동)     |

## A(에이전트) 쪽에서 확인할 사항

A의 코드(`agent/`)나 연동 작업에 영향이 있는 항목만 모았다. 번호는 위 표를 가리킨다.

- **#10 심문 응답기 연결.** 게임 서버는 지금 `Responder = Callable[[InterviewContext], str]`(동기, 문자열 반환)를 받는다. `InterviewResponse`를 그대로 받을지, 어댑터가 `utterance`만 넘길지 정해야 한다(2-6). 실제 연결 때 응답기 호출이 잠금 밖으로 옮겨지고 적용 전 재검증이 생긴다(1-4). 응답기 장애는 지금처럼 상태를 바꾸지 않는 `failed`이며 `application: "not_sent"`를 포함한다(1-5).
- **#14·#16 NPC 도구와 행동 요청.** 게임 도구 Mock은 `get_world_state`·`get_accessible_evidence`·`present_evidence`만 처리하고 나머지 계약 도구는 `FORBIDDEN`으로 거절한다(2-3). NPC의 증거 목록은 공유 승인 흐름이 생길 때까지 비어 있고(2-4), NPC의 세계 상태 조회는 자기 위치와 자신만 돌려준다(3절). 중복 처리 키에는 행동 주체가 들어가 있다(1-2). NPC 요청은 인증된 NPC 주체로 넘겨야 한다.
- **#9 NPC 저장.** 게임 세션 스냅샷과 NPC 스냅샷을 함께 저장하는 방식은 아직 없다(2-11).
- **오류 코드.** `NOT_HERE`·`UNAVAILABLE` 구분(1-1)과 `STALE_STATE` 재시도(1-3)가 정해지면 A의 Mock·검증 사례의 기대 코드도 맞춰야 할 수 있다.

수첩 기록과 판정은 상태 버전을 올리지만 `PublicSession.events`에는 넣지 않는다. 공개 이벤트 종류에 기록·판정이 없기 때문이다. `WriteReceipt.eventId`에는 수첩 기록 ID(`note-N`)를 넣는다. 공개 이벤트에 넣을지는 2-7과 함께 정한다. 판정은 공개 상태 대신 `GET /api/deduction`으로 다시 읽는다.

## 3. 계약 문서에 보완이 필요한 사항

계약 README에 아직 없는 서버 규칙이다. B 쪽 규칙은 [게임 측 계약 README](README.md)에 적었고, 공통 계약 README에 옮길지는 A와 정한다.

- HTTP 상태 코드: 승인 200, `INVALID_REQUEST` 400, JSON이 아닌 본문 415, `SESSION_MISMATCH`·`REQUEST_CONFLICT`·`STALE_STATE` 409, 그 밖의 규칙상 거절 403, `RESPONSE_UNAVAILABLE` 503. 본문 상한은 8 KiB다.
- `expectedStateVersion`: 0 이상의 정수이거나 생략한다. `null`·음수·불리언은 `INVALID_REQUEST`다. 값은 중복 처리 비교에 포함된다.
- 규칙상 거절도 요청 기록에 남는다. MCP `present_evidence`가 미획득 증거로 거절돼도 같은 요청 ID는 이후 `replayed` 결과를 돌려준다. HTTP 행동과 MCP 도구는 같은 조사관의 요청 기록을 공유한다(1-2와 함께 확정).
- NPC의 `get_world_state`는 자기 위치와 자신만 돌려준다. 계약의 "관찰 가능한 NPC"에 같은 장소의 다른 NPC를 포함할지는 정하지 않았다. 지금은 PR #54 예시(A 승인)를 따른다.
- 공통 계약 README의 "공동 검토 항목" 첫 줄은 B의 옛 목업 9종을 기준으로 한다. 현재 main 서버에는 E01만 있고, PR #57이 공식 경로의 E02~E12·E15를 추가한다. 갱신은 A의 문서이므로 A에게 제안한다.

## 4. 예시·회귀 검사 영향

- `game/server/tests/test_contract_examples.py`가 `session-new.json`, `http-actions.json`, `game-tools.json`을 실제 서버·Mock 결과와 비교한다. 시간량이나 공개 상태가 바뀌면 실패한다.
- PR #57은 광장·구 사무소·기록관·진료소에 조사 대상을 추가한다. #56을 먼저 병합하고, PR #57에서 `session-new.json`과 `http-actions.json` `finalState`의 `places`를 서버 출력으로 다시 생성한다.
- 1번 항목을 고치면 `http-actions.json`의 해당 단계(등록되지 않은 장소 등)도 바뀐다.
