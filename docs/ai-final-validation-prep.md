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
