# #80 양측 계약 호환성: B 측 확인 기록

B(윤청우) 작성. [#80](https://github.com/Agent-Project-2/agent-proj/issues/80)의 "B(윤청우) — 게임 서버·화면 계약 측 호환성 검증" 다섯 항목을 현재 main에서 확인한 결과다. 공동 교차 검증과 #5 계약 확정은 A 측 확인 결과와 대조해 함께 판단한다. 이 기록만으로 #80·#5를 완료로 처리하지 않는다.

## 기준과 실행

- 기준 커밋: main `c2ffa63`(2026-12-13). `caseId: case-01`, `caseVersion: case-01-draft-2`, `contractVersion: 1`.
- 환경: Python 3.12(uv 잠금 환경), Node.js 22.23(저장소 기준 24와 다름. 화면 테스트와 검사는 통과). 외부 모델 호출 0회.

```sh
export GAME_VENV="$(pwd -P).game-venv"
UV_PROJECT_ENVIRONMENT="$GAME_VENV" uv sync --project game/server --locked
UV_PROJECT_ENVIRONMENT="$GAME_VENV" uv run --directory game/server --locked python -m pytest -q
npm --prefix game/client test
```

새 검사 `game/server/tests/test_agent_examples.py`는 A의 예시 중 B 쪽 검사가 아직 읽지 않던 네 파일(`case-01-npc.json`·`host-protocol.json`·`official-statements.json`·`session-initialization.json`)을 실제 서버 동작과 맞춰 본다. A 예시 파일은 고치지 않았다.

## 결과 (게임 서버 484건, 화면 51건 통과)

| #80 B 항목                             | 확인한 내용                                                                                                                                                                                                                                                                                                                                                                                           | 근거                                                                                  | 결과 |
| -------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------- | ---- |
| ID·버전·참조 무결성                    | A 예시의 `caseId`·`caseVersion`이 서버 사건 데이터와 같고, 버전 불일치 예시는 현재 버전과 다르다. A 예시의 NPC 4명(`haewon`·`seonwoo`·`taeseok`·`yeojin`)·관계·전달 후보가 사건 주민과 같고, 주민마다 화면 초상화·지도 그림 파일이 있다. B 예시는 서버 출력과 그대로 비교한다                                                                                                                         | `test_agent_examples.py` 사건·NPC 2건, `test_contract_examples.py`                    | 통과 |
| A 요청·응답·이벤트 예시와 B 계약 대조  | 정상: A의 면담 문맥 필드가 서버가 넘기는 문맥과 같다(서버는 #129 이후 `statementCandidates`를 더 넘긴다). A의 `expectedShare` 후보가 서버의 사건 발췌 공급에 있고 승인된다. 승인 이벤트 `payload`가 A 예시와 같다. 이벤트·공개 요약·빈 커서 페이지 필드가 같다. 실패·거절: A 예시의 오류 코드가 모두 서버 코드다. 중복: 같은 전달 재전송은 `replayed`. 결과 조회: 서버는 `found`·`unconfirmed`를 낸다 | `test_agent_examples.py` 면담·전달·호스트 프로토콜 5건                                | 통과 |
| 공개 범위·E09·공식 진술                | 서버 전용 진실과 공개 상태 분리, E09 발췌별 공개·판정, 공식 진술 승인·거부·정정. A의 진술 행동(`publish_statement`·`correct_statement`) 형식이 서버 NPC 행동과 같고, 서버의 공식 진술 기록 필드가 A의 `approvedRecord`와 같으며 정정 기록이 원 진술을 가리킨다                                                                                                                                        | `test_agent_examples.py` 진술 1건, `test_statements.py`, `test_investigation.py`(E09) | 통과 |
| 저장·복원·구 버전 거부, 판정·엔딩 응답 | 형식 1·다른 사건 버전 저장본은 복원하지 않고 새 세션을 시작하며 원본 행을 지우지 않는다(#76). A `deduction.json`의 네 엔딩·미획득 근거 거절과 서버 판정이 같다. 과거 #92 적용 시 실패했던 `test_contract_examples_match_server_verdict`의 `r-verdict-true`·`r-verdict-normal`·`r-verdict-bad` 3건도 통과한다                                                                                          | `test_api.py`, `test_contract_gaps.py`, `test_deduction.py`                           | 통과 |
| 회귀·교차 검증 결과와 예시 사용 범위   | 아래 "예시 사용 범위"와 "차이" 절                                                                                                                                                                                                                                                                                                                                                                     | 이 문서                                                                               | 기록 |

### 예시 사용 범위

| 예시                                                                 | 작성 | B 쪽 사용처                                                                         |
| -------------------------------------------------------------------- | ---- | ----------------------------------------------------------------------------------- |
| `shared/contracts/game/examples/*.json`                              | B    | 서버 회귀(`test_contract_examples.py`), 화면 상태 형식(#8·#13·#24)                  |
| `shared/contracts/npc/examples/deduction.json`·`e09-disclosure.json` | A    | 판정·E09 회귀(`test_deduction.py`·`test_investigation.py`), 최종 보고 화면(#13·#15) |
| `case-01-npc.json`·`host-protocol.json`                              | A    | 면담 문맥·NPC 전달·이벤트 커서 대조(`test_agent_examples.py`)                       |
| `official-statements.json`·`session-initialization.json`             | A    | 진술 행동·기록 형식, 사건 버전 대조(`test_agent_examples.py`)                       |

## 차이와 공동 확인이 필요한 항목

계약 위반은 찾지 못했다. 아래는 형식이 일부만 겹치는 곳이며, 어느 쪽을 맞출지는 A와 정한다.

1. **`case-01-npc.json`의 `approvedEvent`는 봉투 수준이다.** `SharedInformationEvent`로는 유효하지만, #78 확정 `GameEvent`의 필수 필드(`actorId`·`locationId`·`visibility`·`summary`)가 없고 `eventId`(`ev-share-e04`)가 서버 형식(`ev-` + 16진수 12자)이 아니다. 서버가 실제로 내는 이벤트는 이 필드를 모두 갖는다. A 런타임이 실제 서버 이벤트를 소비하는 경로는 A의 PR #132·#142와 B의 [#14 확인 기록](mcp-joint-verification-b.md)에서 통과했으므로 진행에는 지장이 없다. 예시를 `GameEvent`로 올릴지는 A 문서라 제안만 한다.
2. **결과 조회 상태 `pending`·`not_applied`는 서버가 내지 않는다.** 서버는 같은 SQLite에서 원 요청을 찾으면 `found`, 못 찾으면 `unconfirmed`를 낸다([서버·계약 차이](../shared/contracts/game/server-contract-gaps.md) 2-3). 두 값은 계약에 남겨 A 클라이언트가 처리한다.
3. **면담 문맥 예시의 증거 본문은 설명용이다.** `presentedEvidence`의 제목·출처·본문이 사건 데이터(`case-01.json`)의 E04와 다르다. 필드는 같아 형식 비교만 한다.
4. **NPC의 `get_accessible_evidence`는 아직 빈 배열이다**(서버·계약 차이 2-4). 자발적 제공·전달 승인 뒤 NPC가 볼 수 있는 자료의 범위는 정하지 않았다. 지금 A 런타임은 이 도구 대신 서버가 공급하는 발췌·제공 후보를 쓴다.

## 최종 대조 (12/14, main `2b3398e`)

A의 [#80 검증 댓글](https://github.com/Agent-Project-2/agent-proj/issues/80)(main `5c805d0`)과 B 결과를 대조했다. 그 사이 병합된 #160·#165·#166·#167이 들어간 main `2b3398e`에서 B 쪽 검사를 다시 실행했다. 모델 키를 지우고 실행했으며 외부 모델 호출은 0회다.

| 검사                                         | A 결과(`5c805d0`) | B 결과(`2b3398e`) |
| -------------------------------------------- | ----------------- | ----------------- |
| 게임 서버 `pytest`(교차 검사 #161 포함)      | 489건 통과        | 489건 통과        |
| 화면 `npm --prefix game/client test`         | 52건 통과         | 52건 통과         |
| 에이전트 `pytest agent/tests`                | 517건 통과        | 517건 통과        |
| 과거 판정 실패 3건(`r-verdict-*`)            | 통과              | 통과              |
| `check_mcp_joint_b.py`(MCP 권한·재생·비노출) | -                 | 18건 통과         |

두 기준 커밋 사이 변경은 문서, A 런타임과 제품 검사 스크립트(#160·#166)이며, 공통 예시(`shared/contracts`)와 게임 서버 계약 코드는 바뀌지 않았다. 양측 결과가 같은 계약·버전(`case-01`·`case-01-draft-2`·`contractVersion: 1`)·예시에서 일치한다.

### 차이 4건의 처리

A 의견과 위 B 기록이 같은 방향이어서 다음과 같이 정리한다. 계약·예시 파일은 바꾸지 않는다.

1. `case-01-npc.json`의 `approvedEvent`는 A의 `SharedInformationEvent` 픽스처로 유지한다. 서버 이벤트 전체 봉투의 기준은 A `host-protocol.json`과 B `npc-share.json`이다.
2. `pending`·`not_applied`는 계약에 남기고 A 클라이언트가 처리한다. B 서버는 `found`·`unconfirmed`만 낸다(서버·계약 차이 2-3).
3. `presentedEvidence`의 E04 본문은 형식 예시로만 쓴다. 실제 값은 B 사건 데이터와 게임 예시를 따른다.
4. NPC `get_accessible_evidence`의 승인 뒤 범위는 #80 범위 밖으로 두고, 기존 서버·계약 차이 2-4와 #14·#16에서 다룬다. #80은 서버가 승인·공급한 발췌의 교차 호환까지 확인했다. 12/14 [#14 A 답변](https://github.com/Agent-Project-2/agent-proj/issues/14#issuecomment-7678453482) 1번 안(제시받은 자료와 자기 보유 자료, E09는 발췌별 권한)을 서버 규칙으로 반영했다. 계약 형식은 같고, 게임 예시 `game-tools.json`의 NPC 조회 예시만 새 규칙의 거절 사례로 바꿨다.

## 남은 공동 항목

- A가 위 대조와 처리 방향을 확인하면 #80 → #5 순서로 종료하고 TodoList 1-20을 갱신한다. 이 기록과 PR 승인만으로 #80·#5를 완료 처리하지 않는다.
