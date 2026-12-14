# #14 실제 MCP 공동 검증: B 측 확인 기록

B(윤청우) 작성. TodoList 3-24~3-26(실제 MCP 호출의 전후 상태, 비허용 요청 거부, 중복 처리 방지) 중 게임 서버 쪽 확인 결과다. #14 공동 완료는 아래 A 측 확인과 양측 대조를 거쳐 함께 판단한다. 이 기록만으로 #14를 완료로 처리하지 않는다.

## 실행

기준 커밋은 main `91c5b1f`다. A의 [제품 실행](npc-product-runtime.md) 환경을 그대로 쓴다.

```sh
uv sync --project agent --locked
uv sync --project game/server --locked
export PYTHONPATH="$PWD/game/server:$PWD/game/server/.venv/lib/python3.12/site-packages"
unset GEMINI_API_KEY GOOGLE_API_KEY GROQ_API_KEY
agent/.venv/bin/python scripts/check_mcp_joint_b.py
```

`scripts/check_mcp_joint_b.py`는 A의 제품 조립(`agent.app.play.product_app`), 실제 HTTP 라우트, 공식 MCP SDK, CASE 01 원본과 실제 SQLite를 사용한다. 모델은 모든 판단을 보류하는 고정 함수다. NPC가 스스로 상태를 바꾸지 않게 해서, 호출 전후 상태 차이가 검사한 MCP 호출에서만 생기도록 했다. 외부 모델 호출은 0회다.

## 결과 (2026-12-11, 18건 통과)

| TodoList | 확인 항목                                                                                                                                                                                            | 결과 |
| -------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ---- |
| 3-24     | 필수 NPC 도구(`get_npc_memory`·`get_relationship`·`send_message`)와 `request_npc_action` 등록, 세션별 주체 grant 5개                                                                                 | 통과 |
| 3-24     | NPC 이동(clinic→cafe): 이동한 주민의 위치, 새 이벤트 1건과 `causationEventId` 연결 반영. 다른 주민 위치·확보 증거·사건 원본 불변, `get_action_result` `found`                                        | 통과 |
| 3-26     | 같은 `requestId`·같은 입력 재전송: `replayed`, 같은 `eventId`, 상태·이벤트 순번 불변                                                                                                                 | 통과 |
| 3-26     | 같은 `requestId`·다른 입력: `REQUEST_CONFLICT`                                                                                                                                                       | 통과 |
| 3-26     | 같은 `requestId`를 다른 도구(`send_message`)에 사용: `REQUEST_CONFLICT`                                                                                                                              | 통과 |
| 3-26     | 중복 키는 주체별로 나뉜다. 다른 주민(여진)이 같은 `requestId`로 유효한 이동(archive→cafe)을 요청하면 `replayed` 없이 새 `eventId`로 실행되고, 두 주체의 `get_action_result`가 각자의 결과를 돌려준다 | 통과 |
| 3-25     | 사건에 없는 장소로 이동: `INVALID_REQUEST`                                                                                                                                                           | 통과 |
| 3-25     | 조사관의 NPC 행동 요청, grant 없음, 위조 grant: `FORBIDDEN`                                                                                                                                          | 통과 |
| 3-25     | 조사관의 NPC 기억 조회, 다른 주민의 기억 조회: `FORBIDDEN`                                                                                                                                           | 통과 |
| 3-25     | 보유자가 아닌 주민의 자료 제공(선우의 E08), 미지원 만남 요청: `UNAVAILABLE`                                                                                                                          | 통과 |
| 3-25     | 미확보 증거 조회: `EVIDENCE_NOT_ACQUIRED`                                                                                                                                                            | 통과 |
| 3-25     | 사건 진실을 바꾸는 도구가 없다. 등록되지 않은 도구 호출은 `unknown_tool`                                                                                                                             | 통과 |
| 3-25     | 조사관 세계 상태 조회에 사건 진실 필드가 없다                                                                                                                                                        | 통과 |
| 3-25     | 새 세션을 만든 뒤 이전 세션의 grant 제거: `FORBIDDEN`                                                                                                                                                | 통과 |

모든 거부 호출은 호출 전후의 공개 상태, 이벤트 순번, 주민 위치, 확보 증거, 메모리의 사건 정의를 비교해 바뀌지 않았음을 확인했다.

## 추가 (2026-12-14, 19건 통과)

[#14 A 답변 1번 안](https://github.com/Agent-Project-2/agent-proj/issues/14#issuecomment-7678453482)을 반영한 PR #175 브랜치에서 같은 스크립트에 NPC 증거 조회 범위 확인 1건을 더했다. 기존 18건도 그대로 통과했다.

| TodoList | 확인 항목                                                                                                                                                                                                                                 | 결과 |
| -------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ---- |
| 3-25     | 실제 MCP로 NPC가 `get_accessible_evidence`를 부르면 해원은 자기 자료 E08·E15만, 선우는 E09 두 발췌를 본다. 조사관만 확보한 E01은 보이지 않다가 태석에게 제시한 뒤 태석에게만 보이고 해원은 `EVIDENCE_NOT_ACQUIRED`다. 조회 전후 상태 불변 | 통과 |

## A 측 확인과 공동 대조가 필요한 항목

- **A 측 확인 (#14 A 항목)**: 실제 게임 환경에서 승인 이벤트를 받은 뒤 NPC 기억·관계 반영, 재처리·복원 때 기억 중복 반영 방지, 비밀 비노출. A의 `scripts/check_npc_product.py`는 E04 전달 수신 기억과 관계 조회를 확인한다. 같은 이벤트 재전달 때 기억이 늘지 않는지는 이 기록에서 확인하지 않았다.
- **공동 대조**: 같은 커밋에서 두 스크립트를 함께 실행하고, 하나의 흐름(MCP 호출 → 서버 승인·이벤트 → NPC 상태 반영)에서 게임 이벤트와 NPC 체크포인트를 대조한다.
- **이 기록의 범위 밖**: 실제 모델 실행, `request_meeting`과 E09 발췌별 자발적 제공(#16에서 A가 12/11 1번 안에 동의, B 구현 예정), 구조화 MCP 면담.
