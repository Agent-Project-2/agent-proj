# 이슈 #5 게임 측 계약 예시 (B)

B(윤청우)가 작성하는 게임 세션·시간·증거·행동·게임 도구·화면 계약 예시다. 형식은 A(김민경)가 작성한 [공통 계약 초안](../npc/README.md)의 JSON Schema를 그대로 사용하고, 이 폴더는 게임 서버가 실제로 주고받는 값을 보여 준다. 공동 계약 확정(TodoList 1-20)은 별도로 기록한다.

| 파일                                               | 내용                                                                                       | 검증할 형식                                     |
| -------------------------------------------------- | ------------------------------------------------------------------------------------------ | ----------------------------------------------- |
| [session-new.json](examples/session-new.json)      | 새 세션의 공개 상태. 시작·마을·조사·대화 화면(#24·#8)이 읽는 기준                          | `game#/$defs/PublicSession`                     |
| [http-actions.json](examples/http-actions.json)    | `POST /api/actions`의 요청·HTTP 상태·결과와 단계별 시각·상태 버전·이벤트                   | `game#/$defs/ActionRequest`, `ActionResult`     |
| [game-tools.json](examples/game-tools.json)        | 게임 MCP 도구의 호출 주체별 호출·결과와 권한 거절                                          | `mcp#/$defs/Call`, `mcp#/$defs/VersionedResult` |
| [최종 추리·엔딩](../npc/examples/deduction.json)   | A가 작성한 네 엔딩과 미획득 근거 거절. 게임 측 판정 예시로 함께 사용한다                   | `game#/$defs/ActionRequest`, `Verdict`          |
| [server-contract-gaps.md](server-contract-gaps.md) | 게임 서버와 공통 계약의 차이·수정 필요 사항(1-19 정리, 공동 결정 전)                       | -                                               |
| [spec-proposals.md](spec-proposals.md)             | B 측 오류 코드·중복 판별·재시도·이벤트 커서·스냅샷 버전 세부 규격 제안(1-20, 공동 결정 전) | -                                               |

## 출처와 기존 작업

- 장소 5곳·주민 4명·E01과 행동 종류, `requestId` 재전송·`REQUEST_CONFLICT`·`EVIDENCE_NOT_ACQUIRED` 예시는 B의 [PR #36](https://github.com/Agent-Project-2/agent-proj/pull/36)(병합 없이 종료, `a23b874`)과 [PR #40](https://github.com/Agent-Project-2/agent-proj/pull/40)의 `shared/contracts/case-01.json`·`action-examples.json`·`mcp-examples.json`에서 이어 쓴다. 그때의 예시를 현재 스키마의 `sessionId`·`stateVersion`·`replayed`·`STALE_STATE`에 맞춰 다시 만들었다.
- `session-new.json`과 `http-actions.json`은 [PR #53](https://github.com/Agent-Project-2/agent-proj/pull/53)(#7) 게임 서버를 실제로 실행해 얻은 값이다. 예시용으로 세션 ID만 `demo-session`으로 고정했다. 면담 응답 문장은 A의 #10 응답기가 아닌 시험용 고정 문장이다.
- #77 NPC 이름·ID 전환에 맞춰 `case-01-draft-2`의 ID(`taeseok`·`yeojin`·`haewon`·`seonwoo`)를 사용한다. 전환 전 예시는 `case-01-draft-1`의 기존 ID(`dohyeon`·`seoyun`·`harin`·`jaehyeon`)를 썼다.

## 게임 측 규칙 요약

- **시간.** `gameMinute`는 수사 첫날 자정부터 누적한 분이다. 시작은 840(14:00)이다. 처음 반영되는 이동은 5분, 조사는 3분, 면담 발화·증거 제시는 2분, 면담 종료는 1분을 진행한다. 이미 있는 장소로의 이동과 같은 대상 재조사는 시간과 이벤트를 늘리지 않는다. 시간량은 공동 검토 대상 초안이다.
- **상태 버전.** 이벤트가 기록될 때마다 `stateVersion`이 1 오른다. 새 세션은 도착 이벤트 하나로 1에서 시작한다. `expectedStateVersion`은 0 이상의 정수이거나 생략한다. `null`·음수·불리언은 `INVALID_REQUEST`다. 값이 현재 공개 버전과 다르면 `STALE_STATE`로 거절하고, 규칙상 거절처럼 요청 기록에 남긴다. 최신 상태를 받은 뒤에는 새 요청 ID로 보낸다(#76 합의). 이 값은 재전송 비교에 포함되므로 같은 요청 ID에 다른 값을 보내면 `REQUEST_CONFLICT`다.
- **재전송.** 같은 `(sessionId, 행동 주체, requestId)`와 같은 행동은 처음 결과에 `replayed: true`를 붙여 돌려준다. 승인·규칙상 거절·`STALE_STATE`가 모두 대상이다. 수첩 기록의 거절 `WriteReceipt`에는 계약상 `replayed`가 없으므로 같은 거절을 그대로 돌려준다. 같은 ID의 다른 행동은 `REQUEST_CONFLICT`다. 응답기 장애(`failed`, `application: "not_sent"`)는 저장하지 않으므로 같은 ID로 재시도할 수 있다. 다른 행동 주체의 같은 ID는 별개 요청이다.
- **오류 판정 순서.** [제안서 1절](spec-proposals.md#1-오류-코드)의 순서로 코드 하나만 돌려준다. 형식 오류와 사건에 없는 장소·NPC ID는 `INVALID_REQUEST`(세션 확인보다 먼저, 요청 기록에 남기지 않음), 열리지 않았거나 사건에 없는 조사 대상은 `UNAVAILABLE`, 미획득·존재하지 않는 증거는 `EVIDENCE_NOT_ACQUIRED`, 공개된 조사 대상이나 존재하는 주민이 다른 장소에 있으면 `NOT_HERE`다. 상태 전제(`STALE_STATE`)는 공개·위치 규칙보다 먼저 본다.
- **서버 이벤트와 커서.** 상태를 바꾼 행동마다 계약 `GameEvent`를 세션 순번(`sequence`)·무작위 `eventId`(`ev-` + 16진수 12자리)·UTC `recordedAt`과 함께 기록한다. 공개 요약(`state.events`)의 `eventId`는 같은 행동의 서버 이벤트 ID다. 서버와 NPC 상태 호스트 사이의 커서 조회는 [event-cursor.json](examples/event-cursor.json)을 따른다. 서버 이벤트는 #78 확정 필드 `actorId`·`locationId`·`visibility`·`summary`를 갖는다. 공개 범위는 열람 권한으로 정한다. 이동·조사는 그 장소에 있는 NPC(없으면 조사관만), 면담 발화·증거 제시·면담 종료는 면담 상대 NPC만, 증거 획득·판정은 조사관만 본다. 같은 장소의 다른 NPC에게 질문 내용·제시한 증거 ID·증거 확보 사실을 넘기지 않으며, NPC가 보는 `summary`에도 넣지 않는다. 조사관은 자신이 행동 주체인 이벤트를 항상 본다. 조회 주체가 볼 수 있는 이벤트만 돌려주고, 걸러진 이벤트도 `scannedThroughSequence`에 포함한다. 공개 세션은 `contractVersion: 1`과 `PublicEventSummary`(`eventId`·`type`·`gameMinute`·`locationId`·`sourceId`·`text`)로 낸다. 저장본 형식은 3이며 v2 저장본 거부는 A 확인 대기다([제안서 5-1](spec-proposals.md#5-1-게임-스냅샷-v2v3)).
- **새 조사.** `POST /api/session`은 새 세션을 비활성으로 저장하고, NPC 초기화 확인(#16 연결 전에는 생략) 뒤 활성화한 다음 이전 세션을 지운다([제안서 5-3](spec-proposals.md#5-3-새-조사와-npc-초기화-확인-5-a-후속-의견-4-조건-반영)). 초기화에 실패하면 기존 세션과 쿠키를 그대로 두고 503을 돌려주며, 다시 요청하면 같은 비활성 세션으로 재시도한다. 같은 이전 세션의 동시 요청은 활성 세션 하나로 모이고, 대체가 끝난 뒤 이전 쿠키로 온 요청은 대체한 세션을 돌려받는다.
- **HTTP 상태.** 승인 200, `INVALID_REQUEST` 400, JSON이 아닌 본문(`Content-Type`이 `application/json`이 아님) 415(본문은 `INVALID_REQUEST` 결과), 8 KiB를 넘는 본문 400, `SESSION_MISMATCH`·`REQUEST_CONFLICT`·`STALE_STATE` 409, `RESPONSE_UNAVAILABLE` 503, 그 밖의 규칙상 거절(`NOT_HERE`·`UNAVAILABLE`·`EVIDENCE_NOT_ACQUIRED`) 403. 형식 오류·세션 불일치는 요청 ID를 신뢰할 수 없으므로 결과에 `requestId`를 넣지 않는다.
- **NPC 위치.** 주민의 위치·활동은 게임 시각만으로 계산하는 규칙 일정에서 나온다. 일상 이동은 LLM을 호출하지 않는다. 현재 CASE 01 일정은 시작 배치를 유지한다.
- **도구 권한.** `get_world_state`·`get_accessible_evidence`는 조사관과 NPC가 각자 허용된 범위만 조회한다. `present_evidence`는 조사관 전용이다. 호출 주체는 도구 인자가 아니라 인증된 전송 문맥에서 정한다. 조회 불가 증거와 존재하지 않는 증거는 같은 코드로 거절한다.
- **MCP 결과 봉투.** 게임 도구 결과는 `{contractVersion: 1, name, outcome}`(`VersionedResult`)이고, MCP 서버는 이 봉투 전체를 `structuredContent`에 싣는다. 텍스트 내용도 같은 JSON이다. 도구 오류와 규칙상 거절·실패(`rejected`·`failed`)는 `isError: true`다. 토큰이 없거나 세션을 찾지 못한 전송 단계 거절도 같은 봉투를 쓴다([#78 확정 계약](../npc/confirmed-contract.md#초기화-저장-형식-및-버전)).
- **면담 표시 종류.** 승인한 면담 발화·증거 제시 응답에는 서버가 `displayKind`를 붙인다. 응답기가 아직 문자열만 돌려주므로 지금은 모두 `dialogue`이고, 면담 종료·이동·조사 결과에는 붙이지 않는다. 공식 진술 `testimony`(`statementId` 연결)는 `StatementRecord` 확정([차이 2-6](server-contract-gaps.md)) 뒤, 장애 안내 `notice`는 구조화 응답 연결(#10·#16) 뒤 붙인다. 화면은 `notice`를 주민 발화로 보여 주지 않고 안내로 표시한다.
- **NPC 행동 요청.** `request_npc_action`은 인증된 NPC 주체만 쓴다(조사관·사건에 없는 NPC는 `FORBIDDEN`). 형식 오류, 사건에 없는 장소, 그 NPC가 볼 수 없는 `causationEventId`는 도구 오류 `INVALID_REQUEST`이며 요청 기록에 남기지 않는다. 지금은 이동(`move`)만 실행한다. 승인한 이동은 규칙 일정 위에 덮어쓰는 위치로 남아 다음 이동까지 유지되고, 게임 시각은 바꾸지 않는다. 주민 위치는 지도에 공개되므로 공개 요약(`npc_action_applied`)을 남기고 `stateVersion`을 올린다. 서버 이벤트 `npc_action_applied`는 이동한 NPC와 출발·도착 장소에 있던 NPC만 본다. 이미 그 장소에 있거나, 판정이 끝났거나, 아직 열지 않은 행동(`request_meeting`·`offer_evidence`·`publish_statement`·`correct_statement`)은 `UNAVAILABLE`로 거절하고 요청 기록에 남긴다. 중복 처리 키는 NPC별 `(sessionId, npcId, requestId)`다.
- **결과 조회.** `get_action_result`는 조사관과 NPC 모두 쓸 수 있고, 호출 주체 자신의 MCP 요청 기록만 읽는다. 기록이 있으면 `found`와 `WriteReceipt`(승인은 원래 `eventId`와 `replayed: true`), 없으면 `unconfirmed`다. `unconfirmed`를 받으면 자동 재전송이나 새 ID 제출 없이 같은 ID로 결과를 계속 확인한다([#78 확정 계약](../npc/confirmed-contract.md)). HTTP로 보낸 요청이나 경로가 없는 기록은 `REQUEST_CONFLICT`다. 그 요청은 처음 경로(HTTP)에서 결과를 확인한다. 조회는 상태를 바꾸지 않는다. `pending`·`not_applied`는 #10 응답기 연결 때 추가한다.

## 남은 작업

- TodoList 1-19: 게임 도구 Mock은 `game/server/app/mcp/game_tools.py`, 예시 회귀 검사는 `game/server/tests/test_contract_examples.py`에 있다([PR #56](https://github.com/Agent-Project-2/agent-proj/pull/56)). 서버와 공통 계약의 차이·수정 필요 사항은 [server-contract-gaps.md](server-contract-gaps.md)에 따로 정리했다.
- TodoList 1-20 B 측 세부 규격(오류 코드·중복 판별·재시도·이벤트 커서·스냅샷 버전)은 [spec-proposals.md](spec-proposals.md)에 제안했다. 2026-12-05 #5의 A 검토를 반영해 개정했고, 공동 확정은 #76에서 한다.
- TodoList 1-20(공동): E01 외 증거 9종↔16종 매핑, 보호 자료 공개 범위를 A와 함께 확정한다. 도구 결과의 MCP 전송 형식과 MCP 봉투의 `contractVersion`은 #78 확정 계약에 맞춰 반영했다(#79).
- 실제 MCP 서버는 `game/server/app/mcp/server.py`(#12)다. 이 폴더의 MCP 예시는 계약 예시이며, 실제 stdio 호출 검증은 `game/server/tests/test_mcp_server.py`에 있다. NPC 도구 연동은 #14에서 검증한다.
