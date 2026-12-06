# #81 NPC 상태 MCP 도구 인계

## 구현 기준

- #81의 초기 독립 검증은 원격 `main` `00ac9aa`와 `case-01-draft-1` 계약 예시를 사용했다. #9·#11의 상태와 승인 이벤트 처리를 재사용했다. PR #68·#72는 병합됐고, #48의 PR #90은 당시 열려 있었다. 도구 모듈에는 심문 응답기와 Skills 의존성이 없다.
- #77의 현재 검증은 `case-01-draft-2`에서 윤해원(`haewon`)의 승인된 E04 전달과 이선우(`seonwoo`)의 수신 상태를 확인한다. 두 방향의 관계와 인증 주체를 구분한다. 신규 저장은 NPC 스냅샷 형식 2를 쓰고 이전 사건 버전의 저장본은 재생 전에 거부한다. [전환 인계](game-design/cases/case-01/contract-handoff.md#77-전환-후속-인계)
- A(김민경, `gimyang9`)가 범위와 구현 계획을 승인했다. Codex가 도구 구현, Mock 검증과 인계 기록 작성을 보조했다. B의 서버 구현·공동 검토 근거는 #82 및 #14에서 기록한다.

## B #82 서버 연결

| 경계             | 연동 방법                                                                                                                                                                                                                                                                                                                                                                                                                                                   |
| ---------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 수신 시          | 공통 `mcp.schema.json`의 `Call`에서 `NPC_TOOL_NAMES`에 해당하는 세 도구의 인자 정의를 사용한다. B 호스트가 인증한 세션의 `NpcSession`에 `NpcTools`를 연결한다. 인증된 NPC의 `NpcPrincipal(session_id, npc_id)`를 전달하고 NPC가 아닌 주체는 `None`으로 거부할 수 있다.                                                                                                                                                                                      |
| 도구 호출        | `NpcTools.call_npc_tool(principal, call)`은 현재 내부 `{name, outcome}`을 반환한다. 기억은 `{memories}`, 관계는 `{relationship}`, 정보 전달은 `WriteReceipt`다. 알려진 도구의 잘못된 인자는 `INVALID_REQUEST`이며, 미등록 이름은 현재 #68의 프로토콜 거부 경로에서 처리한다. #68 방식에서는 값 또는 오류를 `structuredContent`에 싣고 거절·실패에 `isError`를 설정한다.                                                                                     |
| 공유 후보        | `share_candidates(principal, cause_id)`는 인증된 발신자·세션·원인 사건에 허용된 후보를 제공한다. A는 수신자·출처·발췌 세 필드를 대조하고 #11의 세션 내 전달 이력으로 필터링한다. 대상이 위치에 있는지, 실제 발췌와 수신 권한이 유효한지는 승인 시 B가 재검증한다.                                                                                                                                                                                           |
| 쓰기 요청        | `request_share(principal, args, may_share)`는 현재 호출의 동기 호스트 함수다. 세션·주체·결과 접근 권한 확인과 기존 요청 판별 뒤, 신규 요청에만 `may_share()`를 평가한다. 거짓이면 거절한다. 이 순서를 지켜야 이미 적용된 공유를 재시도할 때, 소진된 후보 때문에 원래 승인 결과가 사라지지 않는다. B가 실행 조건을 검증하고 승인 이벤트와 receipt를 기록한다. 확인된 `not_sent`는 유지하며, 타임아웃이나 receipt 형식·요청 ID 오류는 `unknown`으로 반환한다. |
| 승인 이벤트 전달 | 기록된 `SharedInformationEvent`를 신뢰된 호스트가 `NpcTools.apply_approved_share(event, relationship_signals=...)`에 세션 순서대로 전달한다. receipt가 먼저 도착해도 기억은 그대로다. #9·#11 상태 모듈이 원출처·직전 발신자를 보존하고, 재처리·재전파와 관계 효과 중복을 막는다. 동일 이벤트를 재시도할 때는 동일한 검증 관계 신호를 사용한다.                                                                                                              |

현재 에이전트 반환값에는 운영 `contractVersion`을 붙이지 않는다. 공통 스키마 반영 이후 전송 매핑에서 대조한다. 관계가 조회되지 않으면 기존 `NpcSession.get_relationship()`의 `FORBIDDEN`을 사용한다. 기존 계약 Mock은 `null`도 허용하므로 최종 부재 응답은 #76에서 정한다. 현재 `WriteReceipt`는 승인 결과에만 `replayed`를 허용한다. 거절 재생, 최종 오류 우선순위와 봉투는 #76~#80에서 양측 예시와 맞춘다. B 호스트의 ID·사건 버전은 #79, 운영 grant 발급과 E09 발췌·권한은 해당 계약·게임 작업에서 연결한다.

[게임 서버 전송 매핑](../game/server/app/mcp/server.py) · [MCP 스키마](../shared/contracts/npc/schemas/mcp.schema.json) · [#76](https://github.com/Agent-Project-2/agent-proj/issues/76) · [#82](https://github.com/Agent-Project-2/agent-proj/issues/82)

## A #16 클라이언트와 이벤트 소비

- Skill에는 인증 주체에 허용된 문맥과 후보만 넘긴다. 호스트가 제안 검증 후 호출 인자, 주체 grant, 요청 ID를 조립한다. 수사 도구와 이동·증언 요청은 각 서버 도구 계약을 따른다.
- 승인·규칙 거절이 확정된 요청은 종결한다. 적용 전 실패로 확인된 `not_sent`는 같은 경로·입력·ID로 제한 재시도한다. `unknown`은 `get_action_result`로 확인하고 `pending`·`unconfirmed` 중에는 새 ID로 다시 쓰지 않는다. 공개 `STALE_STATE` 이후에는 상태를 새로 읽고 재판단해 새 ID를 부여한다. 결과 조회와 호출 예산은 #16에서 연결한다.
- receipt는 실행 결과 확인용이다. 수신 상태 변경과 판단 재실행 제어에는 승인 이벤트를 사용한다. 새 기억 추가가 없다는 `False`를 이벤트 처리 실패나 관계 변화 여부로 해석하지 않는다. NPC 호스트는 자기 저장소에 상태와 `scannedThroughSequence`를 함께 기록하고, 커서 복원·이벤트 재생·지연 응답 차단을 #7·#16 연동에서 검증한다. 커서와 내부 순번은 모델 문맥에 넣지 않는다.

[승인 전달 예시](../shared/contracts/npc/examples/case-01-npc.json) · [NPC 관계·기억 인계](npc-social-state-handoff.md) · [#16](https://github.com/Agent-Project-2/agent-proj/issues/16)

## 재현

Python 3.12와 에이전트 잠금 의존성을 사용한다. 테스트가 만드는 서버 대역은 공통 예시의 승인과 메모리 요청 기록만 다루고, 기억·관계·JSON 복원은 실제 NPC 상태 모듈로 실행한다.

```sh
uv run --project agent --locked python -m pytest agent/tests/test_npc_tools.py -q
uv run --project agent --locked python -m pytest agent/tests -q
npm --prefix scripts run check
python -m ruff check --config scripts/pyproject.toml .
python -m ruff format --check --config scripts/pyproject.toml .
```

초기 #81 검증은 Python 3.12.14, pytest 9.2.0, Node.js 24.22.3에서 신규 도구 테스트 34개, NPC 상태·관계·계약 Mock을 포함한 집중 테스트 148개, 전체 에이전트 회귀 326개가 통과했다. 최종 실행의 실패·건너뜀은 0개였다. 전체 회귀는 기존 검증용 MCP stdio 자식 프로세스 통신이 가능한 환경에서 모델 API 환경변수를 제거하고 실행했다. 저장소 npm·Ruff와 diff 검사도 통과했다. 실제 게임 MCP 서버에 NPC 도구를 등록해 검증하는 일은 #14 공동 작업에서 확인한다.
