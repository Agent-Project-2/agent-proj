# #20 AI 최종 검증 준비

담당 A(김민경, `gimyang9`) · 사전 대조 기준 `main` `dd56553`. 설치·실행 초안은 [README 5절](../README.md#5-설치-및-실행-방법)에 있다.

## 재사용할 검증 근거

| 영역                  | 병합 근거                                                                                                                                                                                               | 검증 범위                                                                                                                                          |
| --------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------- |
| AI 실행 기반          | [PR #43](https://github.com/Agent-Project-2/agent-proj/pull/43)                                                                                                                                         | 공급자별 구조화 출력·실호출 실측, 검증용 MCP stdio, 설정 및 실행 기록. [런타임 검증 안내](../agent/runtime_validation/README.md)                   |
| Skills 2.1·NPC 도구   | [PR #90](https://github.com/Agent-Project-2/agent-proj/pull/90), [PR #91](https://github.com/Agent-Project-2/agent-proj/pull/91)                                                                        | Skills 독립 실측과 권한·출처·중복 회귀. 실측에는 압박의 독립적 행동 효과가 확인되지 않은 사례가 있다. [Skills 실측](../agent/app/skills/README.md) |
| 런타임·커서           | [PR #107](https://github.com/Agent-Project-2/agent-proj/pull/107), [PR #104](https://github.com/Agent-Project-2/agent-proj/pull/104)                                                                    | 고정 모델·로컬 SDK stdio, 서버 승인 이벤트, 예산·장애·복원 검증. [런타임 인계](npc-runtime-handoff.md)                                             |
| 확정 판정 후 반응·E09 | [PR #108](https://github.com/Agent-Project-2/agent-proj/pull/108), [PR #115](https://github.com/Agent-Project-2/agent-proj/pull/115), [PR #119](https://github.com/Agent-Project-2/agent-proj/pull/119) | A의 판정 보존·대사 대체, B의 표시·종료, E09 최소 발췌 계약 Mock. 세 영역의 실제 연결은 공동 검증에 남는다.                                         |

#19 사전 QA에서 같은 기준선의 에이전트 485개, 서버 판정·엔딩 69개를 별도로 재실행했다. [#19](https://github.com/Agent-Project-2/agent-proj/issues/19)

## 이번 실행 안내 재현

별도 작업 트리에서 Python 3.12.14와 잠금 의존성을 새 가상환경에 설치했다. README의 의존성 확인 명령과 키 없는 `rules` 실행을 확인했고, 규칙 판단은 `withhold`와 요청 0회를 반환했다. 고정 모델·Skills·런타임 집중 검사 126개가 13.52초에 통과했다. 실제 외부 LLM 호출과 게임 브라우저 실행은 각각 0회다.

## 알려진 제한과 잔여 확인

- #16의 제품 어댑터와 #82의 도구 등록·게임 실행 권한을 연결한 뒤, 승인 이벤트 → Skill·버전 → MCP 요청과 서버 승인 → 상태 전후를 대조한다. 현재 README의 검증 변수는 독립 검증기에 적용된다. 제품 어댑터가 사용할 실행 방법과 설정은 연결 후 검증한다. [#16](https://github.com/Agent-Project-2/agent-proj/issues/16) · [#82](https://github.com/Agent-Project-2/agent-proj/issues/82)
- 체크포인트 저장 직후 프로세스가 중단되면 이미 반영된 상태와 커서는 복원되지만 해당 이벤트의 자율 제안 기회가 누락될 수 있다. NPC 제안을 잃거나 면담이 실패하는 경우에도 공식 현장·기록 경로에서 필수 자료를 확보할 수 있는지 전체 플레이로 확인한다. [런타임 인계](npc-runtime-handoff.md)
- 모델에는 우선순위가 높은 기억을 최대 12건 전달한다. 구조·권한 검사 통과와 실제 대화의 관련성·인물별 말투·두 경로의 실측 지연은 별도 검증 항목이다. [검증 사례와 한계](../agent/app/skills/README.md)
- #17·#39의 연결 이후 두 새 세션에서 신뢰·압박 수사와 네 엔딩, 정보 공개 범위, 장애 대체, 화면·로그의 일치를 확인한다. #19의 공동 검증과 양측의 깨끗한 체크아웃 재현 결과가 최종 확인의 선행 조건이다. [#17](https://github.com/Agent-Project-2/agent-proj/issues/17) · [#39](https://github.com/Agent-Project-2/agent-proj/issues/39) · [#20](https://github.com/Agent-Project-2/agent-proj/issues/20)

동결 기준 커밋, 해당 커밋의 Quality CI 및 상대 팀원 리뷰, 브라우저 검증과 제출 직전 재현 결과는 공동 일정에 맞춰 기록한다. 위 결과는 사전 준비에 해당한다.

## A 독립 실행 재현과 파비콘 재검증 (12/17, TodoList 4-6)

원격 `main`의 `2971f68b2285b695bfbbb5bc40252a46df1ab43c`를 별도 경로에 새로 복제하고 [README 5절](../README.md#5-설치-및-실행-방법)의 Bash 절차를 따랐다. 최초 실행과 파비콘 추가 후 재검증의 외부 LLM 호출은 모두 0회다.

### 환경과 제품 실행

- Codex Cloud의 Debian 13 x86_64, Bash, Python 3.12.14, uv 0.13.9, Node.js 24.22.3, npm 11.19.1, Ruff 0.15.7을 사용했다. 브라우저는 Playwright 1.66.0과 시스템 Chromium 156.0.8078.79를 사용했다.
- `uv sync --project agent --python 3.12 --locked`와 `uv sync --project game/server --python 3.12 --locked`로 설치했다. 기본 uv 캐시가 읽기 전용이라 첫 시도가 실패했고, `UV_CACHE_DIR`만 쓰기 가능한 경로로 지정한 뒤 두 설치가 성공했다. npm 설치용 캐시도 쓰기 가능한 경로를 사용했다.
- README대로 `PYTHONPATH`에 게임 서버와 해당 가상환경의 Python 3.12 패키지 경로를 추가했다. 모델 키를 해제한 상태에서 `agent/.venv/bin/python -m agent.app.play --game-db /tmp/muyeon/game.sqlite3 --npc-db /tmp/muyeon/private/npc.sqlite3 --live-gemini`를 실행하자 `GEMINI_API_KEY is required with --live-gemini`와 함께 종료 코드 1로 시작을 거부했다.
- `--live-gemini`를 빼고 실행하면 실제 제품 서버의 `GET /`와 첫 세션 조회가 HTTP 200을 반환했다. 무연리 광장에서 수사를 시작해 장소를 이동한 뒤 새로고침하자 같은 세션과 위치가 복원됐다. ‘새 조사’ 확인 시 `POST /api/session`이 HTTP 200을 반환했고 새 세션이 최초 위치, 도착 기록 1건, 초기 증거 1건으로 시작했다.

### 필수 검사와 B 결과 대조

B의 [PR #177](https://github.com/Agent-Project-2/agent-proj/pull/177)은 `f4fcaa1`을 기준으로 같은 설치·실행을 재현했다. [B 검증 기록 §5](final-verification-b.md)

| 명령                                                                                                                        | A 결과                                                                  | B 비교                                                   |
| --------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------- | -------------------------------------------------------- |
| `uv run --project agent --locked python -m pytest agent/tests -q`                                                           | 530 통과                                                                | 517 → 530. #184 모델 호출 상한, #181 접근 보호 검사 추가 |
| `uv run --directory game/server --locked python -m pytest -q`                                                               | 505 통과                                                                | 489 → 505. #175 증거 조회 권한, #176 약속 이행 검사 추가 |
| `npm --prefix game/client test`                                                                                             | 53 통과                                                                 | 52 → 53. #176 증거를 붙인 약속의 면담 양식 검사 추가     |
| `uv run --project agent --locked python scripts/check_npc_product.py`                                                       | 통과. 실제 제품 HTTP·MCP SDK·SQLite와 고정 모델의 Skills·약속 이행 확인 | 양측 통과                                                |
| `npm --prefix scripts ci`, `npm --prefix scripts run check`                                                                 | 통과                                                                    | 양측 통과                                                |
| `python -m ruff check --config scripts/pyproject.toml .`, `python -m ruff format --check --config scripts/pyproject.toml .` | 통과                                                                    | 양측 통과                                                |
| `node scripts/check-play-flow-b.mjs`                                                                                        | 최초 13개 통과 후 마지막 콘솔 검사 실패. 파비콘 추가 후 14개 통과       | B는 14개 통과                                            |

에이전트·서버·클라이언트 검사에서 실패와 건너뜀은 각각 0건이었다. Ruff는 에이전트 가상환경의 Python으로 실행했다.

### 파비콘 404 재현과 해결

Playwright의 Chromium 다운로드가 Cloud 네트워크에서 HTTP 403으로 차단됐다. 검증용 Playwright를 체크아웃 밖에 설치하고 별도 로더에서 시스템 Chromium의 실행 파일만 지정했다. 두 경로의 True 판정, 다른 기본 엔딩 3종, 세션 복원과 비허용 요청 거절은 통과했다. 마지막 콘솔 검사에서 시스템 Chromium이 자동으로 요청한 `/favicon.ico`의 404 한 건이 검출됐다. 실제 제품 서버와 B 고정 모델 서버에서 같은 오류를 재현했다. B 실행 당시의 Chromium 버전과 파비콘 요청 여부는 기록에서 확인할 수 없었다.

두 서버는 같은 `game/client` 정적 경로를 제공한다. 기존 태석 스프라이트에서 만든 32×32 아이콘 [`game/client/favicon.ico`](../game/client/favicon.ico)를 해당 경로에 추가했다. 두 서버의 `GET /favicon.ico`가 HTTP 200과 `image/vnd.microsoft.icon`을 반환했고 응답 본문은 아이콘 파일과 일치했다. 실제 제품 서버의 브라우저 스모크에서 신규 세션·이동·새로고침 복원·초기화와 콘솔 오류 0건을 확인했다. B 스크립트는 기존 조건 그대로 14개 항목을 모두 통과했고 콘솔 오류는 0건이었다. 변경 범위의 공통 품질 검사도 통과했다.

### 문서 점검과 미검증 범위

- 추적된 환경변수 예시의 Gemini·Groq 키 값은 비어 있었다. README와 추적 문서를 검색해 실제 API 키로 보이는 값을 발견하지 못했다. 환경변수 예시, 루트 README, 삽입 화면 4장에서 사건 정답은 발견되지 않았다. [개발자용 CASE 01 설계 문서](game-design/cases/case-01/README.md)에는 스포일러가 표시돼 있다.
- 실제 Gemini 응답·지연·비용, Windows/macOS 실행, 제품 서버 프로세스 재시작 후 복원은 미검증이다. #14·#17·#19는 README 필수 검사와 B 재현 스크립트가 포함하는 범위에서 확인했다. #182 배포 환경, 공동 승인, 기능 동결·제출 전 검증은 별도 범위다.
