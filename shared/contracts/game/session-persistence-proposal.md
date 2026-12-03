# 게임 상태와 NPC 상태의 함께 저장·복원 제안

> 상태: B(윤청우) 제안, A(김민경) 검토 전. 합의 전까지 게임 서버 동작은 바꾸지 않는다. 합의되면 결론을 #5 회의록·ADR에 연결하고 이 문서를 확정본으로 고친다.

관련 이슈: #5(공통 계약·실행 방식, TodoList 1-20), #7(게임 세션 저장·복원, 2-5·2-8), #9·#14(NPC 저장과 기억 반영)

## 1. 현재 구현 (사실)

| 구분      | 게임 서버(B, `game/server`)                                                                         | NPC 모듈(A, `agent/app/npc/state.py`)                                                                                                                                 |
| --------- | --------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 저장 형식 | `GameSession.to_snapshot()` · `snapshotVersion` 1 · `sessionId`·`caseId`·`caseVersion`·`state`      | `NpcSession.snapshot()` · `snapshotVersion` 2(v1 복원 지원) · `sessionId`·`caseId`·`caseVersion`·관계 정책·시드 버전·`legacyThroughSequence`·`lastSequence`·`entries` |
| 저장 위치 | SQLite `sessions` 표 한 행(`session_id`, `case_id`, `case_version`, `snapshot`, `updated_at`)       | 저장 위치 없음. docstring에 "#7이 세션 커서와 함께 원자적으로 저장할 비공개 JSON"으로 적혀 있다.                                                                      |
| 처리 단위 | 요청마다 잠금 안에서 `load → act → save`. `failed` 결과는 저장하지 않으므로 메모리 변경은 버려진다. | `apply_game_event(event, observations, relationship_signals)`가 한 이벤트를 원자적으로 반영. 같은 `eventId`·같은 입력은 무시, 다른 입력은 `REQUEST_CONFLICT`.         |
| 순서      | 이벤트 ID `ev-N`. `sequence`·`recordedAt` 필드 없음. 계약의 `GameEvent` 형식이 아니다.              | `sequence`가 마지막 처리 위치보다 커야 한다(`STALE_STATE`). 효과 없는 이벤트를 건너뛴 빈 번호는 허용한다.                                                             |
| 복원 검증 | 버전·사건 버전이 다르면 저장본을 버리고 새 세션을 시작한다.                                         | `restore(snapshot, session_id, case_version)`가 세션·사건 버전을 확인하고 journal을 다시 적용해 원본과 같은지 대조한다.                                               |

## 2. 제안

### 2-1. 버전은 각자 유지하고, 같은 SQLite 파일의 다른 표에 둔다

게임 저장본 v1의 형식은 바꾸지 않는다. NPC 저장본은 A의 v2를 그대로 담는다. 한쪽 형식이 바뀌어도 다른 쪽 버전을 올릴 필요가 없다.

```sql
CREATE TABLE IF NOT EXISTS npc_sessions (
    session_id TEXT PRIMARY KEY REFERENCES sessions(session_id) ON DELETE CASCADE,
    snapshot_version INTEGER NOT NULL,
    last_sequence INTEGER NOT NULL,
    snapshot TEXT NOT NULL,
    updated_at TEXT NOT NULL
)
```

- 게임 서버는 NPC 저장본을 **열어 보지 않는 JSON**으로 다룬다. A가 이미 정의한 최상위 값 `snapshotVersion`·`sessionId`·`caseVersion`·`lastSequence`만 일관성 확인에 읽는다.
- NPC 저장본의 형식과 이전 버전 변환(v1 → v2)은 A가 맡는다. 표·트랜잭션·호출 순서는 B가 맡는다.

### 2-2. 한 요청의 결과는 두 저장본을 한 트랜잭션으로 저장한다

요청 하나를 처리하는 순서(게임 서버의 기존 잠금 안):

1. `sessions`와 `npc_sessions`를 읽어 `GameSession.from_snapshot`, `NpcSession.restore`로 복원한다.
2. `GameSession.act`로 규칙을 검증하고 게임 이벤트를 만든다.
3. 이번 요청에서 새로 생긴 이벤트 가운데 NPC에 영향이 있는 것만 계약 `GameEvent`로 바꾸고, 서버가 확인한 관찰(observations)과 함께 `apply_game_event`에 순서대로 넘긴다.
4. 두 저장본을 **같은 SQLite 트랜잭션**으로 저장한다.

- 3단계에서 `ContractError`가 나면 요청 전체를 `failed`로 처리하고 두 저장본 모두 저장하지 않는다. `apply_game_event`는 계약 위반에서만 실패하므로, 게임 이벤트만 남기고 NPC 반영을 미루는 것보다 즉시 드러내는 편이 디버깅에 낫다.
- 지금처럼 `failed`는 저장하지 않고, 규칙 거절(`rejected`)은 receipt를 저장한다. 규칙 거절에는 NPC 이벤트가 없으므로 NPC 저장본은 그대로 다시 쓴다.
- LLM 응답 생성(responder)은 이 순서와 별개다. 응답 생성 실패가 NPC 저장본을 바꾸지 않는다.

### 2-3. 게임 이벤트에 순번을 붙이고, NPC 처리 위치와 맞춘다

- 게임 이벤트에 `sequence`를 추가한다. 기존 `eventId`는 `ev-N`을 유지하고 `sequence = N`으로 둔다. 세션 안에서 1부터 늘어나고 되돌아가지 않는다.
- 계약 `GameEvent`로 바꿀 때 `recordedAt`·`causationEventId`·`payload`를 채우는 어댑터는 B가 만든다([PR #56](https://github.com/Agent-Project-2/agent-proj/pull/56)의 `server-contract-gaps.md` 2절 GameEvent 항목과 같은 작업).
- 저장할 때 다음 불변식을 확인한다. 어긋나면 저장하지 않는다.
  - `npc.lastSequence ≤ 게임의 마지막 sequence`
  - NPC 저장본의 `sessionId`·`caseVersion`이 게임 저장본과 같다.

### 2-4. 복원 규칙

| 상황                                                             | 처리                                                                                          |
| ---------------------------------------------------------------- | --------------------------------------------------------------------------------------------- |
| 두 저장본이 모두 있고 검증 통과                                  | 그대로 복원한다.                                                                              |
| 게임 저장본이 없음                                               | 지금처럼 새 세션을 시작한다. 남은 NPC 행은 함께 지운다.                                       |
| 게임 저장본은 정상인데 NPC 저장본이 없거나 `restore`가 오류를 냄 | 저장본 전체를 복원 불가로 보고 새 세션을 시작한다. 한쪽만 복원해 상태가 어긋나는 것을 막는다. |
| 사건 버전이 다름(예: draft-1 저장본을 draft-2 서버에서 엶)       | 두 저장본을 함께 버리고 새 세션을 시작한다. 사건 버전 변경(7번 안건)과 같은 규칙이다.         |
| `npc.lastSequence`가 게임의 마지막 순번보다 큼                   | 손상으로 보고 새 세션을 시작한다.                                                             |

게임 이벤트를 다시 재생해 NPC 상태를 다시 만드는 복구는 MVP에서 하지 않는다. 관찰 투영을 매번 똑같이 재현해야 해서 범위가 커지기 때문이다. 한 트랜잭션 저장이면 이 상황이 생기지 않는다.

### 2-5. 새 조사·초기화

`POST /api/session`은 이전 세션의 두 행을 한 트랜잭션으로 지우고, `GameSession.new`와 `NpcSession(session_id, case_version)`을 함께 만들어 저장한다. 시작 이벤트(도착·파견 서류 인계)는 NPC에 영향이 없으므로 NPC 처리 위치는 0에서 시작한다.

### 2-6. 실행 방식에 대한 전제

이 제안은 게임 서버 프로세스 안에서 A의 `NpcSession`을 라이브러리로 호출한다고 가정한다. 게임 서버는 공개 메서드(`NpcSession(...)`·`restore`·`snapshot`·`apply_game_event`)만 쓰고 내부 자료구조에 의존하지 않는다.

#5에서 에이전트를 별도 프로세스로 두기로 하면, 에이전트가 이벤트를 반영한 뒤 새 NPC 저장본을 응답으로 돌려주고 게임 서버가 같은 표에 저장하는 방식으로 바꾼다. 저장 위치와 원자성 규칙은 그대로 유지된다.

## 3. A(김민경)가 확인해 주셨으면 하는 사항

1. 게임 서버 프로세스 안에서 `NpcSession`을 호출하는 전제(2-6)가 #5의 실행 방식 구상과 맞는지
2. NPC 저장본이 깨졌을 때 재생 복구 없이 새 세션을 시작하는 정책(2-4)이 괜찮은지
3. 요청마다 `restore`로 journal을 다시 적용하는 비용이 MVP 이벤트 수에서 괜찮은지. 아니면 메모리에 세션을 두고 저장만 하는 방식을 원하시는지
4. 관찰(누가 무엇을 직접 경험했는지)을 게임 서버가 위치·공개 범위로 만들어 넘기는 경계와, 관찰이 필요한 게임 이벤트 유형 목록
5. NPC에 영향이 없는 이벤트는 넘기지 않고 순번을 건너뛰어도 되는지(docstring상 허용으로 이해함)
6. 관계 신호(`VerifiedRelationshipSignal`)를 어느 쪽에서 만들지. 서버가 검증한 행동 결과에서 만든다면 B가 만들고, NPC 판단 결과에서 나온다면 A의 로직이 만든 것을 서버가 검증한다.

## 4. 합의 후 작업

| 담당      | 작업                                                                                                                    | TodoList |
| --------- | ----------------------------------------------------------------------------------------------------------------------- | -------- |
| B(윤청우) | `npc_sessions` 표, 한 트랜잭션 저장, 게임 이벤트 `sequence`와 `GameEvent` 어댑터, 복원 규칙 2-4, 새 조사 시 함께 초기화 | 2-5·2-8  |
| A(김민경) | 저장본 형식·버전 변환 유지, 관찰·관계 신호 입력 조건 확인, 필요하면 공개 메서드 보완                                    | #9·#14   |
| 공동      | Mock으로 저장·복원·재전송 시나리오를 함께 실행해 결과를 기록                                                            | 1-20·2-8 |

검증 시나리오:

- 저장 중 오류를 일으키면 두 저장본 모두 이전 상태로 남는다.
- 서버를 다시 시작한 뒤 쿠키로 재접속하면 게임 상태와 NPC 기억·관계가 모두 같다.
- 같은 요청을 다시 보내면 `replayed`만 돌아오고 NPC 기억이 두 번 쌓이지 않는다.
- 새 조사를 시작하면 두 저장본이 함께 초기화된다.
- 사건 버전이 다른 저장본은 두 쪽 모두 버려진다.
