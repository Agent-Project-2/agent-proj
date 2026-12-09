# #78 NPC 계약 및 독립 검증

2026-12-08 목표의 A 담당 산출물이다. PR #61·#62는 양측 제안이고, 신규 연동은 #76 합의와 이 문서의 스키마·예시를 사용한다. 양측 호환성 검증은 #80에서 진행한다. [PR #61](https://github.com/Agent-Project-2/agent-proj/pull/61) · [PR #62](https://github.com/Agent-Project-2/agent-proj/pull/62) · [#76 제한·저장 합의](https://github.com/Agent-Project-2/agent-proj/issues/76#issuecomment-7435621259) · [#76 분담](https://github.com/Agent-Project-2/agent-proj/issues/76#issuecomment-7435730807) · [#76 최종 확인](https://github.com/Agent-Project-2/agent-proj/issues/76#issuecomment-7441261091)

## 오류 우선순위와 공개 범위

1. 입력 형식과 인증 주체에게 허용된 장소·NPC 목록을 검증한다. 목록 밖 ID와 잘못된 입력은 `INVALID_REQUEST`다.
2. 요청과 인증 세션이 다르면 `SESSION_MISMATCH`다.
3. 공개된 도구·행동의 주체 권한을 확인한다. 권한 위반은 `FORBIDDEN`이다.
4. 같은 요청 키의 기록을 확인한다. 같은 입력이면 기존 응답과 `replayed: true`를 반환하고, 입력이나 경로가 다르면 `REQUEST_CONFLICT`다.
5. 공개 `expectedStateVersion` 불일치에서만 행동 요청에 `STALE_STATE`를 반환한다. 비공개 이벤트만 발생한 경우 공개 버전과 공개 응답은 그대로다.
6. 잠긴·비공개·미존재 조사 대상은 같은 `UNAVAILABLE`로 처리한다. 미획득·미존재 증거도 같은 `EVIDENCE_NOT_ACQUIRED`를 사용한다.
7. 허용된 NPC나 공개 조사 대상이 다른 장소에 있으면 `NOT_HERE`다.
8. 적용 직전에도 권한·위치·내부 전제를 다시 검사한다. 공개 상태가 그대로인 경우 규칙에 맞는 거절 코드와 공개 가능한 공통 문구를 반환한다.

열람, 제시, 전달, 자발적 제공은 각 권한에 따라 검증한다. 결과 조회에는 현재 인증 주체와 현재 공개 권한을 적용한다. NPC는 승인된 기억·관계와 관찰 가능한 자료를 사용한다. E09의 공개 조건과 판정 근거는 아래의 발췌 예시를 따른다.

## E09 보호기관 한정 회신

- `e09-protection`과 `e09-identity`는 증거 `E09`의 발췌다. 제목은 **보호기관 한정 회신**으로 표시한다. 획득 전에는 보호기관 조회라는 중립 안내만 사용하고, 일부만 획득했다면 확보한 발췌만 한 개의 E09 항목에 표시한다. 보호자의 성명·주소와 승인되지 않은 본문은 투영하지 않는다.
- 기록관의 공식 조회는 E07과 E08 또는 공식 경로의 E06을 대조해 두 발췌를 함께 확보한다. NPC 협력 없이도 이 경로를 이용할 수 있다. 과거 사건은 E07과 `e09-protection`을, 실제 신원은 `e09-identity`를 근거로 확인한다. E09의 보유 표시만으로 두 발췌의 입증을 대신할 수 없다.
- NPC 간 전달과 이선우의 검증된 확인본 자발적 제공은 발췌별 보유·공개 권한을 확인한다. NPC 간 전달은 같은 장소에서만 승인하며 수신 NPC에게만 해당 발췌를 전달한다. 전달 자체로 조사관의 수첩에 E09가 추가되지 않는다. 자발적 제공은 서버가 승인한 발췌만 조사관에게 추가한다. 반복 획득이나 공식 조회로 발췌 범위가 늘어나도 E09는 한 건이다.
- `E09FragmentBasis`는 A 계약 검증에서 E09와 발췌를 연결하는 참조다. [E09 발췌·조회·판정 예시](examples/e09-disclosure.json)는 판정 경로와 고정 문구를 검증하는 서버측 테스트 자료다. 런타임 후보의 생성·권한 부여 규칙, B 서버의 사건 데이터·판정과 제품 전송 형식은 #15·#79·#82에서 동기화한다. [#73 제안 및 확인](https://github.com/Agent-Project-2/agent-proj/issues/73#issuecomment-7476384709) · [#82 B 답변 8-2](https://github.com/Agent-Project-2/agent-proj/issues/82#issuecomment-7468054913)

## 요청 키와 결과 조회

키는 `(sessionId, 인증된 actorId, requestId)`다. 지문은 `operation`, 정규화한 입력, `expectedStateVersion`으로 만든다. HTTP 행동은 `action:<type>`, HTTP 수첩은 `http:notebook`, MCP는 `tool:<name>`을 사용한다. 주체는 호출에 인증된 정보에서 얻는다. 승인·규칙상 거절·확정 stale를 기록한다. 재생에서는 이벤트를 다시 만들지 않는다.

| 처음 받은 결과                          | 호출 측 동작                                                                                                                                                                                              |
| --------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 승인 또는 규칙상 거절                   | 결과를 사용한다. 재생은 원래 결과와 이벤트 ID를 유지한다.                                                                                                                                                 |
| `INVALID_REQUEST`, `SESSION_MISMATCH`   | 입력 또는 세션을 갱신하고 새 ID를 사용한다.                                                                                                                                                               |
| `REQUEST_CONFLICT`                      | ID 재사용 오류를 기록한다. 의도한 새 요청에는 새 ID를 사용한다.                                                                                                                                           |
| `STALE_STATE`                           | 최신 공개 상태를 읽고 다시 판단한다. 다시 제출할 때 새 ID를 쓴다. 같은 ID·입력은 기록된 stale을 재생한다.                                                                                                 |
| `application: "not_sent"`               | 최초 경로에서 같은 입력·ID를 재전송할 수 있다. 에이전트 재시도는 최대 2회이며 간격은 1초, 3초다.                                                                                                          |
| `application: "unknown"` 또는 전송 장애 | MCP는 원래 ID로 결과를 먼저 조회한다. `pending`이면 기다리고 `unconfirmed`이면 적용 여부를 계속 확인한다. 미확정 상태에서 새 ID 제출이나 자동 재전송을 보류한다. 원 요청의 재확인은 최초 경로를 사용한다. |

`get_action_result`는 읽기 전용이다. `found`에는 승인 또는 거절의 원래 `receipt`가 있다. `pending`은 확인된 진행 중, `unconfirmed`는 확인 가능한 기록의 부재나 조회 불가, `not_applied`는 미적용 종결이 확인된 상태다. 그 세 상태에는 `receipt` 필드가 없다. 종결된 요청을 같은 키와 입력으로 다시 쓰면 `failed`와 `application: "unknown"`을 반환한다. 미적용 확정은 조회의 `not_applied`로 확인한다.

응답기 전체 제한 시간은 기본 **5초**다. 정상적으로 시간 초과를 처리한 작업자는 진행 중 기록을 정리하고 `not_sent`를 돌려준다. 비정상 종료 등으로 기록이 남은 경우 최초 `pending` 기록 후 **30초부터** 개발용 명령으로 명시적으로 종결할 수 있다. 시간 경과와 결과 조회 자체는 종결을 일으키지 않는다. 종결 기록은 같은 키의 늦은 요청과 기존 작업자의 적용을 차단한다. 구체적인 명령·저장·차단은 B의 #10 응답기 연결에서 다룬다. 기본 시간은 #10 실측 이후 조정할 수 있다. [호출·조회·실패 예시](examples/host-protocol.json)

## 이벤트와 NPC 상태

- 상위 `GameEvent`는 `eventId`, `sequence`, `sessionId`, `type`, `actorId`, `requestId`, `causationEventId`, `locationId`, `gameMinute`, `recordedAt`, `visibility`, `payload`, `summary`를 갖는다. 무작위 `ev-` 뒤 12자리 소문자 16진수 ID와 세션 순번을 분리한다. 원인 요청·이벤트 없는 경우 두 참조의 값은 `null`이다. `recordedAt`은 UTC 밀리초를 포함한다.
- NPC가 소비하는 기존 이벤트 여섯 종류의 payload를 검증한다. `information_shared`에는 발신·수신 NPC, 원출처, 발췌, 공개 범위 및 발췌 요약이 필요하다. `npc_action_applied`에는 NPC와 승인 행동, `player_action_applied`에는 승인 행동, `evidence_acquired`에는 증거 ID와 획득 기록, `statement_published`에는 승인 진술, `deduction_decided`에는 판정 ID가 필요하다. B의 이동·조사·면담 이벤트를 이 표현으로 전달하는 매핑은 #79·#80에서 대조한다.
- `PublicEventSummary`는 권한이 확인된 이벤트에서 `eventId`, `type`, `gameMinute`, `locationId`, `sourceId`, `text`만 투영한다. 내부 순번·커서·원인 참조와 비공개 데이터는 브라우저·모델·NPC MCP 도구에 제공하지 않는다.
- 서버와 NPC 호스트의 커서 요청은 `afterSequence`를 필수로 받고 `limit` 기본값은 50, 최댓값은 200이다. `lastDeliveredSequence`는 이번 페이지의 마지막 전달 순번이며 빈 배열이면 `null`이다. 다음 조회는 `scannedThroughSequence`를 사용한다. 숨겨진 이벤트만 있던 페이지도 검사한 위치까지 전진한다. 페이지가 가득 차면 마지막으로 전달한 위치까지 검사한다. 저장 위치가 `latestSequence`보다 앞서면 커서 `STALE_STATE`를 반환한다.
- 최소 1회 전달을 전제로 같은 `eventId`는 한 번 반영한다. 동일 ID의 내용이 바뀌면 `REQUEST_CONFLICT`다. NPC 스냅샷과 스캔 위치는 처리 성공 후 같은 체크포인트에 저장한다. 게임 승인 기록과 NPC 저장소는 각 서비스가 소유한다. [이벤트·빈 페이지 예시](examples/host-protocol.json)

## 초기화, 저장 형식 및 버전

게임 호스트는 새 게임 세션을 비활성 상태로 저장한다. NPC 호스트는 `sessionId`, `caseId`, `caseVersion`으로 초기화하고 최초 체크포인트의 커서를 0으로 만든다. 같은 요청을 재시도하면 기존 상태·이벤트 위치를 보존하고 같은 초기화 확인을 돌려준다. 예시의 확인 응답 `status: "initialized"`에 있는 세 식별자가 모두 요청과 일치할 때 활성화할 수 있다. 오류, 시간 초과 또는 불일치 시 기존 활성 세션을 유지한다. 늦게 도착한 이전 세션의 요청은 새 세션에 적용하지 않는다. [초기화 요청·응답](examples/session-initialization.json)

새 NPC 저장은 `snapshotVersion: 2`다. 불변 사건 버전은 `caseVersion`으로 확인한다. #77 전환에서 현재 사건의 형식 1 읽기는 보존되고, 이전 사건의 형식 1·2 복원은 원본을 유지한 채 거부된다. B 게임 스냅샷 형식 1의 복원 거부는 #69에서 병합됐다. [#77 전환 PR](https://github.com/Agent-Project-2/agent-proj/pull/92) · [#69](https://github.com/Agent-Project-2/agent-proj/pull/69)

신규 HTTP 공개 세션과 MCP `Result` 봉투에는 정수 `contractVersion: 1`이 있다. A Mock과 NPC 도구의 공통 봉투는 `{contractVersion, name, outcome}`이다. MCP 어댑터는 `structuredContent`에 봉투를 싣고 업무 거절은 `isError: true`로 표시한다. RPC ID는 전송 응답을 연결하고 `requestId`는 업무 재시도에 사용한다. 버전이 없거나 다르면 신규 연결의 쓰기를 보류하고 경고한다. #79 동기화 전까지 기존 B 예시를 읽는 `PublicSession`·`Result`를 유지하고, 신규 연결은 `VersionedPublicSession`·`VersionedResult` 정의를 사용한다. `NpcJournalEvent`는 기존 저장 이벤트의 형식을 읽는다.

## 면담과 판정

A의 `InterviewResponse`는 기존 발화·근거·판단을 유지한다. B가 공개 응답의 `displayKind`를 부여한다. 의도적 답변 보류는 `dialogue`, 승인한 공식 진술은 `testimony`이며 `statementId`로 연결한다. 장애에는 `notice`를 표시하고 진술·증거·시간을 변경하지 않는다. NPC의 내부 근거와 공유 판단은 승인된 공개 투영에 포함되지 않는다. [면담 표시 예시](examples/host-protocol.json)

기본 판정은 `true`, `normal`, `bad`, `incomplete`를 사용한다. 적응형 마지막 반응이 실패해도 판정 ID와 엔딩을 유지한다. [판정 예시](examples/deduction.json)

## 후속 연동

| 이슈        | 사용할 계약과 남은 작업                                                                                                                                                                                   |
| ----------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| #77         | [CASE 01 예시](examples/case-01-npc.json)와 [판정 예시](examples/deduction.json)의 이름·ID·사건 버전을 PR #92로 전환한다.                                                                                 |
| #79         | [호스트 계약 예시](examples/host-protocol.json)로 서버 오류·구조화 면담·승인 이벤트·버전 및 게임 예시를 동기화한다. #7 활성화 순서와 #10 종결 명령을 연결한다.                                            |
| #80         | 같은 계약·사건 버전의 양측 Mock과 공개 투영·오류·이벤트·복원·네 엔딩을 교차 검증한다.                                                                                                                     |
| #9~#11      | [NPC 초기화](examples/session-initialization.json), [CASE 01](examples/case-01-npc.json)과 [면담·이벤트 예시](examples/host-protocol.json)로 저장, 심문, 수신 기억·소문·관계를 확인한다.                  |
| #48         | [CASE 01](examples/case-01-npc.json)의 사건 참조와 공개 범위를 Skills 판단에 적용하고 #77 전환 뒤 회귀를 확인한다.                                                                                        |
| #81·#82·#14 | NPC 도구의 버전 봉투와 호스트 승인·수신 경계를 MCP 서버 등록 및 실제 도구 호출에 적용한다.                                                                                                                |
| #16         | [호스트 계약](examples/host-protocol.json)과 [초기화](examples/session-initialization.json)로 실제 클라이언트의 버전 확인, 자율 판단, 최초 경로 재시도, 결과 조회·이벤트 소비·영속 체크포인트를 연결한다. |
| #83         | [기본 판정 네 가지](examples/deduction.json)의 판정 ID에 적응형 엔딩 대사와 실패 시 기본 반응을 연결한다.                                                                                                 |

## 검증 기록

Linux, Python 3.12.14, pytest 9.2.0, Node.js 24.22.3에서 저장소 잠금 의존성을 사용했다. 모델 환경변수를 제외하고 기존 MCP stdio 회귀에는 로컬 자식 프로세스 통신을 허용했다. 실제 모델 호출은 0회다.

| 검증                                           | 기준선                                | #78 반영                              |
| ---------------------------------------------- | ------------------------------------- | ------------------------------------- |
| A 전체 `python -m pytest agent/tests -q`       | 최신 `main` `52c6f8f`에서 398개 통과  | 419개 통과                            |
| B 서버 `cd game/server && python -m pytest -q` | 같은 기준선에서 225개 통과            | 225개 통과                            |
| #92 적용 상태의 A 집중 검증                    | 161개 통과, 2개 실패, 102개 설정 오류 | 182개 통과, 2개 실패, 102개 설정 오류 |
| #92 적용 상태의 B `tests/test_deduction.py`    | 31개 통과, 3개 실패                   | 31개 통과, 3개 실패                   |

- 최초 기준선 `00ac9aa`에서는 A 292개, B 204개가 통과했다. 재개 시점에 #90·#91이 병합된 `52c6f8f`로 작업 기준선을 갱신했다. #92 헤드 `5252710`은 별도 worktree에 적용했다. [최신 기준선](https://github.com/Agent-Project-2/agent-proj/commit/52c6f8fe4876131676b22d0274bc1622f02b3b79) · [#92](https://github.com/Agent-Project-2/agent-proj/pull/92)
- #92를 적용한 A 집중 검증은 NPC 상태·관계·면담·계약 Mock과 Skills·도구 테스트를 실행했다. #78 추가 전후 실패·오류의 테스트 ID가 동일했다. #90의 CASE 01 이름·ID 참조와 #91 테스트의 이전 사건 버전을 #77 후속 동기화에 넘긴다. 신규 #78 검증 21개는 전환 전후 모두 통과했다.
- #92 적용 시 B 공식 확보 경로로 증거를 얻은 뒤 `r-verdict-true`, `r-verdict-normal`, `r-verdict-bad`를 제출하면 모두 `incomplete`다. 전환된 A 판정 선택값을 기존 B 사건 데이터가 판정하지 못하는 #79 동기화 항목이다.
- 최신 B의 `GameSession.new()`에서 미등록 장소 이동은 `UNAVAILABLE`, 미등록 NPC 면담은 `NOT_HERE`였다. 사무소의 공개 `scene-report`를 광장에서 조사해도 `UNAVAILABLE`이었다. 합의 규격의 기대값은 각각 `INVALID_REQUEST`, `INVALID_REQUEST`, `NOT_HERE`다.
- 같은 ID로 `travel`을 제출해 `STALE_STATE`를 받은 뒤 현재 버전으로 다시 제출하면 B는 승인했다. 합의 규격은 기존 결과 저장, 같은 ID의 버전 변경에 `REQUEST_CONFLICT`, 재판단한 요청은 새 ID다.
- B `public_state()`와 `get_world_state` 결과에 `contractVersion`이 빠져 신규 스키마가 거부했다. 공개 이벤트 예시는 `ev-1`과 `requestId`를 포함하고, `get_action_result`는 현재 게임 도구에서 지원되지 않는다. #79에서 버전·공개 투영·조회 형식을 동기화하고 #80에서 대조한다.
- B 제안서 2차 개정 `d86854c`는 공개 stale 기준·5초/30초·세 식별자 확인·게임 v1 거부를 반영했다. 2차 개정의 종결 방식 대기는 #76 후속 양측 댓글에서 개발용 명령으로 결정됐다. NPC의 사건 버전과 저장 형식 호환성은 #92에서 별도로 검증한다. [2차 개정](https://github.com/Agent-Project-2/agent-proj/commit/d86854c136a6bbbc33b1325773feff4e74c662db)
- 저장소 품질 검사, Ruff 검사·포맷 검사, `git diff --check`와 제안 메타데이터 검사를 실행했다. 초기 실행에서 패키지와 Git 원격 조회의 프록시 경로를 복구했고, 병렬 전체 회귀에서 발생한 stdio 제한 시간은 단독 실행으로 재확인했다. 초기 Skills 회귀는 기존 저장 이벤트 형식도 읽도록 수정하고 새 호스트 입력에 공개 범위 검사를 적용했다.

## 공식 진술과 NPC 표현

[#76 최종 합의](https://github.com/Agent-Project-2/agent-proj/issues/76#issuecomment-7484105190)에 따라
서버는 현재 NPC가 공개할 수 있는 후보를 기존 `InterviewContext` 또는 `NpcContext`의 선택 목록
`statementCandidates`로 전달한다. 후보에는 `canonicalText`와 공개 가능한 `basisRefs`를 담는다.
두 문맥에 함께 공급할 때는 동일한 투영을 전달한다. 목록이 없으면 공식 진술을 제안할 수 없다.

면담에서는 `InterviewResponse.statementCandidateId`를 같은 턴의 승인 요청으로 보낸다.
면담 외에는 기존 `publish_statement` 또는 `correct_statement`를 사용한다.
공식 진술 표현 `utterance`는 1~500자이며 확인할 수 없으면 필드를 생략한다.
일반 답변과 장애 대체 응답에는 기존 `utterance`가 필요하다.
서버는 후보와 실행 조건을 재검증한다. 승인하면 후보의 기준 문구를 `StatementRecord.text`에 담고
검증된 표현이 있는 경우에만 `StatementRecord.utterance`를 담는다. 승인된 진술의 표시 문구는
`utterance`가 없으면 `text`를 사용한다. 거절된 제안에는 공식 기록이나 `testimony` 표시가 생기지 않는다.
거절 시 보낼 대사도 생략된 경우에는 서버가 공개할 수 있는 안내를 사용한다.

정정은 이전 기록을 보존하고 `correctsStatementId`로 연결한다. 판정은 사슬의 마지막 승인 기록만
집계하며 수첩과 판정·엔딩의 진술 근거에는 기준 문구를 사용한다.
[독립 계약 예시](examples/official-statements.json)는 CASE 01 후보 결정을 반영하지 않는다.
