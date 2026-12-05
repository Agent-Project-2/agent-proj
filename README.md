# AI 기반 적응형 사회 추리 게임

플레이어의 수사 방식이 주민의 기억·관계·행동에 영향을 주고, 서로 다른 단서를 따라 같은 사건의 진실을 찾는 PC 웹 추리 게임을 만든다. 현재 MVP 계획은 사건 1개·핵심 NPC 4명·장소 5곳이다.

목적·사용자·기능·완성 기준은 [PRD](PRD.md), 상태·권한·연동 조건은 [상세 기능·기술 요구사항](docs/technical-requirements.md), 작업 번호·이슈·일정은 [TodoList](TodoList.md), 코드와 협업 규칙은 [AGENTS.md](AGENTS.md)에서 확인한다.

| 검증 단계              | 확인 상태                                                                                                                                                                                                                                                                                                                           |
| ---------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 독립 기술 검증         | [PR #43](https://github.com/Agent-Project-2/agent-proj/pull/43)이 `main`에 병합됐다. 실제 Gemini 구조화 응답, 검증용 stdio MCP 조회·상태 변경, Harness Skill 로딩·적용을 확인했다. [실행 절차와 검증 결과](agent/runtime_validation/README.md)                                                                                      |
| Mock 및 독립 모듈 검증 | [PR #36](https://github.com/Agent-Project-2/agent-proj/pull/36)에 B(윤청우)의 조사·면담·세션 Mock이 있다. [PR #45](https://github.com/Agent-Project-2/agent-proj/pull/45) 브랜치에는 A(김민경)의 계약·Mock 초안과 해당 브랜치에 병합된 [PR #46](https://github.com/Agent-Project-2/agent-proj/pull/46)의 NPC 기억·복원 모듈이 있다. |
| 실제 게임 통합         | [#16 런타임 연결](https://github.com/Agent-Project-2/agent-proj/issues/16)과 [#17 전체 통합](https://github.com/Agent-Project-2/agent-proj/issues/17)의 검증이 남아 있다. 아래 명령은 저장소 품질 검사 절차를 안내한다.                                                                                                             |

## 개발·협업 상태

- A(김민경)는 AI·NPC·Skills·MCP 클라이언트와 NPC 도구를, B(윤청우)는 게임·디자인·UI·게임 도구와 MCP 서버 기반을 담당하는 안이다. 공통 서버 등록·권한·연동 계약은 함께 검토한다.
- 실행 안내 #18은 A(김민경)가 AI 설정·Skills·복구를, B(윤청우)가 게임 설치·실행·세션 초기화·검사를 작성하고 상대가 새 환경에서 재현한다. 각자의 실제 작성은 자신의 커밋·PR로 남긴다.
- [기여 기록](docs/contributions.md)은 A(김민경)의 최초 아이디어와 B(윤청우)의 초기 환경·문서 작성, 이후 공동 작업을 구분한다. [ADR 0001](docs/decisions/0001-collaboration-boundaries.md)에 채택 대기 사항을 적는다.
- 내부 일정은 12/13 중간 진행 상황 점검, 12/14 전체 통합, 12/17 기능 동결이다. 코드 제출은 12/20 23:59 KST, 발표는 12/23이다. 12/21 00:00 KST부터 기능 코드 커밋이 금지되며 README·발표 자료만 보완한다.

## 폴더 구조

```text
ai-detective-game/
├── .github/        # GitHub Actions와 PR 양식
├── game/           # B(윤청우) · 게임 시스템, UI, MCP 서버
├── agent/          # A(김민경) · NPC 에이전트, MCP 클라이언트, Agent Skills
├── shared/         # 공동(A·B) · 데이터와 API·MCP 계약
├── scripts/        # 공동(A·B) · 검사 스크립트와 개발 도구 설정
├── docs/           # 상세 요구사항·기여·협업 기록
│   ├── technical-requirements.md
│   ├── contributions.md
│   ├── meetings/   # 회의록
│   └── decisions/  # 의사결정 기록
├── AGENTS.md
├── PRD.md
├── TodoList.md
├── README.md
└── .gitignore
```

## 게임 실행 (B 작성 초안, #18 4-5)

B(윤청우)의 게임 서버(`game/server`)와 화면(`game/client`)을 설치·실행·초기화·검사하는 절차다. AI 환경변수·Skills·실패 복구 절차(4-4)는 A(김민경)가 작성하고, 두 절차는 상대가 새 환경에서 재현한다(4-6). 이 절차는 아래 명령을 깨끗한 체크아웃에서 실행해 확인했으며, 실제 NPC 응답(#10)과 에이전트 연동(#16)이 연결되기 전 상태다.

**현재 제공 기능**: 세션 생성·조회·초기화, SQLite 저장·복원, 이동·시간·이벤트, 규칙 기반 NPC 일정과 행동 검증(#7), 현장 조사·기록관 조회의 증거 획득과 단서 해금, 수첩의 연결·모순·추론 기록(#6), 최종 추리 판정과 기본 엔딩 4종(#15), 게임 MCP 서버(#12), 기본 화면 Mock(#24)과 수첩·최종 보고 화면(#13). 확정 아트(#24), NPC 응답(#10), NPC 자발적 증거 제공·진술 근거 채점(#16)과 적응형 엔딩 반응(#39)은 후속 작업이다.

### 1. 선행 조건

| 도구                             | 버전 | 용도                    |
| -------------------------------- | ---- | ----------------------- |
| [uv](https://docs.astral.sh/uv/) | 최신 | 게임 서버 의존성·실행   |
| Python                           | 3.12 | 게임 서버(uv가 준비)    |
| Node.js                          | 24   | 화면 테스트·저장소 검사 |
| Chromium 계열 브라우저           | 최신 | 화면 확인               |

### 2. 설치

저장소 최상위에서 실행한다. `--locked`는 `uv.lock`과 다른 버전을 설치하지 않는다.

```sh
uv sync --project game/server --locked
```

### 3. 실행

NPC 응답(#10)을 연결하기 전에는 Mock 응답기로 화면 흐름을 확인한다. 면담 답변 앞에 `[Mock 응답]`이 붙으며 실제 AI 응답이 아니다.

```sh
cd game/server
GAME_MOCK_RESPONDER=1 uv run --locked python -m app.main
```

**Windows(PowerShell)**: uv는 `winget install --id=astral-sh.uv -e`로 설치한다. 환경변수는 `$env:이름 = "값"`으로 주며 그 PowerShell 창에만 적용된다. 경로 구분자는 `/`도 그대로 쓸 수 있다.

```powershell
cd game/server
$env:GAME_MOCK_RESPONDER = "1"
uv run --locked python -m app.main
```

명령 프롬프트(cmd)에서는 `set "GAME_MOCK_RESPONDER=1"`을 먼저 실행한 뒤 같은 창에서 `uv run --locked python -m app.main`을 실행한다. 설정을 지우려면 PowerShell에서 `Remove-Item Env:GAME_MOCK_RESPONDER`를 실행한다. Windows 절차는 Linux에서 확인한 명령을 옮긴 것으로, Windows에서 직접 실행해 확인하지 않았다.

브라우저에서 `http://127.0.0.1:8000/`을 열면 시작 → 마을 지도 → 현장 조사 → 면담 → 수사 수첩 → 최종 보고로 이동할 수 있다. `GAME_MOCK_RESPONDER`를 주지 않으면 면담·증거 제시는 "주민이 대답하지 못했습니다"와 함께 다시 시도 버튼을 보여 주고 상태를 바꾸지 않는다.

| 환경변수              | 기본값                          | 설명                                                   |
| --------------------- | ------------------------------- | ------------------------------------------------------ |
| `HOST`                | `127.0.0.1`                     | 게임 서버 주소                                         |
| `PORT`                | `8000`                          | 게임 서버 포트                                         |
| `GAME_DB_PATH`        | `game/server/data/game.sqlite3` | 세션 저장 파일. HTTP·MCP 서버가 같은 파일을 쓸 수 있다 |
| `GAME_MOCK_RESPONDER` | 없음                            | `1`이면 고정 Mock 응답기 사용                          |
| `GAME_MCP_GRANTS`     | 없음(MCP 서버 필수)             | MCP 호출 토큰과 세션·역할 대응(아래 5절)               |

세션 파일(`*.sqlite3`)은 Git에 올리지 않는다. 게임 서버에는 API 키가 필요하지 않다.

### 4. 새 세션과 초기화

- **새 세션·이어가기**: 첫 접속 시 서버가 새 세션을 만들고 쿠키로 기억한다. 새로고침하거나 서버를 다시 시작해도 같은 브라우저는 "조사 이어가기"로 저장된 상태를 복원한다.
- **초기화**: 시작 화면·수첩·판정 결과 화면의 "새 조사"를 누르고 확인하면 같은 초기 조건(광장, 14:00)으로 새 세션을 시작한다. 이 브라우저의 이전 세션 기록은 저장 파일에서 지워지며 되돌릴 수 없다.
- **저장 파일 전체 삭제**: 서버를 먼저 끈 뒤 `GAME_DB_PATH` 파일과 같은 이름의 `-wal`·`-shm` 파일을 지운다. 실행 중에 지우면 쓰기가 `readonly database` 오류로 실패한다.

HTTP 경로는 다음과 같다. 계약은 [#5 공통 계약 초안](shared/contracts/npc/README.md)과 [게임 측 예시](shared/contracts/game/README.md)를 따른다.

| 경로                     | 설명                                                                                                                                      |
| ------------------------ | ----------------------------------------------------------------------------------------------------------------------------------------- |
| `GET /api/session`       | 쿠키의 세션을 복원하거나 새로 시작한다                                                                                                    |
| `POST /api/session`      | 같은 초기 조건으로 새 조사를 시작한다                                                                                                     |
| `POST /api/actions`      | `{sessionId, requestId, action}`을 검증해 `{result, state}`를 돌려준다. 최종 보고는 `submit_deduction` 행동이며 `verdict`를 함께 돌려준다 |
| `GET/POST /api/notebook` | 수첩 기록을 조회·추가한다. 본문은 MCP `add_investigation_record` 인자와 같다                                                              |
| `GET /api/deduction`     | 최종 보고 화면의 주장·선택지와 이미 내린 판정. 정답·근거 조합은 넣지 않는다                                                               |

### 5. 게임 MCP 서버

`game/server/app/mcp/server.py`는 게임 도구 `get_world_state`·`get_accessible_evidence`·`present_evidence`·`get_investigation_records`·`add_investigation_record`를 공식 MCP Python SDK(`mcp==2.3.0`, A의 `agent`와 같은 버전)의 stdio 서버로 제공한다(#12). 업무 규칙은 HTTP와 같은 `game_tools.py`·`GameSession`을 쓴다.

```sh
cd game/server
GAME_MCP_GRANTS='{"<8자 이상 토큰>": {"sessionId": "<세션 ID>", "role": "investigator"}}' uv run --locked python -m app.mcp.server
```

Windows PowerShell에서는 JSON을 작은따옴표로 감싸 환경변수에 넣는다.

```powershell
cd game/server
$env:GAME_MCP_GRANTS = '{"<8자 이상 토큰>": {"sessionId": "<세션 ID>", "role": "investigator"}}'
uv run --locked python -m app.mcp.server
```

- `<세션 ID>`는 같은 `GAME_DB_PATH`를 쓰는 HTTP 서버의 `GET /api/session` 응답의 `sessionId`다. NPC 역할은 `{"sessionId", "role": "npc", "npcId"}`로 준다.
- 클라이언트는 호출의 `_meta["agent-proj/game-grant"]`에 토큰을 넣는다. 결과 값은 `structuredContent`에 있고, 업무 거절은 `isError: true`다.
- 쓰기는 SQLite 잠금 트랜잭션으로 HTTP 서버와 직렬화한다. NPC 도구 등록(#14)과 토큰 발급 방식은 1-20 공동 결정 대상이다.

### 6. 테스트와 검사

```sh
cd game/server
uv run --locked python -m pytest
```

```sh
npm --prefix game/client test
```

서버 테스트는 실제 MCP 서버 프로세스를 stdio로 띄우는 검사(`test_mcp_server.py`)를 포함한다. 계약 예시와 서버 동작은 `test_contract_examples.py`가 비교하고, 서버와 공통 계약의 차이는 [서버·계약 차이 정리](shared/contracts/game/server-contract-gaps.md)에 있다. 저장소 공통 검사는 아래 [저장소 검사](#저장소-검사)를 따른다.

### 7. 문제 해결

| 증상                                             | 원인과 조치                                                                                                                                                               |
| ------------------------------------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `address already in use`                         | 같은 포트의 서버가 실행 중이다. 기존 서버를 끄거나 `PORT=8001`처럼 다른 포트를 쓴다                                                                                       |
| `uv.lock` 관련 설치 실패                         | 저장소 최상위에서 `uv sync --project game/server --locked`를 다시 실행한다. 잠금 파일을 직접 고치지 않는다                                                                |
| 면담에서 "주민이 대답하지 못했습니다"            | 응답기가 연결되지 않았다. 요청은 반영되지 않았다(`application: not_sent`). Mock 확인은 `GAME_MOCK_RESPONDER=1`로 다시 실행한다. 다시 시도는 같은 요청 ID로 보낸다         |
| "적용 여부를 확인하지 못했습니다"                | 연결이 끊겼거나 응답이 늦어 반영 여부를 모른다. 다시 시도나 같은 내용 재제출은 처음 요청 ID로 보내므로, 이미 반영됐다면 서버가 기존 결과를 돌려주고 두 번 반영하지 않는다 |
| "세션을 다시 연결해 주세요"                      | 다른 탭에서 새 조사를 시작해 세션이 바뀌었다. 다시 시도를 누르면 현재 세션을 불러온다                                                                                     |
| "조사 서버에 연결할 수 없습니다"                 | 서버가 꺼졌거나 주소가 다르다. 서버 실행 후 "다시 연결"을 누른다                                                                                                          |
| `readonly database`·`database is locked`         | 실행 중에 저장 파일을 지웠거나 다른 프로세스가 오래 잠갔다. 서버를 모두 끄고 다시 시작한다                                                                                |
| MCP 서버가 `GAME_MCP_GRANTS가 필요합니다`로 종료 | 5절의 형식으로 토큰을 준다. 토큰은 8자 이상, 역할은 `investigator` 또는 `npc`(`npcId` 필수)다                                                                             |

## 저장소 검사

Node.js 24와 Python 3.12를 사용한다. 저장소 최상위에서 다음 명령을 실행한다.

```sh
npm --prefix scripts ci
python -m pip install -r scripts/requirements-dev.txt
npm --prefix scripts run check
python -m ruff check --config scripts/pyproject.toml .
python -m ruff format --check --config scripts/pyproject.toml .
```
