# 이슈 #5 공통 계약 초안

공통 계약의 입력·출력과 A의 검증용 Mock을 정의한다. CASE 01의 사건 값은 [#3 인계 자료](../../../docs/game-design/cases/case-01/contract-handoff.md), B의 공개 화면·행동과 면담 입력은 [게임 측 계약](../game/README.md)에 있다. 이 초안의 초기 입력은 [PR #36 공통 예시](https://github.com/Agent-Project-2/agent-proj/tree/a23b874ce22ede51a843b4e48dc2f06ab198cf41/shared/contracts)에서 가져왔다.

| 경로                                           | 내용                                                               |
| ---------------------------------------------- | ------------------------------------------------------------------ |
| [core.schema.json](schemas/core.schema.json)   | ID, 출처 참조, 공개 범위, 시간, 공통 오류                          |
| [game.schema.json](schemas/game.schema.json)   | 공개 세션, 플레이어 행동, 서버 이벤트, 추리와 엔딩                 |
| [agent.schema.json](schemas/agent.schema.json) | B의 면담 입력, A의 판단 문맥·기억·관계, Skills의 입출력, 응답 제안 |
| [mcp.schema.json](schemas/mcp.schema.json)     | 도구별 입력·결과와 승인 결과 조회                                  |
| [examples](examples/)                          | 해원→선우 승인 전달, 네 엔딩, 미획득 근거 제출 거절                |

Draft 2020-12 검증 시 네 스키마를 각 `$id`로 로컬 등록하고 `#/$defs/<이름>`으로 사용할 형식을 선택한다. ID는 대소문자를 구별한다. `contractVersion`은 공통 형식, `caseVersion`은 불변 사건 버전, `stateVersion`은 세션 상태의 비교 기준이다. 기존 목업의 공개 상태와 면담 입력은 버전 필드 없이도 받는다. 초기 상태는 `case-01`, `square`, `gameMinute: 840`, 초기 획득 E01이다.

A 측 CASE 01 예시는 `caseVersion: case-01-draft-2`와 `contractVersion: 1`을 사용한다. 게임 측 CASE 01 예시와 실행 데이터의 동기화는 #79에서 진행한다.

## 게임과 NPC의 소유권

- B 서버는 읽기 전용 사건 원본, 세션·위치·시간·증거 획득·수사 기록·승인 이벤트·판정을 관리한다. `CaseHeader`는 공개 가능한 초기 식별 정보다. 고정 진실·전체 증거·NPC별 비밀을 포함하는 사건 원본은 서버에서 관리한다. 공개 상태는 허용 필드만 직렬화한다.
- A는 세션별 NPC 성격·목표·기억·믿음·방향별 관계를 관리한다. 기억의 원출처와 직전 발신자, 직접 경험 여부 및 수신 이벤트를 보존한다. 다른 방향의 관계는 별도 레코드다. 판단에 쓴 믿음이나 소문은 확정 사실·획득 증거와 별도로 취급한다.
- 증거의 `eventTime`과 `recordedTime`은 사건에서의 시점·작성 시점이고, `acquired.gameMinute`는 수사 시작일 자정부터의 게임 분이다. B 화면의 `eventTime` 문자열을 표시값으로 보존한다. 구조화 구간의 앞뒤 순서는 서버가 확인한다. 이벤트의 `recordedAt`은 UTC 실행 시간이다.
- 수첩은 같은 증거 ID를 한 건으로 관리하고 최초 획득 출처를 보존한다. E03은 출입증과 조사표를 합쳐 같은 ID를 쓴다. 출처를 말한 진술과 E10 실물 획득은 별개 결과다. 정정은 원 진술을 참조한 새 기록으로 남긴다.

## 면담·판단·Skills

- 브라우저의 `GET/POST /api/session`과 `POST /api/actions` 및 `{result, state}`를 유지한다. B가 승인한 면담의 `InterviewContext`는 기존 `sessionId`, `requestId`, `npcId`, 행동, 해당 NPC의 `previousTurns`, 실제 제시한 `presentedEvidence`를 받는다. A의 `NpcContext`는 자기 프로필·기억·믿음·관계와 서버가 허용한 전달 후보를 내부에서 조합한다.
- 검증용 `social-decision` Skill은 `SkillInput`의 세션·NPC·전달 후보·방향 관계·압박·공개 위험을 읽고 `SkillOutput`으로 `share` 또는 `withhold`를 제안한다. 공유 후보는 수신자·출처 ID·허용된 발췌 ID를 함께 지정한다. 보류에는 사유만 들어간다. 호스트가 결과를 다시 검증하고 이미 승인된 후보와 일치할 때만 MCP 요청으로 변환한다.
- `InterviewResponse`는 발화와 그 근거, 전달 결정을 담는다. B가 공개 범위와 상태를 확인한 뒤 공개 진술을 기록한다. Skills는 호스트가 이미 투영한 입력에서 판단하며, 상태 쓰기·권한 확대·최종 판정은 게임 서버의 승인 경계를 거친다. 호출 실패 시 확보한 자료를 안내하는 `fallback`으로 조사 진행을 지원한다. #43 Harness의 실제 로딩은 기존 런타임 근거다.
- B의 목업 응답기는 동기 문자열을 받으므로 어댑터는 A의 `utterance`를 읽을 수 있다. 진술·행동·보류를 소비하는 최종 게임 연동은 구조화 응답을 공동 검토한 뒤 연결한다.

## MCP 도구와 권한

모든 호출은 세션에 귀속된다. 인증된 역할·NPC ID는 서버가 전송 문맥에서 가져온다. 호출 인자의 대상 ID는 그 주체의 조회·행동 범위에서 다시 검증한다. 같은 도구를 HTTP와 MCP에서 제공할 때 동일한 업무 검증을 사용한다.

| 도구                                                     | 주체·입력·결과와 검증                                                                                              |
| -------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------ |
| `get_world_state`                                        | 조사관 또는 NPC. 세션의 역할별 장소·시간·관찰 가능한 NPC만 조회                                                    |
| `get_accessible_evidence`                                | 조사관 또는 NPC. 현재 확보했거나 공유가 승인된 자료만 조회. 단건 비가시 참조는 `EVIDENCE_NOT_ACQUIRED`             |
| `get_investigation_records` / `add_investigation_record` | 조사관. 공개 수첩을 조회하고 소유한 근거로 추론·연결·모순 기록을 추가                                              |
| `present_evidence`                                       | B의 조사관 예시. 현재 세션·장소·대상 및 증거 획득 검증                                                             |
| `get_npc_memory` / `get_relationship`                    | NPC. 자신의 허용된 기억과 자신의 방향에서 본 관계만 조회                                                           |
| `send_message`                                           | NPC. 승인 후보의 수신자·출처·발췌와 원인 이벤트를 제시. 서버가 현재 공유·수신 권한을 재검증하고 승인 이벤트를 반환 |
| `request_npc_action`                                     | NPC. 이동·면담·자료 제공·증언 또는 정정 후보를 요청. 서버가 장소·도달 가능성, 발언/증거 참조와 공개 범위를 검증    |
| `get_action_result`                                      | 요청의 인증된 주체. 전송 후 적용이 불명일 때 원 요청의 결과를 조회                                                 |

`Call`과 `Result`는 이름을 포함한 내부 검증 형식이다. MCP 전송 시 입력은 `tools/call`의 이름·인자에 매핑하고 결과 값은 `structuredContent`에 싣는다. RPC ID는 응답을 짝짓는 용도다. 업무 거절은 `isError: true`와 공개 가능한 오류 또는 거절 결과로, 잘못된 RPC 봉투·전송 장애는 프로토콜 계층으로 처리한다. `SESSION_MISMATCH`는 요청과 현재 인증 세션 불일치, `FORBIDDEN`은 권한 거절, `NOT_HERE`는 위치 조건, `UNAVAILABLE`은 조사 대상 잠금, `REQUEST_CONFLICT`는 ID 재사용 충돌, `STALE_STATE`는 현재 상태 전제 불일치를 나타낸다. 존재하지 않는 증거와 볼 수 없는 증거는 같은 업무 코드로 처리한다.

## 상태 변경과 중복 처리

1. 게임 서버는 인증된 `(sessionId, actorId, requestId)`와 정규화한 요청을 비교한다. 같은 키·요청은 기존 승인 또는 규칙상 거절을 반환한다. 같은 키의 다른 입력은 충돌이다. 이미 승인된 재전송에는 원래 이벤트 ID와 `replayed: true`를 사용한다.
2. 승인된 변경과 이벤트, 요청 결과를 한 트랜잭션으로 기록한다. 모델이나 Skill이 끝난 뒤에는 세션 버전·위치·권한 등 관련 전제부터 재검증한다. 서버 이벤트는 세션 내 순번과 원인 이벤트를 남긴다. 브라우저의 공개 요약에는 세션 내부의 비공개 이벤트를 포함하지 않는다.
3. A는 신뢰된 서버가 승인한 `information_shared`만 수신 기억에 반영한다. 동일 수신자의 이벤트 재전달과 같은 `(수신자, 원출처, 발췌 ID)`의 재전파를 방지한다. 서로 다른 발췌는 별도로 취급한다. 순번을 기반으로 복원할 때 적용과 처리 위치를 함께 저장하는 구현은 #9·#14 연동 범위다.
4. 전송 전 실패는 `not_sent`, 쓰기 전송 후 적용 여부가 확인되지 않은 상태는 `unknown`이다. 같은 요청 ID로 결과를 조회하면 서버는 `found`와 기존 결과, `pending` 또는 `unconfirmed`를 반환할 수 있다. `not_applied`는 이전 시도가 더 이상 적용될 수 없음을 서버가 확인했을 때 사용한다. 그 전에는 새 ID로 쓰기를 반복하지 않는다. 새 조사에는 새 세션 ID를 사용해 이전 세션의 지연 응답을 차단한다.

## 최종 추리와 엔딩

`submit_deduction.claims`는 주장 종류·선택 값과 근거 참조를 연결한다. 서버는 주장 종류별 중복, 획득·공개 범위, 실제 입증 범위를 검사한다. 제출 불가 근거는 승인 전에 거절한다. 유효한 제출은 `true`·`normal`·`bad`·`incomplete` 중 하나로 판정하고 확인 가능한 입증 상태만 응답한다. 공식 기록과 승인된 증언 경로는 같은 사건 기준으로 채점한다. #39는 판정 ID와 NPC가 아는 자료로 마지막 반응을 만들며, 실패 시 같은 판정 ID의 기본 대사를 표시한다.

## 공동 검토 항목

- B의 현재 `case-01.json` 9종과 main의 E01~E16 간 차이는 #6·#7·#24에서 연결한다. 특히 E03 보호 요청, E05 체류 구간, E11 공식 전사, E09 보호 자료 범위를 확인한다. 근거와 판정의 실제 규칙은 #3·#15에서 확인한다.
- Mock의 0~100 척도와 신뢰·압박·위험 기준값은 시나리오 검증 값이다. 운영 값, 발췌 ID 발급과 명시적 공유 동의, NPC 내 응답 형식은 공동 검토가 필요하다.
- B의 HTTP과 이벤트 초안은 초기에는 버전·구조화 시각이 없는 예시도 허용한다. 운영 필수 버전, 서버 내부 순번과 브라우저 공개 이벤트의 전환 및 결과 조회 전송 방식은 공동 검토 항목이다. 신규 Skills 이슈와 일정은 이 계약 초안의 결정 범위 밖이다.
- B가 TodoList 1-19에서 대조한 게임 서버와 이 계약의 차이(오류 코드 의미, 중복 처리 키의 행동 주체, 응답기 호출과 재검증, 미구현 도구·이벤트 형식 등)는 [서버·계약 차이 정리](../game/server-contract-gaps.md)에 있다. 위 첫 항목의 증거 9종 기준도 이 문서 3절에서 현재 상태와 비교했다.
- [A 측 세부 규격 제안](../agent/spec-proposals.md)은 B의 서버 제안에 대한 답변과 에이전트 규격을 담는다. 공동 채택과 양측 Mock 검증은 별도다.

## Mock 검증

저장소 루트에서 #43의 잠금 환경을 사용한다. `jsonschema`와 `referencing`은 기존 MCP 잠금 의존성으로 제공된다.

```sh
export UV_PROJECT_ENVIRONMENT=/tmp/agent-proj-contract-venv
uv sync --project agent --locked
uv run --project agent --locked python -m pytest agent/tests/test_npc_contract_mock.py
```

이 Mock은 승인 이벤트를 받기 전과 받은 뒤의 기억, 권한 거절, 중복 방지 및 실패 대체 응답을 검증한다. 실제 게임의 저장·판정, MCP 전송 및 모델·Skills 연동은 각 후속 이슈에서 검증한다.
