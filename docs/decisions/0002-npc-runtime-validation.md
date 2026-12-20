# ADR 0002 · NPC 런타임 검증 기술 선정

- 상태 초안. #4에서 사용할 검증 조합은 작업 승인으로 확인했다. 게임 공통 계약과 운영 의존성은 팀 공동 검토 대기다.
- 날짜 2026-11-29
- 관련 이슈 [#4 런타임 검증](https://github.com/Agent-Project-2/agent-proj/issues/4) · [#5 공통 계약](https://github.com/Agent-Project-2/agent-proj/issues/5) · [#12 수사 MCP](https://github.com/Agent-Project-2/agent-proj/issues/12) · [#14 NPC 상태 MCP](https://github.com/Agent-Project-2/agent-proj/issues/14) · [#16 NPC 자율 판단](https://github.com/Agent-Project-2/agent-proj/issues/16)

## 배경과 제약

두 NPC가 기억·관계를 바탕으로 정보 전달을 제안하고, 게임 서버가 권한을 검증해 승인한 뒤 수신 NPC의 기억에 반영하는 경로를 검증한다. 개발과 시연은 Free 등급 및 결제 미연결 프로젝트에서 진행한다. 검증용 Python 의존성은 `agent/uv.lock`에 고정한다. 사건 정의, 공개 수사 상태, NPC별 비공개 정보의 접근 범위는 게임의 공통 계약이 정한다. [설치 및 검증 결과](../../agent/runtime_validation/README.md) · [상세 기술 요구사항](../technical-requirements.md)

## 고려한 대안과 차이

| 영역      | 대안과 판단                                                                                                                                                                                                                                                                                                                                                                                 |
| --------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 모델      | Gemini 3.5 Flash-Lite는 현재 프로젝트에서 15 RPM·입력 250,000 TPM·500 RPD를 확인했고 실제 구조화 응답과 도구 호출에 성공했다. Gemini 3.8 Flash는 5 RPM·입력 250,000 TPM·20 RPD로 반복 개발·시연 여유가 작다. Groq `openai/gpt-oss-20b`는 SDK 요청·응답을 Mock HTTP로 검증했고, 실서비스 도구 호출과 지연은 비교하지 않았다. 두 모델은 공급자 또는 모델 변경이 필요할 때 검토할 확장 후보다. |
| MCP       | 함수 직접 호출은 도구 로직을 빠르게 확인할 수 있다. 공식 Python SDK의 stdio 서버와 클라이언트는 프로토콜 협상, 도구 목록 조회, 호출, 도구 오류와 연결 종료를 실제 전송 경로에서 검증할 수 있다.                                                                                                                                                                                             |
| Skills    | 자체 로더는 Harness 의존성을 줄이는 대신 발견·선택·본문 전달·오류 처리를 유지해야 한다. 설치된 Harness는 표준 `SKILL.md`에서 카탈로그를 만들고 모델의 선택으로 본문을 불러오는 흐름을 제공한다.                                                                                                                                                                                             |
| 판단 제출 | 단일 함수 도구 인자와 Pydantic 검증은 Gemini·Groq 어댑터가 같은 판단 모델을 사용하게 한다. 판별 유니온은 분기마다 필수 필드를 표현할 수 있고, 공유·보류 제출 도구를 분리하면 공유 도구의 ID를 직접 필수화할 수 있다. 두 대안은 어댑터별 직렬화, 선택 동작, 테스트를 다시 확인해야 한다.                                                                                                     |

공급자 한도는 계정과 모델에 따라 달라진다. [Gemini 한도](https://aistudio.google.com/docs/rate-limits) · [Groq 한도](https://console.groq.com/docs/rate-limits) · [공식 MCP Python SDK](https://github.com/modelcontextprotocol/python-sdk) · [Agent Skills 명세](https://agentskills.io/specification) · [Harness Skills](https://pydantic.dev/docs/ai/harness/skills/)

## 결정과 선택 이유

- `gemini-3.5-flash-lite`를 #4 검증 및 후속 개발의 주력 후보로 선택한다. 무료 할당량, 실제 API 인증·구조화 응답, 조회·Skill 선택과 승인된 상태 변화가 근거다. 공급자 설정과 어댑터 경계를 유지한다.
- 공식 MCP Python SDK 2.3.0으로 독립 stdio 검증 서버와 클라이언트를 사용한다. `initialize`로 프로토콜 `2025-11-25`를 협상하고 목록 조회, 실제 요청, 서버 권한 검증, 승인 전후 상태를 확인했다. Pydantic AI 2.77.0과 Harness 0.77.0은 표준 Skill의 이름·설명 노출, 모델의 선택, 본문 로딩, 다음 모델 요청의 문맥 반영에 사용한다. `social-decision`은 검증용이며 위험 기준도 픽스처 값이다. [MCP 실행 기록](../../agent/runtime_validation/mcp-stdio-results.json) · [Skills 실행 기록](../../agent/runtime_validation/social-decision-results.json)
- v1의 공유·보류 불리언 조합에서는 모순을 표현할 수 있고 보류에도 대상을 채워야 했다. v2는 `decision: share | withhold`와 `reason`을 공통 필드로 두고, 공유에만 `recipient_id`와 `clue_id`를 요구한다. 두 ID의 허용 조합을 호스트에서 확인한다. 초기 v2 `trust-off`는 HTTP 200과 `STOP` 이후 `missing_share_targets`로 보류됐다. 당시 빠진 필드의 정확한 이름은 기록되지 않았다. 기본 지침에 공유 시 두 ID를 함께 제출하고 보류 시 둘을 생략하도록 명시한 뒤, 같은 입력·초기 상태의 재검증에서 모델이 유효한 공유 제안을 제출했다. 새 진단에는 고정된 누락 필드명과 `omitted`·`null` 상태만 남긴다. [v2 실패 기록](../../agent/runtime_validation/gemini-v2-live-comparison-results.json) · [재검증 기록](../../agent/runtime_validation/gemini-v2-live-trust-off-recheck-results.json)
- 모델은 노출된 조회·Skill 도구와 공유 여부·대상을 선택한다. 호스트는 구조화 출력과 허용 범위를 검사하고 인증된 자격으로 유효한 공유를 요청한다. 서버가 세션·행위자·수신 범위·실행 조건을 검증하고 승인 이벤트를 기록한다. 수신 기억은 그 이벤트에서 반영된다. 사건의 확정 사실은 읽기 전용으로 유지한다.
- 통합 검증 예산은 실행당 HTTP 시도 4회·24,000토큰·활성 구간 30초, 요청당 출력 1,024토큰, 모델 도구 호출 5회다. 내부 추가 모델 호출도 전송 훅에서 계수하고 요청 전 한도와 토큰을 예약한다. SDK·에이전트 자동 재시도와 공급자 자동 전환을 끈다. Free·결제 미연결·잔여 한도는 실행 시 운영자가 확인한다. 로컬 예산은 외부 사용량과 콘솔 반영 지연까지 보장할 수 없다. [예산과 인증 절차](../../agent/runtime_validation/README.md#예상-예산과-승인-후-실행-순서)
- 실패·예산 초과·미확인 응답은 공개 수사 기록을 안내하는 규칙 기반 보류로 처리한다. 비공개 정보 공개, 새로운 증거·기억 생성, 사건 확정 기록 변경은 허용하지 않는다. MCP 전송 전 중단과 전송 뒤 적용 불명을 구분하고, 이미 적용됐을 수 있는 요청은 자동 재전송하지 않는다. [통합 장애 실행 기록](../../agent/runtime_validation/resilience-results.json)

## 영향과 다시 검토할 조건

- 실제 Gemini 기록은 HTTP 15회, 공급자 보고 입력 12,024·출력 549·합계 12,573토큰이다. 공식 표준 텍스트 단가를 적용한 추정은 US$0.0049797이며 실제 청구액은 미조회다. `trust-off` 재검증은 유효 판단까지 2,387 ms, 전체 2,526.20 ms였고 수신 기억이 1개에서 2개로 늘었다. 이는 단일 검증용 사회적 판단의 실측이다. 대화 응답 시간, 지연 분포, Skill의 인과 효과, 압박 및 목표 변경에서의 실모델 적응성은 추가 근거가 필요하다. [누적 실검증 결과](../../agent/runtime_validation/README.md#4-종료-검증-결과) · [Gemini 공식 단가](https://aistudio.google.com/docs/pricing#gemini-3.5-flash-lite)
- 공급자 한도·모델 지원 또는 Harness API가 바뀌거나 동일 필수 ID 누락이 실제 연동에서 재현되면 재검토한다. 추가 제출 방식이나 모델 비교는 실제 게임의 호출·지연·안정성 목표를 기준으로 판단한다. 운영 세션의 영속화, 상태 버전과 권한 재검증, 응답 유실 후 상태 확인, 보류 후 공개 단서로 진행 가능한지는 후속 검증 사항이다.
- #12와 #14는 클라이언트 연결·호출과 권한·오류·중복의 회귀 사례를 참고할 수 있다. 사전 등록 자격, 테스트 NPC 및 단서, 메모리 서버, 임시 공개 규칙은 검증 환경에서 사용한다. 게임용 MCP의 도구명, 요청·응답·오류와 이벤트 형식, 저장 및 접근 범위는 #5 공통 계약과 공동 검토에 따른다. [후속 이슈 계약 대조](../../agent/runtime_validation/README.md#후속-이슈-계약-대조) · [기존 협업 경계](0001-collaboration-boundaries.md)

## 2026-12-20 제출 전 후속 확인

- 독립 검증에서 선정한 Gemini, 공식 MCP SDK 및 Harness 기반 Agent Skills를 실제 게임 런타임에 적용했다. 서버 승인과 NPC 상태 반영의 책임 분리 및 실패 시 안전 대체를 유지했다. [PR #142](https://github.com/Agent-Project-2/agent-proj/pull/142) · [PR #166](https://github.com/Agent-Project-2/agent-proj/pull/166)
- 배포에서는 세션별 40회·서버 전체 200회 호출 상한과 원자적 차감, 면담 기한 공유 및 주민별 엔딩 실패 격리를 적용했다. [PR #184](https://github.com/Agent-Project-2/agent-proj/pull/184) · [PR #201](https://github.com/Agent-Project-2/agent-proj/pull/201) · [PR #208](https://github.com/Agent-Project-2/agent-proj/pull/208)
- 실제 배포와 고정 모델 검증의 범위는 [README](../../README.md) 및 [PR #230](https://github.com/Agent-Project-2/agent-proj/pull/230)에 기록한다. 전체 실모델 경로 비용 비교, 최종 응답 품질 및 면담 경합의 근본 해결은 확인되지 않았다. 초기 독립 검증의 예산과 실측은 당시 조건으로 보존한다.
