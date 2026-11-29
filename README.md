# AI 기반 적응형 사회 추리 게임

플레이어의 수사 방식이 주민의 기억·관계·행동에 영향을 주고, 서로 다른 단서를 따라 같은 사건의 진실을 찾는 PC 웹 추리 게임을 만든다. 현재 MVP 계획은 사건 1개·핵심 NPC 4명·장소 3곳이다.

목적·사용자·기능·완성 기준은 [PRD](PRD.md), 상태·권한·연동 조건은 [상세 기능·기술 요구사항](docs/technical-requirements.md), 작업 번호·이슈·일정은 [TodoList](TodoList.md), 코드와 협업 규칙은 [AGENTS.md](AGENTS.md)에서 확인한다.

> 무연리 사건 01의 현장 조사와 심문 화면은 로컬 목업으로 실행할 수 있다. 실제 게임 서버와 NPC 에이전트 연동은 후속 작업이다. 역할·일정 등 협업 개선안은 팀 검토·최종 채택 전이다.

## 개발·협업 상태

- A는 AI·NPC·Skills·MCP 클라이언트와 NPC 도구를, B는 게임·디자인·UI·게임 도구와 MCP 서버 기반을 담당하는 안이다. 공통 서버 등록·권한·연동 계약은 함께 검토한다.
- 실행 안내 #18은 A가 AI 설정·Skills·복구를, B가 게임 설치·실행·세션 초기화·검사를 작성하고 상대가 새 환경에서 재현한다. 각자의 실제 작성은 자신의 커밋·PR로 남긴다.
- [기여 기록](docs/contributions.md)은 A의 최초 아이디어와 B의 초기 환경·문서 작성, 이후 공동 작업을 구분한다. [ADR 0001](docs/decisions/0001-collaboration-boundaries.md)에 채택 대기 사항을 적는다.
- 내부 MVP 동결은 12/13, 코드 제출은 12/20 23:59 KST, 발표는 12/23이다. 12/21 00:00 이후 기능 코드 커밋은 금지되며 README·발표 자료만 보완한다.

## 폴더 구조

```text
ai-detective-game/
├── .github/        # GitHub Actions와 PR 양식
├── game/           # 팀원 B · 게임 시스템, UI, MCP 서버
├── agent/          # 팀원 A · NPC 에이전트, MCP 클라이언트, Agent Skills
├── shared/         # 공동 · 데이터와 API·MCP 계약
├── scripts/        # 공동 · 검사 스크립트와 개발 도구 설정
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

## 무연리 조사 목업

Node.js 24에서 저장소 루트의 `node game/mock/server.mjs`를 실행하고 <http://127.0.0.1:3000/>을 연다. 시작 화면에서 수사를 시작해 마을 기록관으로 이동한다. 전화 회신철을 조사한 뒤 광장의 강도현에게 19시 통화 기록을 제시하면, 수첩의 면담 기록에 자백 시각과 통화 시각이 나란히 표시된다.

지도에서 장소 다섯 곳을 방문할 수 있다. 현장 좌우를 보려면 포인터를 화면 끝에 두거나 현장에 키보드 초점을 맞춰 방향키를 누른다. 새로고침하면 같은 브라우저의 진행을 이어간다. 수첩에서 **새 조사**를 확인하거나 목업 서버를 다시 시작하면 기록이 초기화된다.

기본 목업은 NPC별 행동·증거·사건 시각을 기록한다. 응답 연결을 시험할 때는 저장소 밖의 JSON 파일 경로를 `MUYEON_DIALOGUE_FILE`로 지정해 서버를 실행한다. JSON은 주민 ID와 행동 종류 순으로 조회하며 증거 제시는 증거 ID를 한 단계 더 사용한다. 형식과 권한·재시도 동작은 `node --test game/client/tests/*.test.mjs`로 검사한다.

## 저장소 검사

Node.js 24와 Python 3.12를 사용한다. 저장소 최상위에서 다음 명령을 실행한다.

```sh
npm --prefix scripts ci
python -m pip install -r scripts/requirements-dev.txt
npm --prefix scripts run check
python -m ruff check --config scripts/pyproject.toml .
python -m ruff format --check --config scripts/pyproject.toml .
```
