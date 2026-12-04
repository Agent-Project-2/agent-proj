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

## 게임 서버 실행 (#7 진행 중)

B(윤청우)의 게임 서버는 `game/server`에 있다. 세션 생성·조회·초기화, SQLite 저장·복원, 이동·시간·이벤트, 규칙 기반 NPC 일정과 행동 검증, 현장 조사·기록관 조회의 증거 획득과 단서 해금, 수첩의 연결·모순·추론 기록(#6), 최종 추리 판정과 기본 엔딩 4종(#15)을 제공한다. `game/client`의 기본 화면 Mock(#24)과 수첩·최종 보고 화면(#13)을 같은 주소에서 제공한다. 확정 아트(#24), NPC 응답(#10), NPC 자발적 증거 제공·진술 근거 채점(#16)과 적응형 엔딩 반응(#39) 연동은 후속 작업이다. [uv](https://docs.astral.sh/uv/)와 Python 3.12가 필요하다.

```sh
uv sync --project game/server --locked
cd game/server
uv run --locked python -m pytest
uv run --locked python -m app.main
```

NPC 응답(#10)을 연결하기 전 화면 흐름은 `GAME_MOCK_RESPONDER=1 uv run --locked python -m app.main`으로 확인한다. 면담 답변 앞에 `[Mock 응답]`이 붙으며 실제 AI 응답이 아니다. 브라우저에서 `http://127.0.0.1:8000/`을 열면 시작 → 마을 지도 → 현장 조사 → 면담 → 수사 수첩으로 이동할 수 있다. 화면 함수 테스트는 저장소 최상위에서 `npm --prefix game/client test`로 실행한다(Node.js 24).

기본 주소는 `http://127.0.0.1:8000`이고 `HOST`·`PORT`·`GAME_DB_PATH`(기본 `game/server/data/game.sqlite3`)로 바꿀 수 있다. `GET /api/session`은 쿠키의 세션을 복원하거나 새로 시작하고, `POST /api/session`은 같은 초기 조건으로 새 조사를 시작하며, `POST /api/actions`는 `{sessionId, requestId, action}`을 검증해 `{result, state}`를 돌려준다. 최종 보고는 같은 경로의 `submit_deduction` 행동이며 판정 결과 `verdict`를 함께 돌려준다. `GET/POST /api/notebook`은 수첩 기록을 조회·추가하고(본문은 MCP `add_investigation_record` 인자와 같다), `GET /api/deduction`은 최종 보고 화면의 주장·선택지와 이미 내린 판정을 돌려준다. 선택지에는 정답·근거 조합을 넣지 않는다. 계약은 [#5 공통 계약 초안](shared/contracts/npc/README.md)을 따른다.

`game/server/app/mcp/game_tools.py`는 게임 MCP 도구 `get_world_state`·`get_accessible_evidence`·`present_evidence`·`get_investigation_records`·`add_investigation_record`의 계약 Mock이다(#5 1-19, #6 2-3). MCP 전송 없이 계약 `Call`을 받아 같은 세션 규칙으로 `Result`를 돌려준다.

`game/server/app/mcp/server.py`는 이 도구들을 공식 MCP Python SDK(`mcp==2.3.0`, A의 `agent`와 같은 버전)의 stdio 서버로 제공한다(#12). 호출 주체는 서버를 띄울 때 받은 `GAME_MCP_GRANTS`(`{토큰: {"sessionId", "role": "investigator"|"npc", "npcId"?}}`)와 호출의 `_meta["agent-proj/game-grant"]` 토큰으로 정한다. 결과 값은 `structuredContent`에 담고, 업무 거절은 `isError: true`로 표시한다. HTTP 서버와 같은 `GAME_DB_PATH`를 쓰며, 쓰기는 SQLite 잠금 트랜잭션으로 프로세스 사이에서 직렬화한다. NPC 도구 등록(#14)과 토큰 발급 방식은 1-20 공동 결정 대상이다.

````sh
cd game/server
GAME_MCP_GRANTS='{"<8자 이상 토큰>": {"sessionId": "<세션 ID>", "role": "investigator"}}' uv run --locked python -m app.mcp.server
``` 계약 예시와 서버 동작은 `game/server/tests/test_contract_examples.py`가 비교하고, 서버와 공통 계약의 차이는 [서버·계약 차이 정리](shared/contracts/game/server-contract-gaps.md)에 있다.

## 저장소 검사

Node.js 24와 Python 3.12를 사용한다. 저장소 최상위에서 다음 명령을 실행한다.

```sh
npm --prefix scripts ci
python -m pip install -r scripts/requirements-dev.txt
npm --prefix scripts run check
python -m ruff check --config scripts/pyproject.toml .
python -m ruff format --check --config scripts/pyproject.toml .
````
