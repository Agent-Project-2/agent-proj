# 게임 구현·화면·시연 절차와 검증 근거 (B, #86)

B(윤청우) 작성. B가 실제로 구현한 게임 서버·화면·아트와 시연 절차, 각각의 검증 근거를 관련 PR·이슈와 연결해 모았다. [#21](https://github.com/Agent-Project-2/agent-proj/issues/21)의 최종 README·발표 자료와 공동 시연에서 이 문서를 출처로 쓴다. A의 에이전트·NPC 구현과 공동 결정은 B 기여로 적지 않고, 확인하지 않은 결과는 완료로 적지 않는다.

기준 커밋: main `5c805d0`(2026-12-14, #155·#161·#162 병합 뒤). 서버·화면·브라우저·MCP 검증 수치는 이 커밋에서 다시 실행한 값이다. 재접속·새 체크아웃 재현은 `c2ffa63`에서 실행했다([최종 검증 B 측 기록](final-verification-b.md)).

## 1. 구현 범위

### 게임 서버 (`game/server`, Python 3.12·FastAPI·SQLite)

| 영역                | 구현 내용                                                                                                                                                                                             | 주요 PR                                                                                                                                                                                                                                                                                                                                                                                             |
| ------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 세션·시간·이동      | 세션 생성·초기화, SQLite 저장·복원, 장소 5곳 이동과 행동별 시간 경과, 주민 4명의 규칙 기반 일정 이동(LLM 호출 없음), 새 세션을 비활성 저장 후 NPC 초기화 확인을 거쳐 활성화                           | [#53](https://github.com/Agent-Project-2/agent-proj/pull/53) · [#105](https://github.com/Agent-Project-2/agent-proj/pull/105)                                                                                                                                                                                                                                                                       |
| 행동 검증·중복 처리 | 행동 주체별 `(sessionId, actorId, requestId)` 중복 판별, `REQUEST_CONFLICT`·`STALE_STATE`, 오류 판정 순서, 적용 전 실패 `not_sent` 표시, 저장본 형식 2와 구 버전 거부                                 | [#69](https://github.com/Agent-Project-2/agent-proj/pull/69) · [#101](https://github.com/Agent-Project-2/agent-proj/pull/101)                                                                                                                                                                                                                                                                       |
| 서버 이벤트         | 순번·무작위 `eventId`·원인 이벤트·UTC 시각을 가진 `GameEvent` 기록, 열람 권한별 공개 범위, 커서 조회                                                                                                  | [#104](https://github.com/Agent-Project-2/agent-proj/pull/104)                                                                                                                                                                                                                                                                                                                                      |
| 현장 조사·증거      | 조사 대상 19건, 공식 경로(현장·기록관)로 E02~E12·E15 획득, 선행 증거 기반 해금(모두 필요·대체 조건), 증거 시각 구조화(`TimePoint`)                                                                    | [#57](https://github.com/Agent-Project-2/agent-proj/pull/57) · [#69](https://github.com/Agent-Project-2/agent-proj/pull/69) · [#137](https://github.com/Agent-Project-2/agent-proj/pull/137)                                                                                                                                                                                                        |
| 면담·공식 진술      | 구조화 면담 응답 수용(`dialogue`·`testimony`·`notice`), 응답기를 쓰기 잠금 밖에서 최대 5초 대기 후 적용 전 재검증, 공식 진술 승인·정정                                                                | [#121](https://github.com/Agent-Project-2/agent-proj/pull/121) · [#133](https://github.com/Agent-Project-2/agent-proj/pull/133) · [#145](https://github.com/Agent-Project-2/agent-proj/pull/145)                                                                                                                                                                                                    |
| NPC 행동 요청       | NPC 이동, 만남 요청, 자발적 자료 제공(E08·E15, 개인 자료 E13·E14·E16, E09 발췌별), 사건 발췌로 NPC 간 전달 후보 공급과 전달 승인 이벤트                                                               | [#122](https://github.com/Agent-Project-2/agent-proj/pull/122) · [#135](https://github.com/Agent-Project-2/agent-proj/pull/135) · [#139](https://github.com/Agent-Project-2/agent-proj/pull/139) · [#150](https://github.com/Agent-Project-2/agent-proj/pull/150) · [#152](https://github.com/Agent-Project-2/agent-proj/pull/152) · [#155](https://github.com/Agent-Project-2/agent-proj/pull/155) |
| 게임 MCP 서버       | 공식 MCP SDK stdio 서버, 토큰 기반 주체·세션 grant, 게임 도구(세계 상태·증거·수첩·증거 제시·결과 조회 `get_action_result`), NPC 도구 등록 경계, 결과 봉투 `contractVersion`                           | [#68](https://github.com/Agent-Project-2/agent-proj/pull/68) · [#103](https://github.com/Agent-Project-2/agent-proj/pull/103) · [#123](https://github.com/Agent-Project-2/agent-proj/pull/123) · [#138](https://github.com/Agent-Project-2/agent-proj/pull/138)                                                                                                                                     |
| 수첩·판정·엔딩      | 수첩 연결·모순·추론 기록과 근거 소유 검증, 최종 추리 채점과 기본 엔딩 4종, 공식 진술 조합 채점, E09 발췌 단위 채점, 확정 판정 뒤 주민 마지막 대사 요청·기본 대사 대체, 반응기에 승인된 공식 진술 전달 | [#65](https://github.com/Agent-Project-2/agent-proj/pull/65) · [#115](https://github.com/Agent-Project-2/agent-proj/pull/115) · [#134](https://github.com/Agent-Project-2/agent-proj/pull/134) · [#148](https://github.com/Agent-Project-2/agent-proj/pull/148) · [#149](https://github.com/Agent-Project-2/agent-proj/pull/149)                                                                    |
| 계약·예시           | 게임 측 세션·행동·도구 계약 예시, 서버·계약 차이 정리, 세부 규격 제안, CASE 01 이름·ID·사건 버전 동기화                                                                                               | [#54](https://github.com/Agent-Project-2/agent-proj/pull/54) · [#56](https://github.com/Agent-Project-2/agent-proj/pull/56) · [#61](https://github.com/Agent-Project-2/agent-proj/pull/61) · [#110](https://github.com/Agent-Project-2/agent-proj/pull/110)                                                                                                                                         |

### 화면 (`game/client`, 빌드 없는 ES 모듈·서버 정적 제공)

| 화면           | 구현 내용                                                                                                                    | 주요 PR                                                                                                                                                                                        |
| -------------- | ---------------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 시작·새 조사   | 사건 소개, 수사 시작·이어가기·새 조사(확인 창)                                                                               | [#59](https://github.com/Agent-Project-2/agent-proj/pull/59) · [#162](https://github.com/Agent-Project-2/agent-proj/pull/162)                                                                  |
| 마을 지도      | 장소 5곳 핀과 외관 그림, 주민 4명의 위치·활동, 게임 시각, 플레이어 행동 없이 바뀐 주민 위치 반영                             | [#71](https://github.com/Agent-Project-2/agent-proj/pull/71) · [#120](https://github.com/Agent-Project-2/agent-proj/pull/120) · [#146](https://github.com/Agent-Project-2/agent-proj/pull/146) |
| 현장 조사      | 장소 배경과 단서 레이어, 조사 대상 선택·증거 상세·해금 안내, 가장자리 스크롤, 주민 그림 그리기 순서                          | [#67](https://github.com/Agent-Project-2/agent-proj/pull/67) · [#71](https://github.com/Agent-Project-2/agent-proj/pull/71) · [#154](https://github.com/Agent-Project-2/agent-proj/pull/154)   |
| 면담           | 초상화, 질문·설득·약속·증거 제시, 대화 기록, 응답 대기·실패·미확정 요청 표시, 공식 진술 표시, 수첩 공개 기록에서 근거 고르기 | [#70](https://github.com/Agent-Project-2/agent-proj/pull/70) · [#125](https://github.com/Agent-Project-2/agent-proj/pull/125) · [#133](https://github.com/Agent-Project-2/agent-proj/pull/133) |
| 수첩           | 증거·진술과 출처, 연결·모순 기록, 타임라인, 조사로 확인한 인물 관계 탭                                                       | [#65](https://github.com/Agent-Project-2/agent-proj/pull/65) · [#153](https://github.com/Agent-Project-2/agent-proj/pull/153)                                                                  |
| 최종 보고·엔딩 | 주장별 근거 선택과 제출, 판정 결과 화면, 주민 마지막 대사(대기·실패·기본 대사)와 종료 안내                                   | [#65](https://github.com/Agent-Project-2/agent-proj/pull/65) · [#115](https://github.com/Agent-Project-2/agent-proj/pull/115)                                                                  |

### 아트 (`game/art`, `game/client/assets/case-01`)

- 장소 5곳의 실내 배경·외관·단서 레이어: [#50](https://github.com/Agent-Project-2/agent-proj/pull/50)·[#71](https://github.com/Agent-Project-2/agent-proj/pull/71)
- 주민 4명의 초상화와 4방향 서 있는 그림: [#66](https://github.com/Agent-Project-2/agent-proj/pull/66)·[#120](https://github.com/Agent-Project-2/agent-proj/pull/120)
- 제작 방식: PixelLab MCP로 후보를 만들고 B가 화풍·후보를 고른 뒤 Python 보정과 일부 직접 편집을 했다. 그림을 불러오지 못하면 기존 도형 표시로 돌아간다.

## 2. 시연 절차

### 실행

두 가지 방법이 있다. 시연에서는 A의 제품 조립을 쓰는 방법 2를 기본으로 한다.

1. 게임만(Mock 면담): README §5.4의 `GAME_MOCK_RESPONDER=1 ... python -m app.main` 후 `http://127.0.0.1:8000/`. 면담 답변 앞에 `[Mock 응답]`이 붙는다.
2. A 제품 조립과 함께: [#16 제품 NPC 실행](npc-product-runtime.md)의 `agent/.venv/bin/python -m agent.app.play --game-db ... --npc-db ...` 후 `http://127.0.0.1:3000/`. 키 없이 실행하면 모델 요청을 하지 않는다. 고정 모델로 같은 흐름을 재현하려면 `scripts/serve_play_b.py`를 쓴다([브라우저 플레이 검증](play-flow-verification-b.md)).

### 화면 순서와 두 수사 경로

공통 시작: 시작 화면 → 수사 시작 → 마을 지도 → 구 사무소 현장 조사(사건 보고서·출입증·신분 서류·봉투) → 기록관 조회(통화 회신철 등).

| 단계      | 신뢰 경로(증언 중심)                                                                                                        | 압박 경로(물증·기록 중심)               |
| --------- | --------------------------------------------------------------------------------------------------------------------------- | --------------------------------------- |
| 조사      | 녹음기(E11) 없이 진행                                                                                                       | 구 사무소에서 녹음 테이프(E11)까지 확보 |
| 면담      | 해원에게 질문 → 설득 → 공식 진술 기록, 자료를 맡겨 달라는 설득에 해원이 E08을 자발적으로 제공, 태석·선우 설득으로 공식 진술 | 해원에게 E11 녹취를 제시                |
| 수첩      | 증거 상세에 "윤해원의 자발적 제공" 표시, 공식 진술 3건이 근거로 선택 가능                                                   | 증거·출처와 연결·모순 기록              |
| 최종 보고 | 공식 진술 + E10·E12·E05 등으로 True 엔딩                                                                                    | E11·E12·E05 등 물증으로 True 엔딩       |
| 엔딩      | 면담한 주민 3명의 마지막 대사                                                                                               | 면담한 해원 1명의 마지막 대사           |

두 경로 모두 같은 사건 진실과 같은 True 판정에 도달하고, 근거와 확보 경로가 다르다. 엔딩은 서버 판정 규칙(`game/server/app/game/deduction.py`)대로 정해진다. 범인으로 사건 데이터에 지정된 특정 오답(`badCulprit`)을 고르면 Bad다. 그 밖에는 현재 사건 주장(`currentClaims`)을 모두 입증하면 Normal, 과거 사건 주장까지 모두 입증하면 True, 현재 사건 주장을 하나라도 입증하지 못하면 Incomplete다. 따라서 지정된 오답이 아닌 다른 범인을 고르거나 범인만 맞히고 근거가 부족한 제출은 Bad가 아니라 Incomplete다.

## 3. 검증 근거

| 검증                          | 방법                                                            | 결과(`5c805d0`)          | 기록                                                          |
| ----------------------------- | --------------------------------------------------------------- | ------------------------ | ------------------------------------------------------------- |
| 서버 단위·회귀                | `pytest`(game/server)                                           | 489건 통과               | 테스트 파일 22개                                              |
| 화면 함수                     | `npm --prefix game/client test`                                 | 52건 통과                | `game/client/tests`                                           |
| 브라우저 플레이(두 경로·엔딩) | `scripts/check-play-flow-b.mjs`(A 제품 조립·고정 모델·Chromium) | 14건 통과, 콘솔 오류 0   | [브라우저 플레이 검증](play-flow-verification-b.md)           |
| 실제 MCP 전후 상태·거부·중복  | `scripts/check_mcp_joint_b.py`(공식 MCP SDK·실제 SQLite)        | 18건 통과                | [#14 B 확인 기록](mcp-joint-verification-b.md)                |
| 재접속·저장본 재개            | `scripts/check_npc_restart.py`                                  | 통과                     | [최종 검증 B 측 기록](final-verification-b.md)                |
| 계약 호환성                   | B 예시 재생, A 예시 대조(`test_agent_examples.py`)              | 통과, 형식 차이 4건 기록 | [#80 B 측 확인 기록](contract-compat-verification-b.md)(#161) |
| 새 체크아웃 재현              | A의 README·#16 절차를 깨끗한 체크아웃에서 따라 실행             | 통과, 린트 문제 1건 수정 | [최종 검증 B 측 기록](final-verification-b.md)(#162)          |

## 4. 확인하지 않은 것

- **실제 외부 LLM 응답**: 모든 제품 런타임 시연 근거는 고정 모델 결과다. 실제 모델의 답변 품질·협력 확률·호출 수·지연·비용은 A의 #16·#19(4-7) 범위이며, 시연 전 별도 승인 후 확인한다.
- **주민 간 연쇄 시연**: 플레이어 행동 → 첫 주민 판단 → 전달 → 다음 주민 행동의 연쇄는 서버·MCP 단위로 확인했지만(`check_npc_tools_bridge.py`), 화면 시연 흐름에서는 강제하지 않았다(#17 4-1).
- **기기 범위**: PC Chromium(1280×900)에서 확인했다. 실제 휴대폰·Safari·Firefox는 확인하지 않았다.
- **만남 요청의 화면 시연**: `request_meeting`은 [PR #155](https://github.com/Agent-Project-2/agent-proj/pull/155)로 서버 검증·실행이 병합됐지만, 실제 A 런타임이 요청을 받아 수락·이동하는 흐름은 브라우저 시연에서 확인하지 않았다.
