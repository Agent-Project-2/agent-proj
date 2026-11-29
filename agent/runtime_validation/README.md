# 이슈 #4 런타임 검증 환경

이 디렉터리는 LLM·MCP·Agent Skills 검증용이다. `agent/pyproject.toml`과 `agent/uv.lock`은 이 실험의 의존성을 관리한다. 실제 게임 의존성과 공통 인터페이스는 팀 검토 후 결정한다.

단계별 결과의 키 등록 상태와 테스트 수는 당시 기준이다. 누적 실호출과 마지막 재검증은 [종료 검증 결과](#4-종료-검증-결과)에 모았다.

## 설치와 실행

Python 3.12, uv, Node.js 24가 필요하다. 저장소 루트에서 같은 셸로 실행한다.

```sh
export UV_PROJECT_ENVIRONMENT="$(pwd -P).runtime-validation-venv"
uv sync --project agent --python 3.12 --locked
uv run --project agent --locked python -m agent.runtime_validation
uv run --project agent --locked python -m pytest agent/tests
```

기존 ESLint가 저장소 내부 가상환경에 포함된 외부 패키지의 JavaScript까지 검사한다. 새 체크아웃에서도 위와 같이 `UV_PROJECT_ENVIRONMENT`를 먼저 설정해 저장소 밖에 가상환경을 만든다. 상위 디렉터리에 쓰기 권한이 없으면 저장소 밖의 다른 쓰기 가능한 절대 경로를 지정한다. 인수 없는 실행은 라이브러리와 설치 버전만 확인한다.

## 1-11 환경변수와 실행

키 없이 `uv run --project agent --locked python -m agent.runtime_validation decide`를 실행하면 `rules` 모드가 단서 공유를 보류한다. `--scenario trust`와 `--scenario pressure`는 같은 가상 NPC 두 명과 단서를 사용하며 신뢰·압박 값만 바꾼다. 두 공급자에는 동일한 시나리오 프롬프트와 Pydantic 판단 스키마를 사용한다. Groq 네이티브 JSON Schema는 생략 가능한 대상 필드를 표현하기 위해 `strict: false`로 요청한다. 두 경로 모두 로컬의 엄격한 Pydantic 검사와 허용 쌍 검사를 통과해야 한다. 판단값은 검증용 제안이다. [Groq 구조화 출력 모드](https://console.groq.com/docs/structured-outputs)

실호출 전 [Google AI Studio 프로젝트](https://aistudio.google.com/projects) 또는 [GroqCloud Billing 설정](https://console.groq.com/settings/billing)에서 키가 속한 프로젝트 또는 조직의 Free 상태와 결제 미연결 여부를 확인한다. 프로그램은 API 키로 결제 설정을 조회할 수 없으므로 운영자가 확인한 경우에만 `RUNTIME_VALIDATION_FREE_TIER_CONFIRMED=1`을 설정한다. 결제 수단 연결이나 플랜 업그레이드 없이 아래 명령을 실행한다.

Gemini를 먼저 검증한다. 개인 터미널의 같은 Bash 세션에서 키를 입력하면 화면이나 셸 히스토리에 값이 남지 않는다. 실행 후 키를 제거한다.

```bash
read -rsp 'Gemini API key ' GEMINI_API_KEY
printf '\n'
export GEMINI_API_KEY
RUNTIME_VALIDATION_PROVIDER=gemini RUNTIME_VALIDATION_MODEL=gemini-3.5-flash-lite \
  RUNTIME_VALIDATION_ALLOW_LIVE=1 RUNTIME_VALIDATION_FREE_TIER_CONFIRMED=1 \
  uv run --project agent --locked python -m agent.runtime_validation decide --scenario trust
unset GEMINI_API_KEY
```

Groq에서도 같은 입력과 스키마로 비교한다.

```bash
read -rsp 'Groq API key ' GROQ_API_KEY
printf '\n'
export GROQ_API_KEY
RUNTIME_VALIDATION_PROVIDER=groq RUNTIME_VALIDATION_MODEL=openai/gpt-oss-20b \
  RUNTIME_VALIDATION_ALLOW_LIVE=1 RUNTIME_VALIDATION_FREE_TIER_CONFIRMED=1 \
  uv run --project agent --locked python -m agent.runtime_validation decide --scenario trust
unset GROQ_API_KEY
```

허용 모델은 Gemini `gemini-3.5-flash-lite`, `gemini-3.1-flash-lite`와 Groq `openai/gpt-oss-20b`, `openai/gpt-oss-120b`다. 첫 번째 모델이 각 공급자의 기본값이다. 실제 실행 전에 [Gemini 모델별 가격표](https://aistudio.google.com/docs/pricing)와 [Groq 무료 한도](https://console.groq.com/docs/rate-limits)에서 선택한 모델의 접근 범위를 확인한다. 키를 파일로 관리할 경우 Git에서 무시하는 로컬 `.env`를 사용하고 `uv run --env-file <경로>`로 명시적으로 전달한다. `.env.example`에는 변수명과 초기값만 있다.

## 호출 예산과 기록

`RUNTIME_VALIDATION_MAX_REQUESTS`와 `RUNTIME_VALIDATION_MAX_TOTAL_TOKENS` 기본값은 실행당 2회와 4,096토큰이다. `RUNTIME_VALIDATION_MAX_OUTPUT_TOKENS` 기본값은 요청당 1,024토큰이고, `RUNTIME_VALIDATION_TIMEOUT_SECONDS` 기본값은 15초다. 전송 직전에 직렬화한 요청의 UTF-8 바이트 수와 여유분, 출력 한도를 합해 토큰을 보수적으로 예약한다. 이는 공급자의 토크나이저로 측정한 값과 다를 수 있다. 응답에서 받은 실제 사용량을 별도로 기록하고 한도를 넘은 판단을 보류한다.

SDK 재시도는 끄며 HTTP 전송 훅에서 실제 전송 시도를 집계한다. 인증·429·타임아웃·스키마·예산 오류는 오류 범주와 공유 보류 결과를 반환한다. 공급자 전환은 실행 설정으로만 한다. 출력 JSON에는 요청 수, 공급자, 모델, 응답 지연, 입력·출력·총 토큰, 오류 유형이 들어간다. 받은 사용량이나 비용 근거가 없으면 `null`로 표시한다. 오류 본문과 모델 원문은 출력에서 제외한다.

## 1-11 실행 결과

| 구분                   | 결과                                                                                                                                    |
| ---------------------- | --------------------------------------------------------------------------------------------------------------------------------------- |
| 설치와 import          | Python 3.12.14에서 잠금 설치와 `uv pip check` 통과. SDK와 Pydantic AI 어댑터 import 확인.                                               |
| Mock HTTP 기능 검증    | `python -m pytest agent/tests` 43개 통과. 두 SDK의 정상·오류 응답, 동일 입력, 모델 설정, 예산 차단, 재시도 차단 및 공유 보류 검증 포함. |
| 키 없는 CLI 실행       | 두 공급자 모두 `missing_api_key`, 전송 0회, 규칙 기반 공유 보류 결과를 반환.                                                            |
| Gemini / Groq 실제 API | 현재 실행 환경에 키가 등록되지 않아 각각 0회 호출. 무료 프로젝트·조직의 결제 상태, 실응답, 토큰, 지연, 비용은 미확인.                   |

## 1-12 실제 stdio MCP 검증

설치 절차를 실행한 셸에서 아래 명령을 실행한다. 실행마다 독립 Python 서버 프로세스가 시작되며 가상 사건 상태도 초기화된다.

```sh
uv run --project agent --locked python -m agent.runtime_validation.mcp_client
uv run --project agent --locked python -m pytest agent/tests/test_mcp_validation.py
```

공식 MCP Python SDK 2.3.0의 `stdio_client`, `ClientSession`, `stdio_server`, `Server`를 사용한다. `initialize`가 실제로 협상한 프로토콜 버전은 `2025-11-25`다. 이어서 `tools/list`로 네 도구를 발견하고 `tools/call`을 26회 전송했다. 표준 출력과 [실행 로그](mcp-stdio-results.json)에는 도구 목록, 호출별 결과, 상태 전후가 들어 있다. 로그에는 테스트용 식별자만 사용하며 실행 때 발급되는 자격값은 기록에서 제외한다.

이 실험의 호스트가 서버 기동 시 임시 자격값과 게임 세션·NPC 권한 범위를 등록한다. 서버는 호출 메타데이터의 자격값을 대조해 행위자를 결정한 다음, 인자로 받은 게임 세션과 대상의 권한을 검증한다. `stdio`의 MCP 연결과 게임 세션 ID는 별도로 관리한다. 두 실험 세션에 같은 NPC 두 명을 배치하고, 서버는 승인된 이벤트 하나에서 수신 기억을 읽어 온다. 동일한 세션·행위자·요청 ID의 동일 요청은 기존 이벤트를 반환하고, 다른 내용으로 재사용하면 충돌을 반환한다.

| 실제 MCP 요청                                                        | 관찰 결과                                                                                                                                                        |
| -------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 신뢰 85·압박 10에서 정보 전달                                        | `applied`, 이벤트 `trust_share_1`. 수신 기억 1개에서 2개로 증가. 추가 기억에 단서 `test_warehouse_log`, 출처 `test_keeper`, 원본 이벤트 `observed_log`가 포함됨. |
| 같은 요청 재처리                                                     | `replayed`, 같은 이벤트 ID 반환. 수신 기억은 2개 유지. 내용이 달라진 재요청은 `request_conflict`.                                                                |
| 신뢰 25·압박 90에서 정보 전달                                        | `disclosure_withheld`. 수신 기억 1개 유지.                                                                                                                       |
| 타 NPC·타 세션 접근, 자격값 누락·위조, 무권한 행동, 비공개 단서 공유 | `memory_forbidden`, `session_forbidden`, `unauthorized`, `share_forbidden`, `clue_forbidden`. 비공개 기억 조회 거부에는 기억 데이터가 포함되지 않음.             |
| 존재하지 않는 NPC, 잘못된 타입·추가 필드                             | `npc_not_found` 또는 `invalid_arguments`.                                                                                                                        |
| 사건 확정 사실 변경 시도                                             | 미등록 변경 도구는 JSON-RPC `-32602`, 전달 요청에 추가한 변경 필드는 `invalid_arguments`. 고정 기록 `test_case_closed_gate`의 시각은 전후 모두 `21:10`.          |

실행 파일 부재는 `mcp_unavailable` / `not_sent`로 기록한다. 연결 종료 후 응답을 확보할 수 없는 경우 `mcp_unavailable` / `unknown`으로 공유 판단을 보류하며 자동 재시도하지 않는다. pytest에서도 실제 자식 프로세스를 종료해 연결 끊김과 대체 동작을 확인하고, 동일 요청을 두 번 동시에 보내 이벤트가 한 번만 적용되는지 검증했다.

이 단계의 MCP 테스트 18개는 실제 `stdio` 통신을 사용했다. 전체 pytest 61개가 통과했다. 1-11의 LLM 기능 검증은 Mock HTTP 결과로 유지되며 실제 API 호출과 무료 플랜·비용 검증은 미완료다.

이 실험의 자격 발급과 상태·중복 기록은 로컬 서버 프로세스 수명에 한정된다. 서버 재시작 이후의 중복 처리, 응답 유실 후 영속 상태의 확인 방법, 운영 권한·도구 등록·오류 계약은 #5·#12·#14 연동 검토에 남긴다. 공유를 보류해도 공개 기록과 단서로 게임 진행이 가능한지는 후속 통합 검증에서 확인한다. 1-11의 15초와 요청당 출력 1,024토큰·실행당 총 4,096토큰은 잠정 검증값이며, 최종 적용 전 시연 장비와 실제 API 실측치로 재평가한다.

## 1-13 Agent Skills 로딩과 적용

```sh
uv run --project agent --locked python -m agent.runtime_validation.skills_validation
uv run --project agent --locked python -m pytest agent/tests/test_skills_validation.py
```

Python 3.12.14에 설치된 `pydantic-ai-slim 2.77.0`, `pydantic-ai-harness 0.77.0`, `PyYAML 6.0.4`로 실행했다. Harness의 `skills` 옵션은 이미 잠겨 있다. 추가 의존성이나 유료 서비스 없이 로컬 `Skills` 기능만 사용한다. Harness 0.x는 API 변경 가능성이 있어 버전 고정을 유지한다. [Harness Skills 문서](https://pydantic.dev/docs/ai/harness/skills/) · [설치 버전과 의존성](https://pypi.org/project/pydantic-ai-harness/0.77.0/)

[social-decision/SKILL.md](skills/social-decision/SKILL.md)는 디렉터리와 일치하는 `name`, 작업과 사용 조건을 설명하는 `description`, Markdown 지침으로 구성한다. Harness는 실행 시작 시 파일을 읽어 카탈로그를 준비한다. 첫 모델 요청에는 이름·설명만 포함되고, 모델이 관련 설명을 선택해 `load_capability`를 호출한 뒤 다음 요청의 지침 문맥에 본문이 포함된다. 로그는 모델이 본 카탈로그, 호출한 도구, Harness 확인 메시지, 요청 문맥에서 읽은 위험 규칙을 순서대로 기록한다. [Agent Skills 표준](https://agentskills.io/specification) · [실행 로그](social-decision-results.json)

자체 로더는 다른 런타임으로 옮길 때 Harness 결합을 줄이는 대안이다. 표준 검증에 공식 참조 검증기를 쓰더라도 메타데이터 탐색, 선택 도구, 지침 삽입, 읽기 오류 처리는 호스트가 구현하고 유지해야 한다. 이번 실험에서는 기존 Harness가 그 경로를 지원해 자체 로더를 추가하지 않았다. 표준은 `name`을 요구하지만 Harness는 생략된 이름을 디렉터리에서 추론할 수 있어, 검증 파일에는 이름을 명시했다. [Agent Skills 표준과 참조 검증기](https://agentskills.io/specification) · [Harness 메타데이터 동작](https://pydantic.dev/docs/ai/harness/skills/)

### 통제 실험

켜짐·꺼짐 쌍마다 새 MCP 서버에서 같은 초기 기억·관계를 조회하고 공개 위험 65를 실험 입력으로 고정했다. 같은 `FunctionModel`, 기본 지침, 출력 스키마를 사용하고 Skill 노출 여부만 바꿨다. 비교 기준은 서버에 행동을 요청하기 전의 제안이다. Skill의 기준 50은 실제로 로딩된 본문에서 읽으며, 기본 기준은 80이다. 1-12의 MCP 권한과 승인 규칙은 그대로 실행한다. [Pydantic AI FunctionModel 테스트 문서](https://pydantic.dev/docs/ai/guides/testing/)

| 시나리오        | Skill 꺼짐                                        | Skill 켜짐                                                    |
| --------------- | ------------------------------------------------- | ------------------------------------------------------------- |
| 신뢰 85·압박 10 | 공유 제안 → 실제 MCP 승인 → 수신 기억 1개에서 2개 | 공개 위험으로 보류 → 행동 요청 생략 → 수신 기억 1개 유지      |
| 신뢰 25·압박 90 | 높은 압박으로 보류 → 수신 기억 1개 유지           | 상세 지침 로딩 후에도 높은 압박으로 보류 → 수신 기억 1개 유지 |

추가 테스트에서 공개 위험이 20이면 Skill이 켜져 있어도 실제 MCP 전달이 승인됐다. 같은 메타데이터·입력에서 테스트용 본문의 기준만 50에서 75로 바꾸면 Mock 판단이 보류에서 공유로 바뀌었다. 설명이 작업과 무관한 Skill은 발견만 하고 선택하지 않았다. 파일 누락, 디렉터리와 다른 이름, 권한 거부 및 I/O 오류 주입에서는 공유 요청을 보내지 않았다. Skill이 꺼져 있거나 사용할 수 없는 경우에도 실제 서버가 비공개 기억 조회와 사건 기록 변경을 거부했고, 사건 기록의 시각은 `21:10`을 유지했다.

Skill 발견·선택 도구 실행·본문 전달은 실제 Harness에서 수행했고, 문맥에 따른 판단은 미리 정한 규칙을 따르는 로컬 `FunctionModel` Mock이 수행했다. NPC 기억·관계 조회와 승인된 전달은 실제 `stdio` MCP 호출이다. 1-13 테스트 12개, 전체 pytest 73개가 통과했다. 실제 LLM 요청은 키 미등록으로 0회다. 모델의 자율적 선택과 판단 품질, 공급자가 로드 후 지침을 받는 방식, 실호출 예산과 비용은 후속 통합 검증 항목이다.

## 1-14 통합 장애 대응

```sh
uv run --project agent --locked python -m agent.runtime_validation.resilience_validation
uv run --project agent --locked python -m pytest agent/tests/test_resilience_validation.py
```

1-11은 키·무료 확인·공급자 응답·구조화 출력·SDK 요청 예산을 검증했다. 1-12는 실제 `stdio` 서버의 접근 권한·도구 인자·연결 장애·요청 중복 처리를 검증했다. 1-13은 실제 Harness에서 Skill 선택·본문 적용과 누락·메타데이터 오류·읽기 실패를 검증했다. 이 단계는 기존 판단과 SDK 어댑터, `CallBudget`, MCP 도구와 Skill 구성을 재사용해 한 실행의 중단 조건과 전후 상태를 확인한다. 기존 실행 화면과 실험용 `social-decision` 기준은 유지한다.

MCP 조회 → Harness 발견·로딩 → 제안 검증 → 실제 MCP 행동 요청을 하나의 기한으로 제한한다. 모델 요청은 공유 예산으로 예약하고, SDK 경로의 실제 전송 시도는 기존 HTTP 훅에서 집계한다. SDK와 Agent의 자동 재시도는 0으로 두었다. Harness `UsageLimits`의 요청 한도는 모델 턴을 제한한다. 공유 예산은 호출 직전 입력 바이트 기반 추정치와 출력 예약량을 누적하므로, Skill 본문이 추가된 요청도 예산을 사용한다. 실제 제공자가 보고한 일부 사용량만 있어도 확인 가능한 하한이 예산을 넘으면 차단한다. 도구 한도는 문맥 조회, `load_capability`, 결과 도구, 행동 요청이 실행 경계에 들어가기 전에 검사한다. 상태 전후 비교를 위한 관찰자 조회와 프로세스 정리는 진단용으로 분리했다.

통합 기본 한도는 검증용 요청 2회, 예약 토큰 16,000, 10초, 도구 5회다. 1-11의 잠정값 15초·실행당 총 4,096토큰·요청당 출력 1,024토큰은 유지한다. 바이트 기반 예약값은 공급자 토크나이저 실측치와 다를 수 있다. **실행 예산만으로 무료 사용을 보장할 수 없다.** 공급자의 실제 Free 플랜, 청구 연결 상태 및 한도를 별도로 확인해야 한다.

| 장애 유형                                                         | 통합 실행 결과                                                                                                                                                                                                       |
| ----------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| API 키 누락, 대체 공급자 무료 확인 누락                           | Skill 로딩 뒤 SDK HTTP 전송 0회. 공유 보류.                                                                                                                                                                          |
| 인증 401, 429, 네트워크 오류, SDK 타임아웃, 공급자 503, 깨진 JSON | 선택한 공급자의 SDK와 HTTP Mock에서 장애별 1회 시도. 재시도나 공급자 자동 전환 없이 보류. 실제 한도 초과와 비용은 미확인.                                                                                            |
| 비정상 구조, 범위 밖 NPC·단서·행동 ID, 잘못된 도구 선택           | 제안 검증 단계에서 차단. 행동 요청 0회.                                                                                                                                                                              |
| 잘못된 MCP 인자                                                   | 실제 `stdio`로 1회 전송, 서버 `invalid_arguments` 거부. 상태 미반영.                                                                                                                                                 |
| MCP 시작 실패·실행 중 종료                                        | 실행 파일 부재와 실제 자식 프로세스 종료에서 행동 미전송. 종료한 서버의 후속 상태는 미확인.                                                                                                                          |
| MCP 응답 유실                                                     | 실제 서버가 반영한 응답 한 건을 수신 경로에서 제거했다. 요청은 1회 전송됐고 실행기는 반영을 `unknown`으로 기록했다. 별도 조회에서 이벤트 1개와 수신 기억 1개에서 2개로 증가한 상태를 확인했다. 요청 재시도는 없었다. |
| Skill 누락·메타데이터 오류·읽기 실패                              | 실제 Harness에서 분류하고 행동 미전송. 읽기 장애는 테스트 워크스페이스에 주입했다.                                                                                                                                   |
| 반복 도구 호출, 실행 예산 초과                                    | 로딩 뒤 추가 요청, 대체 공급자의 HTTP 요청, 반복 도구 호출, 행동 전송을 각각 요청·예약 토큰·도구 한도에서 차단했다. 실행 기한 초과도 행동 미전송으로 끝났다.                                                         |

Gemini와 Groq는 명시적으로 각각 선택하고 실제 SDK 어댑터를 Mock 전송으로 확인했다. 두 경로 모두 같은 MCP 문맥과 제출 스키마를 사용하며 Skill 로딩 뒤 전송된 Mock 요청에서 지침을 확인했다. 통합 시나리오 29개를 기록했고 전체 pytest 101개가 통과했다. 실제 LLM 요청은 0회로, 모델의 자율적 도구 선택과 실제 무료 한도·비용 검증은 미완료다. [통합 실행 로그](resilience-results.json)

대체 응답은 정보 공유를 보류하고 이미 공개된 조사 기록을 확인하도록 안내한다. 비공개 ID나 새 증거·기억을 응답에 추가하지 않는다. 관찰 가능한 실패에서 사건 확정 기록은 그대로였다. 응답 유실 시 확인된 기억 증가는 서버가 승인한 기존 전달에 해당한다. 실제 게임에서 공개 단서로 조사를 이어갈 수 있는지와 운영 환경에서의 영속 상태 확인은 후속 통합 검증 항목이다.

## 1-15 실제 통합 검증 준비

### 공급자와 무료 조건

2026-11-29 공식 문서 기준으로 읽었다. 아래 한도는 공개 안내이며, 실제 검증에 사용할 프로젝트나 조직의 상태와 잔여량은 각 콘솔에서 확인한다.

| 모델 ID                 | Free 티어 및 한도                                                                                        | 구조화 응답과 도구                                                                                   | 표준 텍스트 입력·출력 단가 (USD/백만 토큰) |
| ----------------------- | -------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------- | ------------------------------------------ |
| `gemini-3.5-flash-lite` | Standard의 텍스트 입력·출력 무료. 프로젝트 단위 RPM·입력 TPM·RPD는 AI Studio에 표시되는 모델별 한도 사용 | 함수 호출과 구조화 출력 지원                                                                         | $0.30 / $2.50                              |
| `openai/gpt-oss-20b`    | 조직 단위 공개 Free 한도 30 RPM, 8,000 TPM, 1,000 RPD, 200,000 TPD                                       | 로컬 함수 호출과 엄격한 JSON Schema 지원. 네이티브 구조화 출력과 함수 호출의 동일 요청 병용은 미지원 | $0.075 / $0.30                             |

Gemini 프로젝트 화면에서 Free와 결제 계정 미연결을 확인한다. 무료 프로젝트에서도 계정 검증이 필요할 수 있다. Groq에서는 키를 발급한 조직의 Free 플랜과 결제 수단 미등록을 확인한다. 별도 청구가 가능한 플랜은 사용하지 않는다. [Gemini 모델](https://aistudio.google.com/docs/models/gemini-3.5-flash-lite) · [Gemini 가격](https://aistudio.google.com/docs/pricing#gemini-3.5-flash-lite) · [Gemini 한도](https://aistudio.google.com/docs/rate-limits) · [Gemini 결제](https://aistudio.google.com/docs/billing) · [Groq 모델과 가격](https://console.groq.com/docs/model/openai/gpt-oss-20b) · [Groq 구조화 출력](https://console.groq.com/docs/structured-outputs) · [Groq 한도](https://console.groq.com/docs/rate-limits) · [Groq 결제](https://console.groq.com/docs/billing-faqs)

### 현재 Codex 환경의 키 등록

1. 본인이 확인한 Free 프로젝트 또는 조직에서 키를 발급한다. 먼저 Gemini 한 곳만 등록한다. [Google AI Studio 키](https://aistudio.google.com/api-keys) · [GroqCloud 키](https://console.groq.com/keys)
2. 기존 시크릿 바인딩이 있으면 `--check`로 등록 여부를 확인해 재사용한다. 등록이 필요하고 현재 작업 환경에 시크릿 입력란이 제공되면 그곳에서 `GEMINI_API_KEY` 또는 `GROQ_API_KEY`를 등록한다. 설정 화면을 사용할 수 없으면 동일 작업 환경의 신뢰할 수 있는 대화형 Bash 또는 개인 로컬 체크아웃에서 키를 등록하고 실행한다. 일반 Codex 명령 실행은 도구 호출 사이에 셸이 유지되지 않는다.
3. 대화형 Bash에서는 아래처럼 입력한다. 이 Cloud의 TTY에서 더미 값으로 화면에 값이 표시되지 않고 같은 셸의 자식 프로세스에 전달되는 것을 확인했다. 키는 채팅, 도구 인자, 로그, 소스, GitHub에 넣지 않는다. 기존 README의 로컬 `.env` 방식은 해당 파일이 Git에서 무시되지만, 현재 작업에는 환경변수 방식을 사용한다.
4. 아래 `--check`는 키의 존재 여부와 전송 0회만 출력한다. 확인 결과가 `true`이면 채팅에는 공급자, Free 및 결제 미연결 확인 여부, 잔여 한도만 알려준다.

```bash
export UV_PROJECT_ENVIRONMENT="$(pwd -P).runtime-validation-venv"
read -rsp 'Gemini API key ' GEMINI_API_KEY
printf '\n'
export GEMINI_API_KEY
uv run --project agent --locked python -m agent.runtime_validation.integration_validation --check
```

Groq 등록 시 같은 셸에서 `GROQ_API_KEY`로 바꾼다. 승인된 검증을 마치거나 해당 셸을 떠나기 전에 `unset GEMINI_API_KEY` 또는 `unset GROQ_API_KEY`로 제거한다. 시크릿 바인딩을 사용하면 새 프로세스에서 `--check`부터 실행한다. Cloud의 현재 네트워크 설정에는 두 공급자의 API 호스트가 허용되어 있다. 실제 TLS 연결과 인증은 첫 승인된 실호출에서 확인한다.

### 통합 경로와 비교 조건

모델은 같은 가상 NPC 입력에서 기억·관계 조회 도구, Harness의 `load_capability`, 마지막 `submit_decision`을 선택한다. 프롬프트는 조회와 관련 Skill을 사용하도록 안내한다. 호스트는 허용 도구를 노출하고 조회를 실제 MCP stdio 호출에 연결한다. 두 공급자가 같은 스키마를 쓰도록 최종 판단은 함수 도구 인자로 제출하며 Pydantic으로 검사한다. 성공한 조회와 Skill 사용 증거를 확인한 뒤, 호스트가 허용 ID와 서버 자격값을 사용해 전달을 요청한다. 승인과 상태 변경은 MCP 서버가 수행한다. 결과에는 카탈로그 노출, Skill 선택, 본문이 들어간 모델 요청, 모델이 선택한 도구, 호스트가 전달한 행동, 관찰자의 상태 전후를 기록한다. 관찰자 조회는 모델 문맥에 들어가지 않고, 행동 요청은 응답이 불명확해도 다시 전송하지 않는다.

각 사례는 새 서버 상태에서 시작한다. 신뢰 경로는 85/10, 압박 경로는 25/90이다. 경로별 Skill 켜짐과 꺼짐에는 같은 모델, 입력, 서버 상태, 온도, 출력 스키마를 사용한다. 위험 비교는 신뢰·Skill 켜짐 조건에서 65와 20을 대조한다. 목표 비교는 낮은 위험과 같은 입력에서 NPC 목표만 교차 확인에서 사생활 보호로 바꾼다. 목표 비교는 탐색 항목으로 두며 정답률 분모에서 제외한다. 다른 판단이 나오면 유효한 모델 제안, 시험 기대값과의 차이, 서버의 승인 또는 거부, 상태 전후를 각각 남긴다. 실제 검증에서는 요청별 차이를 검토하고 재현 여부를 확인한다.

```sh
uv run --project agent --locked python -m agent.runtime_validation.integration_validation --provider gemini --case smoke
uv run --project agent --locked python -m agent.runtime_validation.integration_validation --provider gemini --case matrix
uv run --project agent --locked python -m agent.runtime_validation.integration_validation --provider groq --case smoke
```

이 명령은 HTTP Mock 응답을 사용한다. 실제 SDK 어댑터, Harness, 독립 MCP 서버를 실행한다. 두 공급자의 로컬 스모크는 각각 HTTP Mock 4회와 실제 MCP 도구 호출 7회로 완료됐다. 승인 후 기억에 `trust_share_1`이 추가됐고 사건 기록은 유지됐다. 여섯 사례 비교에서도 공급자별 HTTP Mock 22회, 구조화 출력 6/6, 사전 기대 판단 5/5, 모델·호스트 주도 MCP 호출 14/14를 확인했다. Mock의 판단과 토큰은 응답에 미리 지정했으며 실제 LLM의 도구 선택·판단, 네트워크 지연, 비용은 미확인이다.

### 예상 예산과 승인 후 실행 순서

1-11의 2회·4,096토큰·15초 설정은 유지한다. 모델이 두 조회와 Skill 로딩을 한 응답에서 선택하면 2회로 판단을 제출할 수 있다. 조회와 로딩을 나눠 선택하는 경로에는 최대 4회가 필요하다. 로컬 첫 요청의 예약량은 Gemini 5,007, Groq 4,957로 4,096을 넘었다. 한 건의 실측으로 전체 조건에서 15초가 충분하다고 판단할 수 없다.

1-15 전용 제안은 **실행당 모델 HTTP 시도 최대 4회, 24,000토큰, 활성 구간 30초, 요청당 출력 최대 1,024토큰, 모델 그래프 도구 예산 5회**다. 전체 소요 시간은 상태 전후 조회와 종료를 포함해 별도로 기록한다. 각 전송에서 UTF-8 요청 바이트 수와 여유분, 출력 한도로 사전 예약하고, 확인 가능한 공급자 보고량으로 갱신한다. 분당·일일 잔여 한도도 별도로 차감하며 둘 중 먼저 걸리는 제한에서 중단한다. Groq HTTP Mock에서 공개 Free 상한을 적용하면 조회를 따로 요청할 때 마지막 요청을 차단했고, 같은 모델 응답에서 두 조회를 선택한 경로는 통과했다. Groq 실호출은 실제 토큰과 잔여량으로 다시 평가한다. 30초는 검증 기한으로만 사용한다. SDK와 Agent의 자동 재시도 및 공급자 자동 전환은 비활성화한다. **로컬 예산은 무료 사용을 보장할 수 없다.** 같은 프로젝트나 조직의 다른 소비량과 콘솔 반영 지연이 있을 수 있다.

Free·결제 미연결 확인을 받은 뒤 Gemini `smoke` 한 건으로 시작한다. 입력값은 콘솔에서 확인한 분당 요청·토큰과 일일 요청의 **잔여량**이다. Gemini 프로젝트에 일일 토큰 한도가 적용되면 `--remaining-tpd`도 지정한다. Groq는 네 가지 값이 모두 필요하다. 다음 명령은 승인 후 실행한다.

```bash
read -rp '남은 RPM TPM RPD (공백으로 구분) ' remaining_rpm remaining_tpm remaining_rpd
trial_dir="$(mktemp -d)"
uv run --project agent --locked python -m agent.runtime_validation.integration_validation \
  --provider gemini --case smoke --live --free-confirmed --billing-unlinked \
  --remaining-rpm "$remaining_rpm" --remaining-tpm "$remaining_tpm" --remaining-rpd "$remaining_rpd" \
  > "$trial_dir/gemini-smoke.json"
```

스모크 성공 및 잔여 한도 확인 후 같은 공급자, 모델, 판단 스키마 버전으로 `--case trust-off --smoke-report "$trial_dir/gemini-smoke.json"`처럼 한 사례씩 실행할 수 있다. 여섯 사례 `--case matrix`는 같은 옵션과 실호출 스모크 보고서가 필요하며 전체 상한은 HTTP 24회다. 첫 실패에서 멈추고 시작하지 않은 사례를 기록한다. 새 명령을 실행할 때는 이전 사용량을 포함해 콘솔의 잔여 한도를 다시 확인한다. 두 번째 공급자의 스모크와 반복 측정은 각 계정의 모델 접근, Free, 미연결 및 잔여 한도 확인 후 진행한다.

보고서는 공급자와 모델 ID, 전체·호출별 시간, HTTP 시도 수와 응답을 받은 수, 확인된 입력·출력·총 토큰, Skill 본문 이후의 호출·토큰, Skill 켜짐과 꺼짐의 차이, MCP 호출 주체별 호출 수, 구조화·판단·MCP 성공률, 로컬 한도 사용량, 실패와 대체 응답을 담는다. 실제 청구액은 콘솔 확인 전 `null`로 표시한다. 공식 표준 텍스트 단가를 적용한 추정치는 토큰 자료가 있을 때만 계산하며 캐시 할인과 별도 서비스를 포함하지 않는다. Free 적용 여부는 운영자 확인으로 별도 기록한다.

### Gemini v1 첫 실호출과 비교 기준

Free·결제 미연결을 확인한 `gemini-3.5-flash-lite` 스모크에서 모델이 두 조회와 Skill 로딩을 첫 응답에서 선택했다. HTTP 2회 모두 200, 공급자 보고 토큰 1,973개, 전체 2.96초였다. Harness 본문과 조회 결과를 받은 뒤의 공유 제안을 실제 MCP 서버가 승인했다. 수신 기억은 한 건 늘었고 사건 기록은 유지됐다. 표준 단가 추정은 US$0.0007965이며 실제 청구액은 미조회다. 보고서는 시크릿과 민감 정보 검사를 마친 뒤 저장했다. [첫 실호출 기록](gemini-live-smoke-results.json)

`smoke`와 `low-risk`는 신뢰·압박, 공개 위험 20, NPC 목표, Skill 설정, 초기 상태가 같으므로 첫 결과를 `low-risk`의 비교 기준으로 재사용한다. `trust-off`·`trust-on` 및 `pressure-off`·`pressure-on`의 공개 위험은 65다. `protect-goal`은 위험 20에서 보호 목표를 사용한다. 현재 프로젝트의 Free 잔여 한도를 확인한 뒤 이 다섯 사례를 각 한 번 실행하면 새 HTTP 요청의 상한은 20회다. 단일 스모크로는 Skill의 인과 효과나 반복 실행의 신뢰성을 추정할 수 없다.

실제 비교는 운영자가 확인한 Free 한도와 첫 스모크 사용량으로 13 RPM, 248,027 TPM, 498 RPD를 보수적으로 산정해 시작했다. `trust-off`는 `sufficient_trust` 공유 제안이 구조화 검증을 통과했고, MCP 승인으로 수신 기억이 1개에서 2개가 됐다. `trust-on`은 Skill 본문이 후속 요청에 들어가고 기억·관계 조회가 완료됐다. 이후 `invalid_structured_output_or_tool_call`로 유효한 제안을 확보하지 못해 행동을 요청하지 않았다. 수신 기억은 1개였다. 두 사례에서 사건 확정 기록은 유지됐다.

기존 실패 중단 규칙을 적용해 `pressure-off`, `pressure-on`, `protect-goal`은 시작하지 않았다. 새 HTTP 요청 4회는 모두 200이었고, 공급자 보고 합계는 입력 2,884·출력 168·총 3,052토큰이었다. 새 실행 전체는 16.29초, 공식 단가 추정은 US$0.0012852였다. 실제 청구액과 실행 뒤 콘솔 잔여량은 미조회다. 오류 기록은 출력·도구 오류를 한 범주로 집계하므로 세부 원인은 미확정이다. Skill이 켜진 사례의 공유 보류는 검증 실패에 따른 호스트 동작으로 기록한다. 이 사례에서 Skill 활성화에 따른 모델의 판단 차이는 확인하지 못했다. [실제 비교 기록](gemini-live-comparison-results.json)

### 판단 스키마 v2와 진단

현재 판단 출력에는 `decision: share | withhold`와 `reason`이 필수다. `withhold`는 대상 ID를 생략할 수 있다. `share`는 올바른 형식의 수신자·단서 ID를 모두 요구하고, 호스트는 모델이 선택한 **쌍**을 허용 후보와 대조한다. 후보가 여럿이어도 호스트가 첫 후보를 대신 선택하지 않는다. 1-12의 실제 stdio 검증 서버는 기존 한 쌍의 픽스처를 사용하며, 전달 승인과 상태 변경을 담당한다. 다른 모듈과 후속 이슈에서 v2 출력값을 읽으려면 `decision`을 사용한다. v1 실호출 및 이전 단계 기록은 보존 자료이며, v2 실호출 비교의 승인 조건은 같은 스키마 버전의 스모크 성공이다.

1-15의 실패 진단은 허용된 응답 종료 사유, SDK 응답 파싱, 도구 이름·인자 검증, 필수 필드 누락·판단 모순, 호스트 권한 검사, MCP 요청 실패·서버 거부·적용 불명을 구분한다. 유효한 상위 분류 근거를 놓친 에이전트 실패는 `unclassified_agent_output`으로 기록한다. 응답 헤더, 키와 대체값, 원문 응답·인자값, 외부 예외 메시지, 비공개 NPC 내용은 진단 기록에서 제외한다. 모델명과 도구명은 허용 목록에 있을 때 기록한다.

모델 지침은 공유 시 `recipient_id`와 `clue_id`를 같은 허용 쌍에서 모두 제출하고 보류 시 두 ID를 생략하도록 명시한다. 새 실행의 `missing_share_targets`는 고정 필드명과 `omitted` 또는 `null` 상태만 기록한다. `valid_judgment_elapsed_ms`는 초기화 전 실행 시작부터 구조화 판단, 허용 범위 및 선행 도구 검사 통과 직후까지의 직접 측정값이다. MCP 행동 요청에 앞서 기록하며, 해당 검사까지 통과하지 못하면 `null`이다. 과거 비교표의 3초 판정은 당시 기록으로 계산한 범위다.

`timings_ms`는 MCP 초기화·도구 목록, Skill 카탈로그와 모델의 본문 로딩 도구, 기억·관계 조회, 구조화 검증, 호스트 권한 검사, 행동 요청과 서버 응답, 전후 관찰을 구간별로 기록한다. 상태 반영 여부는 서버 응답과 후속 관찰을 함께 확인한다. HTTP 행의 `request_preparation_ms`는 모델 요청 훅부터 전송 직전까지이며 `latency_ms`는 전송부터 본문 수신까지다. 전체 시간을 기준으로 해석하며 구간은 모든 내부 시간을 합산한 수치가 아니다. 요청 바이트 수, 호출 수, Skill 위험 규칙 표식의 등장 횟수로 요청 증가와 중복 가능성을 본다. 로컬 Mock에서 같은 요청의 본문 표식 한 번, 본문 전송 전 0회를 확인했다. 이 표식은 모든 중복 문맥을 탐지하는 지표가 아니다.

### Gemini v2 실호출 비교

기존 v2 스모크를 위험 20 기준으로, 기존 `trust-on`을 위험 65·Skill 켜짐으로 재사용했다. 신규 실행은 `trust-off` → `pressure-off` → `pressure-on` → `protect-goal` 순으로 계획했다. 운영자가 Free 등급, 결제 미연결, 이전 11회 외 프로젝트 사용이 없음을 확인했다. 이전 실행이 이동 창 밖에 있어 15 RPM을 적용했고, 이전 요청 11회와 보고된 총 10,272토큰을 차감해 시작 잔여량을 239,728 TPM과 489 RPD로 보수적으로 산정했다.

| 사례                                          | 모델 판단과 MCP 결과                                                | 모델 HTTP 횟수 / 왕복 합계 | MCP 초기화 / Skill 본문 로딩 | 전체 / 초기화 차감 참고 | 3초 내 유효 판단 | 입력 / 출력 토큰 | 표준 단가 추정 |
| --------------------------------------------- | ------------------------------------------------------------------- | -------------------------: | ---------------------------: | ----------------------: | ---------------- | ---------------: | -------------: |
| `trust-off` · 위험 65 · 신규                  | 공유에 필요한 ID 검증 실패. 호스트 대체 보류, 행동 미전송, 기억 1→1 |          2회 / 2,153.56 ms |           877.81 ms / 미적용 |  3,363.18 / 2,485.37 ms | 확보 실패        |       1,084 / 59 |   US$0.0004727 |
| `trust-on` · 위험 65 · 재사용                 | 모델이 `disclosure_risk`로 보류. 검증 통과, 행동 미전송, 기억 1→1   |          2회 / 1,347.63 ms |             650.97 / 0.14 ms |  2,307.32 / 1,656.35 ms | 충족             |       1,960 / 67 |   US$0.0007555 |
| `low-risk` · 위험 20 · 재사용                 | 모델이 `sufficient_trust`로 공유. 검증 통과, 서버 승인, 기억 1→2    |          3회 / 1,913.18 ms |             809.18 / 0.21 ms |  3,046.52 / 2,237.34 ms | 충족             |       3,130 / 90 |   US$0.0011640 |
| `pressure-off`, `pressure-on`, `protect-goal` | 첫 신규 오류로 미착수                                               |                          — |                            — |                       — | 미검증           |                — |              — |

신규 `trust-off`에서 모델은 기억·관계 조회와 `submit_decision`을 선택했고, HTTP 두 번 모두 200과 `STOP`이었다. Pydantic에서 `missing_share_targets`가 발생했다. 기록은 어느 ID가 빠졌는지까지 구분하지 않는다. MCP 호출 6회는 조회와 관찰이며, 사건 확정 시각 `21:10`은 유지됐다. 신규 요청은 총 2회·1,143토큰이었고 실제 청구액은 미조회다. Skill 켜짐의 모델 보류와 꺼짐의 호스트 대체 보류가 관찰됐으므로, 두 조건에서 유효한 모델 판단을 직접 대조할 수 없다. 압박 경로는 신뢰·압박과 플레이어 행동이 함께 바뀌는 조건이며 압박만의 효과로 해석할 수 없다. NPC 목표 비교도 미완료다.

3초 기준은 이번 NPC 사회적 판단에서 구조화 출력과 허용 범위를 확인한 시점까지다. 직접 타임스탬프 대신 MCP 초기화와 HTTP 구간의 합을 하한, 활성 구간에서 이후 행동 요청을 뺀 값을 상한으로 사용했다. 유효 판단이 없으면 기준 미충족으로 기록한다. 초기화 차감 값은 산술 참고치이며 연결을 재사용한 실측이나 실제 플레이어 대화 응답 시간은 별도 검증 대상이다. [v2 비교 기록](gemini-v2-live-comparison-results.json) · [위험 20 기록](gemini-v2-live-smoke-results.json) · [위험 65 기록](gemini-v2-live-trust-on-results.json)

### #4 종료 전 확인 순서

주력 모델은 `gemini-3.5-flash-lite`다. 운영자가 확인한 프로젝트의 무료 한도는 3.5 Flash-Lite에서 15 RPM·250,000 입력 TPM·500 RPD, 3.8 Flash에서 5 RPM·250,000 입력 TPM·20 RPD다. 3.8 Flash와 Groq는 후속 확장 후보이며, 이번 이슈의 실호출 완료 조건에서 제외한다.

별도 승인과 실행 시점의 Free·결제 미연결·잔여 한도 확인 후 `trust-off` 한 건부터 재검증한다. 기존 v2 성공 스모크를 승인 기록으로 재사용한다. 신뢰 85·압박 10·공개 위험 65·Skill 꺼짐의 시나리오와 새 MCP 세션의 초기 상태, 3.5 Flash-Lite의 기존 `MINIMAL` 추론 설정을 유지한다. 기존 비교에서 2회가 필요했으며, 이번 계획은 HTTP 2회 예상·최대 4회, 실행당 24,000토큰, 출력 1,024토큰, 활성 구간 30초를 사용한다. 실제 모델 판단과 `valid_judgment_elapsed_ms`, 권한 검사·서버 결과, 상태 전후를 저장한다. 같은 필수 ID 누락이 재현되면 중단하고, 제출 도구 분리는 별도 승인으로 검토한다.

기존 공개 위험 20의 v2 공유 승인과 위험 65의 v2 모델 보류, 실제 MCP·Skills 증빙, 실패·예산 회귀 검증과 비용·지연 기록을 재사용한다. 승인된 재검증 뒤에는 Free 모델 선택·대체 동작·비용과 지연의 한계를 ADR에 정리하고, #12·#14에서 필요한 조회·공유 도구의 인자, 권한, 승인 결과와 상태 반영을 대조한다. ADR 정리와 연동 계약 대조에 필요한 추가 LLM 요청은 0회다. 압박·목표 비교는 미검증으로 남기고, #4 결과 검토와 PR·이슈 상태 변경은 별도 승인 절차를 따른다.

### #4 종료 검증 결과

기존과 같은 `trust-off` 입력·초기 상태와 `MINIMAL` 설정으로 제출 지침 보완 후 재검증했다. 실모델이 기억·관계 조회와 `submit_decision`을 선택했고 두 ID가 포함된 공유 판단이 구조화·권한 검사를 통과했다. MCP 서버 승인으로 수신 기억이 1개에서 2개로 늘었고 사건 확정 시각 `21:10`은 유지됐다. 안전한 대체 보류는 발생하지 않았다. 유효 판단까지 직접 측정한 시간은 2,387 ms, 전체 실행은 2,526.20 ms였다. 두 HTTP 요청의 왕복은 각각 713.09 ms와 657.58 ms이고 입력 1,086·출력 72토큰이 보고됐다. [재검증 기록](gemini-v2-live-trust-off-recheck-results.json)

실호출 기록 여섯 건에서 재사용 표본을 한 번씩만 집계했다. 누적 Gemini HTTP 요청은 15회이며 공급자 보고량은 입력 12,024·출력 549·총 12,573토큰이다. 공식 표준 텍스트 단가를 적용한 추정은 US$0.0049797이다. Free 등급과 결제 미연결은 운영자가 확인했고 실제 청구액은 미조회다. 종료 정리에서 추가 LLM 요청은 0회다. [v1 스모크](gemini-live-smoke-results.json) · [v1 비교](gemini-live-comparison-results.json) · [v2 스모크](gemini-v2-live-smoke-results.json) · [v2 trust-on](gemini-v2-live-trust-on-results.json) · [v2 비교](gemini-v2-live-comparison-results.json) · [v2 trust-off 재검증](gemini-v2-live-trust-off-recheck-results.json)

v2의 실제 Skill 켜짐 보류와 개선 후 꺼짐 공유는 제출 지침 버전이 다르다. 표본이 적어 Skill의 인과 효과와 서비스 지연 분포는 판단할 수 없다. 압박·목표 변경의 실모델 비교와 게임 대화 응답 시간도 미측정이다. 실제 Harness·MCP와 `FunctionModel` 또는 HTTP Mock을 조합한 회귀 검증은 실모델 결과와 별도로 해석한다. [기술 선정과 재검토 조건](../../docs/decisions/0002-npc-runtime-validation.md)

### 후속 이슈 계약 대조

2026-11-29의 이슈 본문과 게임 설계를 기준으로 확인했다. 도구와 오류 이름은 검증 구현의 예시다. 공통 형식과 도구 등록 지점은 #5 및 #12·#14에서 합의한다. [#5 공통 계약](https://github.com/Agent-Project-2/agent-proj/issues/5) · [#12 수사 MCP](https://github.com/Agent-Project-2/agent-proj/issues/12) · [#14 NPC 상태 MCP](https://github.com/Agent-Project-2/agent-proj/issues/14) · [게임 연동 설계](../../docs/game-design/gameplay-system.md#세션-및-기술-연동) · [NPC 설계](../../docs/game-design/npc-system.md)

| 범위               | #4에서 재사용할 증거 또는 패턴                                                                                                                                                                                                                               | 합의 또는 후속 구현이 필요한 사항                                                                                                                                                                     |
| ------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| #12 증거·기록      | `get_case_record(game_session_id)`의 실제 MCP 읽기와 `fact_id`, `recorded_time` 응답은 하나의 공개 픽스처를 검증한다.                                                                                                                                        | B의 공통 서버에서 획득 증거·수사 기록 조회와 기록 추가를 연결한다. 증거·기록 ID, 출처·시각, 기록 추가 입력 및 결과, #10 심문 응답이 사용할 형식을 맞춘다.                                             |
| #12 세션·권한·오류 | MCP 연결과 게임 세션을 분리한다. 세션·행위자 권한과 타 NPC 비공개 조회 거부를 stdio에서 확인했다. 인자·권한 오류에는 도구 오류, 미등록 도구에는 RPC 오류를 반환한다.                                                                                         | 게임의 인증된 주체와 세션 수명, 공개·획득·소유 범위, 미획득 증거와 서버 전용 진실의 은닉 규칙, 오류 코드·응답 형식을 맞춘다. #4의 임시 자격값은 운영용 인증과 별도로 다룬다.                          |
| #14 기억·관계·전달 | `get_npc_memory`, `get_npc_relationship`은 `game_session_id`와 `npc_id`를, `request_information_share`는 세션과 `request_id`, `recipient_id`, `clue_id`를 받는다. 서버가 행위자를 정하고 승인·이벤트 기록 후 수신 기억에 출처와 원본·수신 이벤트를 반영한다. | A의 도구 모듈과 B의 공통 서버 등록·실행 검증을 연결한다. 도구명, 조회 필드·공개 범위, 허용 쌍과 상태 버전, 결과·오류 형식을 합의한다. 위치·이동·증언 경로는 후속 서버에서 검증한다.                   |
| #14 중복·고정 진실 | 게임 세션 안에서 인증된 행위자와 `request_id`로 중복을 막는다. 같은 요청은 기존 `event_id`와 `replayed`를, 다른 내용은 `request_conflict`를 반환한다. 승인 이벤트로부터 기억을 한 번 반영하고 확정 사실은 읽기 전용이다.                                     | 요청 식별자 생성 주체와 범위, 공통 이벤트 ID·순서, 영속 중복 처리 및 수신 기억 투영, 응답 유실 후 `unknown`의 확인 방법을 합의한다. 권한 거부·중복·진실 불변성을 #16 실제 클라이언트와 다시 확인한다. |

후속 구현에는 공급자 어댑터, Pydantic 판단 검증과 허용 쌍 검사, 전송 계측·안전 보류, MCP 연결 및 회귀 사례를 검토 자료로 넘긴다. 픽스처 서버·시나리오·임시 Skill과 장애 주입 코드는 로컬 검증용이다. 이 대조는 #4의 연동 전제이며 실제 게임 서버 상호운용과 팀 공통 계약 확정은 후속 이슈의 검증으로 남는다.

## 발표·평가 증빙

### 후보 탐색과 검증 범위 결정

Codex는 Free 사용 조건, 도구 호출·구조화 출력 호환성, 한도·비용, 검증 난이도를 기준으로 Gemini·Groq와 MCP·Skills 구현 대안을 검토했다. 개발자 A는 후보 검증을 단계별로 승인했다. 키가 없는 동안 1-11은 SDK HTTP Mock으로 진행했고, 1-12에서 실제 stdio MCP를 확인하고, 1-13~1-14에서는 실제 MCP·Harness에 Mock 모델과 장애 주입을 조합했다. 키 바인딩과 Free 프로젝트 확인을 마친 뒤 A가 1-15에서 Gemini 스모크 한 건을 승인해 실모델의 도구 선택과 서버 승인까지 확인했다. [기술 대안](../../docs/decisions/0002-npc-runtime-validation.md#고려한-대안과-차이) · [Mock 통합 장애 검증](#1-14-통합-장애-대응) · [첫 실호출](gemini-live-smoke-results.json)

### 기술적 어려움과 재검증

| 문제와 발견 근거                                                                                                                    | 분석·대응과 확인 결과                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                             |
| ----------------------------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Gemini v1 `trust-on`은 HTTP 응답을 받았지만 구조화 판단이 통과하지 않았다.                                                          | 당시 오류 분류가 출력·도구 오류를 묶어 기록해 정확한 원인은 미확정이다. v1의 공유·보류 불리언과 대상 필드 제약을 검토해 v2 단일 `decision`과 공유 시 두 ID 검사로 개선했다. 위험 65의 v2 `trust-on`에서는 유효한 모델 보류를 확인했다. [v1 비교](gemini-live-comparison-results.json) · [v2 trust-on](gemini-v2-live-trust-on-results.json)                                                                                                                                                                                                                                       |
| Gemini v2 `trust-off`는 HTTP 200·`STOP` 뒤 `missing_share_targets`로 실패했다.                                                      | ID 생략을 허용하는 함수 도구 스키마에서 공유에만 적용되는 필수 조건은 Pydantic이 검사한다. 어느 ID가 빠졌는지는 당시 기록으로 알 수 없다. 이전 시도에서는 v2 전환만으로 문제가 해소되지 않았다. 제출 지침에 두 ID의 조건을 명시하고, 새 오류 기록은 필드명과 `omitted`·`null`만 남기게 했다. 같은 입력·초기 상태에서 모델이 공유를 제출하고 MCP가 승인했으며, 회귀 테스트로 지침·누락 진단·보류를 확인했다. [v2 실패](gemini-v2-live-comparison-results.json) · [재검증](gemini-v2-live-trust-off-recheck-results.json) · [회귀 테스트](../tests/test_integration_diagnostics.py) |
| 초기 단일 판단 예산 4,096토큰은 로컬 Mock 통합 실행에서 첫 요청 예약량보다 작았다. 과거 실측에는 유효 판단 시각도 직접 남지 않았다. | 통합 경로에 별도 예산을 적용하고 Skill 로딩 후속 요청까지 계수했다. 모델 준비·HTTP 왕복·MCP 초기화·도구별 시간과 전체 실행을 분리하고, 구조화·허용 범위 검사를 통과한 직후를 `valid_judgment_elapsed_ms`로 기록했다. 재검증에서 유효 판단 2,387 ms와 전체 2,526.20 ms를 확인했다. [예산 검토](#예상-예산과-승인-후-실행-순서) · [계측 설명](#판단-스키마-v2와-진단)                                                                                                                                                                                                               |
| MCP 응답이 유실되면 호스트가 상태 반영 여부를 즉시 알 수 없다.                                                                      | 실제 로컬 서버의 승인 응답을 수신 경로에서 제거해 재현했다. 실행기는 `unknown`으로 기록해 자동 재전송을 막았고, 별도 조회에서 이벤트 하나와 수신 기억 증가를 확인했다. 재시작 후에도 이 확인이 가능하려면 공통 서버의 영속 이벤트와 조회 계약이 필요하다. [통합 장애 기록](resilience-results.json)                                                                                                                                                                                                                                                                               |

### AI 활용과 개발자 판단

- 개발 보조 AI인 Codex는 모델·SDK·Skill 로더 대안과 판단 계약을 비교하고, 검증 코드·오류 진단·시간 계측과 회귀 테스트를 작성했다. Gemini는 실검증에서 조회·Skill 사용과 공유 여부·대상을 제안한 평가 대상이다. [기술 선택과 대안](../../docs/decisions/0002-npc-runtime-validation.md#고려한-대안과-차이)
- 개발자 A는 v1 사례의 전체 시간 2.96·5.59·10.71초 차이를 문제로 제기하고, 플레이어가 기다리는 첫 유효 공개 응답의 잠정 목표를 1~3초로 제시했다. Codex는 기존 로그로 전체 시간 차이의 원인을 구간별로 설명하는 데 한계가 있음을 확인했다. A가 승인한 세부 계측으로 유효 판단 시점을 직접 기록하게 됐다. 당시 전체 시간에는 성공과 실패 사례가 모두 포함되며, 실제 플레이어 응답의 기준 충족 여부는 후속 검증에서 판단한다. [v1 실측](gemini-live-comparison-results.json) · [계측 설명](#판단-스키마-v2와-진단)
- v2의 ID 누락 이후 Codex는 단일 제출 도구의 지침 보완, 공유·보류 도구 분리, 판별 유니온을 비교했다. A는 공통 v2와 서버 권한 검사를 유지하고, 판단 제출 경로에서는 지침·진단을 먼저 개선하기로 했다. 재검증은 기존 입력·초기 상태·추론 설정의 `trust-off` 한 건으로 제한했다. 같은 누락이 재현되면 프롬프트 반복 조정을 멈추고 도구 분리를 검토한다는 조건을 두었고, 이번 재검증에서는 공유 판단과 서버 승인이 성공했다. [제출 대안](../../docs/decisions/0002-npc-runtime-validation.md#고려한-대안과-차이) · [종료 검증 결과](#4-종료-검증-결과)
- A는 AI Studio에서 Free·결제 미연결과 모델별 한도를 확인했다. 3.8 Flash의 일일 20회와 3.5 Flash-Lite의 500회를 비교해, 개발·시연의 호출 여유와 일정을 근거로 3.5 Flash-Lite를 유지했다. Groq 우선 비교는 공급자별 동작을 확인할 수 있는 대안이었다. A는 기존 어댑터의 Mock 근거를 보존하고 Groq 실호출과 3.8 Flash 연동을 후속 후보로 두었으며, `trust-off` 성공 확인 뒤 추가 비교를 종료했다. [무료 한도와 종료 범위](#4-종료-전-확인-순서)

### 실행 환경과 협업 준비

- iPhone의 Codex 웹에서 A가 Secrets 입력 메뉴를 찾지 못해 대화형 Bash 입력을 대안으로 검토했다. A는 Cloud Environment에 Gemini API 도메인만 허용한 HTTP Secret을 등록했다. Codex는 `--check`로 바인딩 존재와 HTTP 0회를 확인했고, 승인된 첫 스모크에서 SDK를 통한 인증과 응답을 확인했다. 첫 한도 화면에서 일일 상한이 잘려 확인이 필요했다. A가 0/500을 재확인한 뒤 승인 범위에서 실행했다. 이후 정확한 잔여량을 다시 조회하지 않은 실행은 확인된 한도와 이전 사용 기록으로 보수적으로 산정했다. [키 등록·확인 절차](#현재-codex-환경의-키-등록) · [첫 실호출](gemini-live-smoke-results.json)
- 커밋 준비 중 로컬 작성자 이메일과 커넥터 표시 정보가 달라 작성자 귀속 확인을 먼저 진행했다. A는 GitHub 설정에서 계정의 `noreply` 주소를 직접 확인하고 저장소 로컬 설정 변경을 승인했다. Codex는 변경 후 유효 author·committer와 환경 변수 덮어쓰기 여부, 기존 파일과 이력 보존을 확인했다.

### 발표에서 보여줄 자료

1. **기술 역할과 선택 근거.** NPC 문맥 → 모델의 조회·Skill 선택 → 호스트의 판단 검증 → MCP 서버 승인 → 수신 기억 반영 순서를 한 장에 표시한다. 구조화 출력과 상태를 분리해서 보여주고, 모델·MCP·Harness 대안 표를 선택 근거로 연결한다. [ADR 0002](../../docs/decisions/0002-npc-runtime-validation.md)
2. **실검증 기록.** 위험 20의 Skill 켜짐 공유 승인과 위험 65의 Skill 켜짐 모델 보류를 대조한다. `trust-off`의 필수 ID 실패와 재검증 성공은 별도의 수정 사례로 보여준다. 공유 여부, Skill 로딩, 승인 여부, 수신 기억 수와 확정 사실 유지 여부만 발췌한다. [위험 20](gemini-v2-live-smoke-results.json) · [위험 65](gemini-v2-live-trust-on-results.json) · [trust-off 재검증](gemini-v2-live-trust-off-recheck-results.json)
3. **실행 재현과 한계.** 아래 명령으로 로컬에서 실제 stdio 서버와 Harness를 실행한다. 이 경로의 모델 응답은 SDK HTTP Mock이다. 과거 실호출 기록은 별도 표식으로 표시하고 계정 정보, 키, 원문 대화, 비공개 입력과 사건 정답은 공개 자료에서 제외한다. 기술 시연의 지연과 실제 게임의 대화 지연을 구분한다. [실제 MCP 기록](mcp-stdio-results.json) · [실행 환경](#설치와-실행)

```sh
uv run --project agent --locked python -m agent.runtime_validation.integration_validation --case smoke
uv run --project agent --locked python -m pytest agent/tests
```

검증 기준은 Linux x86_64, Python 3.12.14, Node.js 24.22.3과 `agent/uv.lock`을 사용하는 #4 변경분이다. 전체 회귀 테스트 138개가 통과했고, 실패·건너뜀은 0개다. 정적 검사와 의존성 검사도 통과했다. 추가 외부 LLM 호출 없이 검증했다. 실제 게임에서 같은 초기 사건의 신뢰·압박 경로가 단서 접근을 어떻게 바꾸는지, 악의적 플레이어 입력을 포함한 전체 공개 경로, 대화 지연 분포와 보류 후 수사 진행은 후속 통합 시연에서 확인한다. [저장소 검사](#저장소-검사) · [후속 이슈 계약 대조](#후속-이슈-계약-대조)

### 후속 게임 설계의 잠정 권고

- 플레이어가 기다리는 대화 경로와 백그라운드 NPC 사회적 판단 경로를 분리하는 방안을 검토한다. 첫 유효 공개 응답의 잠정 목표는 1~3초이며, 공개 사실로 답할 수 있는 경로를 함께 설계한다.
- 일관된 상태 스냅샷에서 독립적인 읽기는 병렬화하고 세션 연결은 재사용할 수 있는지 검토한다. 모델에는 판단에 필요한 기억만 전달한다.
- 늦게 도착한 판단은 적용 직전에 상태 버전과 권한을 다시 확인한다. 공개 검증을 마치기 전에는 비밀 정보나 도구 인자 조각을 스트리밍하지 않는다.

이 방향은 후속 게임 설계 검토용이다. 현재 검증 경로는 기존 순차 실행과 비스트리밍을 사용한다.

## 저장소 검사

위에서 설정한 `UV_PROJECT_ENVIRONMENT`를 사용하는 같은 셸에서 실행한다.

```sh
npm --prefix scripts ci
npm --prefix scripts run check
uv run --project agent --locked python -m ruff check --config scripts/pyproject.toml .
uv run --project agent --locked python -m ruff format --check --config scripts/pyproject.toml .
```

검증 환경의 Ruff는 `scripts/requirements-dev.txt`와 같은 버전이며 저장소 공용 설정을 사용한다.
