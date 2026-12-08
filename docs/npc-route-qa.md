# #19 신뢰·압박 경로 사전 QA

담당 A(김민경, `gimyang9`) · 검증 기준 `main` `dd56553` · CASE 01 `case-01-draft-2`, 계약 v1.

## 실행 결과

Debian 13, Python 3.12.14, 잠금 의존성을 사용했다. 에이전트 485개(91.52초), 서버 판정·엔딩 69개(3.14초), 경로 계측 3개(2.24초)가 각각 통과했다. 이번 외부 LLM 호출과 브라우저 플레이는 각각 0회다.

| 검증 범위           | 확인 결과                                                                                                                                                                                                                                                                                  | 재현 근거                                                                                                                                                                                                                                                                            |
| ------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| 독립 상태·도구      | 기억의 직접·수신 출처, 시점과 공개 범위를 보존한다. 동일 이벤트 재생과 재전파를 차단하고 방향별 관계를 조회한다. 타 NPC·타 세션 조회, 비공개 출처 공유와 허용되지 않은 쓰기는 거절된다. 승인 이벤트 수신 전에 쓰기 응답만으로 기억을 갱신하지 않는다.                                      | [상태](../agent/tests/test_npc_state.py), [관계](../agent/tests/test_npc_relationships.py), [도구](../agent/tests/test_npc_tools.py)                                                                                                                                                 |
| 고정 모델·계약 Mock | 같은 이벤트·후보에서 압박 10은 E04 공유를 요청하고 압박 80은 보류한다. 별도 Skill 비교에서 신뢰만 낮춰도 보류한다. 승인 수신 전후에는 수신 기억 유무에 따라 보류에서 면담 요청으로 바뀌며 재생 시 추가 요청은 없다.                                                                        | [런타임](../agent/tests/test_npc_runtime.py), [Skills](../agent/tests/test_game_skills.py)                                                                                                                                                                                           |
| E09 계약 Mock       | 자발적 제공의 허용 발췌만 공개하고, 공식 조회는 선행 기록 확인 뒤 같은 수첩 항목에 두 발췌를 모은다. 미보유·미승인 발췌와 잘못된 상대·위치는 거절한다.                                                                                                                                     | [E09 검증](../agent/tests/test_e09_contract.py), [PR #119](https://github.com/Agent-Project-2/agent-proj/pull/119)                                                                                                                                                                   |
| 장애·예산           | 타임아웃·비정상 출력은 안전 대사 또는 보류로 이어진다. 일상 이동의 모델 호출은 0회다. 이벤트당 NPC·연쇄와 Skill 요청을 제한하며 세션 예산을 재시작 후에도 보존한다. 미전송 재시도는 같은 요청 ID를 쓰고 적용 미확정은 결과 조회 및 후속 쓰기 보류로 처리한다.                              | [런타임](../agent/tests/test_npc_runtime.py), [인계](npc-runtime-handoff.md), [PR #107](https://github.com/Agent-Project-2/agent-proj/pull/107)                                                                                                                                      |
| 로컬 MCP 프로토콜   | 공식 SDK stdio로 인증 주체, 도구 요청과 버전 봉투를 검증했다. 대상은 검증 서버다.                                                                                                                                                                                                          | [런타임](../agent/tests/test_npc_runtime.py), [기존 stdio 기록](../agent/runtime_validation/mcp-stdio-results.json)                                                                                                                                                                  |
| 판정·엔딩           | 제품 서버의 독립 회귀에서 계약 예시의 기본 판정 true·normal·bad·incomplete를 대조했다. A의 Mock은 같은 확정 판정 ID에서 허용 기억·진술에 따라 반응이 달라지고, 무권한 문맥·출력·타임아웃에서 네 기본 대사로 대체되는 경로를 검증했다. 서버의 반응기 대체·저장·재호출 방지 검사도 통과했다. | [판정](../game/server/tests/test_deduction.py), [서버 엔딩](../game/server/tests/test_ending.py), [A 엔딩](../agent/tests/test_game_skills.py), [PR #108](https://github.com/Agent-Project-2/agent-proj/pull/108), [PR #115](https://github.com/Agent-Project-2/agent-proj/pull/115) |

## 경로 계측

고정 모델 요청은 Skill 선택과 판단을 합산한다. 도구 호출은 Mock 전송 기준이며 버전 확인용 `get_world_state`를 포함한다. 시간은 `npc.judgment`의 단일 관측값으로 Skill 로딩·판단·검증을 포함한다. MCP 응답, 화면 및 외부 API 지연은 이 값에 포함되지 않는다.

| 입력                   | 판단      | 고정 모델 요청 | Mock 도구 호출             | 판단 시간 |
| ---------------------- | --------- | -------------: | -------------------------- | --------: |
| 같은 E04 후보, 압박 10 | 공유      |              2 | 2회 (상태 조회, 메시지)    |      39ms |
| 같은 E04 후보, 압박 80 | 보류      |              2 | 0회                        |      29ms |
| 승인 전달 전 하린      | 보류      |              2 | 0회                        |      34ms |
| 승인 전달 직후 선우    | 면담 요청 |              2 | 2회 (상태 조회, 자율 행동) |      27ms |

기존 Gemini Skill 2.1 독립 실측은 12개 사례·24회 호출, HTTP 중앙값 829.38ms, 판단 중앙값 1,782.06ms였다. 이 기록에서는 압박만 높였을 때 행동 변화가 관찰되지 않았다. 이번 고정 모델 비교는 허용된 입력·후보의 처리와 차등 응답 경로를 확인한다. [PR #90의 실측 원본](../agent/app/skills/gemini-live-v21-results.json)

## 재현 명령

저장소 루트에서 키를 제거하고 각 프로젝트의 잠금 환경을 사용한다.

```sh
unset GEMINI_API_KEY GOOGLE_API_KEY GROQ_API_KEY
uv run --project agent --locked python -m pytest agent/tests -q --durations=8
uv run --project agent --locked python -m pytest agent/tests/test_npc_runtime.py -q \
  -k 'share_uses_host or approved_event_causality' --log-cli-level=INFO --durations=0
uv run --project game/server --locked python -m pytest \
  game/server/tests/test_deduction.py game/server/tests/test_ending.py -q --durations=8
```

Cloud의 기본 실행 제한에서 집중 실행 3건이 첫 모델 요청 전 로컬 Skill 탐색 타임아웃으로 실패했다. 네트워크 추가 권한으로 실행한 전체 회귀와 집중 재실행에서는 통과했다. 기본 실행 제한과 권한 변경의 구체적인 차이는 확정하지 않았다. 두 실행 모두 공급자 키를 제거했다. 기존 회귀가 독립·Mock 사례를 다루므로 이번 변경은 그 재실행 결과만 기록했다.

## 실제 게임 통합 대기

#16의 제품 실행 어댑터 및 #82의 실제 도구 권한 연결, #17의 전체 수사 흐름, #39의 A 엔딩 반응기 연결이 선행되어야 한다. 두 새 세션에서 신뢰 경로의 자발적 증언과 압박 경로의 현장·기록 증거를 확보한 뒤 같은 사건 진실과 판정을 대조한다. 승인 이벤트, 수신 출처와 중복 방지, NPC 판단·관계와 실제 상태 전후, 공개 발췌, 도구 호출 수·지연 및 네 엔딩의 화면과 실패 대체를 함께 기록한다. 이 플레이 및 공동 완료 판정은 대기 중이다.
