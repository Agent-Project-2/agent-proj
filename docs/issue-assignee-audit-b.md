# 문서·이슈 담당 대조: B 측 확인 기록 (TodoList 1-4, #2)

B(윤청우) 작성. TodoList 1-4 "합의된 문서·이슈 담당·보드 값이 일치하는지 대조한다" 중 B가 확인한 범위다. 대조만 했고 이슈 본문·Assignees·Projects·TodoList 담당은 바꾸지 않았다. 담당 변경은 AGENTS "작업 시작"의 사전 합의 대상이므로, 아래 차이를 어떻게 맞출지는 A와 함께 정한다.

## 기준과 방법

- 기준 시각: 2026-12-13, main `c2ffa63`. 이슈 38건(열림 19·닫힘 19, PR 제외).
- 대조한 값: ① TodoList 항목의 담당 표기(`A(김민경)`·`B(윤청우)`·`공동(A·B)`)와 `GitHub #번호`, ② 이슈 본문의 `담당:` 줄, ③ 실제 GitHub Assignees(A `gimyang9`, B `Yunchungwoo`). 공동 이슈는 두 사람 모두, 단독 이슈는 담당자 한 사람을 기대값으로 봤다.
- Projects 보드 값은 확인하지 못했다. 이 작업 환경에서 GitHub GraphQL(Projects API)을 쓸 수 없고, 보드 접근 문제의 원인 정리는 1-3(B) 범위라 이번에 다루지 않았다.

## 결과

**TodoList와 이슈 본문의 담당은 모두 일치한다.** 단독 이슈에 다른 사람의 TodoList 항목이 연결된 경우는 없다. 공동 이슈에는 A·B·공동 항목이 함께 연결되며 본문 담당과 맞는다.

**이슈 본문 담당과 GitHub Assignees가 다른 이슈는 15건이다.** 모두 Assignees가 비어 있는 경우다.

| 구분         | 이슈                                                                                                                                                                                                                                                                                                                             | 본문 담당 | 상태 |
| ------------ | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | --------- | ---- |
| B 단독, 열림 | [#13](https://github.com/Agent-Project-2/agent-proj/issues/13) · [#15](https://github.com/Agent-Project-2/agent-proj/issues/15) · [#24](https://github.com/Agent-Project-2/agent-proj/issues/24)                                                                                                                                 | B         | 열림 |
| B 단독, 닫힘 | [#12](https://github.com/Agent-Project-2/agent-proj/issues/12)                                                                                                                                                                                                                                                                   | B         | 닫힘 |
| A 단독, 열림 | [#16](https://github.com/Agent-Project-2/agent-proj/issues/16)                                                                                                                                                                                                                                                                   | A         | 열림 |
| A 단독, 닫힘 | [#4](https://github.com/Agent-Project-2/agent-proj/issues/4) · [#9](https://github.com/Agent-Project-2/agent-proj/issues/9) · [#10](https://github.com/Agent-Project-2/agent-proj/issues/10) · [#11](https://github.com/Agent-Project-2/agent-proj/issues/11)                                                                    | A         | 닫힘 |
| 공동, 열림   | [#2](https://github.com/Agent-Project-2/agent-proj/issues/2) · [#17](https://github.com/Agent-Project-2/agent-proj/issues/17) · [#19](https://github.com/Agent-Project-2/agent-proj/issues/19) · [#20](https://github.com/Agent-Project-2/agent-proj/issues/20) · [#21](https://github.com/Agent-Project-2/agent-proj/issues/21) | 공동      | 열림 |
| 공동, 닫힘   | [#18](https://github.com/Agent-Project-2/agent-proj/issues/18)                                                                                                                                                                                                                                                                   | 공동      | 닫힘 |

#1은 본문에 `담당:` 줄이 없어 대조에서 뺐다. 나머지 22건은 본문 담당과 Assignees가 같다.

**완료 기준과 이슈 상태를 함께 볼 B 이슈.** 아래는 열려 있지만 관련 PR이 main에 병합된 B 이슈다. 종료는 완료 기준별 결과를 기록한 뒤 판단하므로 여기서는 후보만 적는다.

| 이슈                                                           | 완료 기준 체크(본문)    | 관련 병합 PR                  | 남은 판단                                            |
| -------------------------------------------------------------- | ----------------------- | ----------------------------- | ---------------------------------------------------- |
| [#6](https://github.com/Agent-Project-2/agent-proj/issues/6)   | 4/4                     | #57·#65·#135·#150·#152        | 종료 근거 정리                                       |
| [#7](https://github.com/Agent-Project-2/agent-proj/issues/7)   | 3/4(재접속·중복 미체크) | #53·#105·#156                 | #156의 재접속 검사로 마지막 기준 충족 여부 확인      |
| [#8](https://github.com/Agent-Project-2/agent-proj/issues/8)   | 3/3                     | #59·#70·#125·#133             | 실제 #10 응답 표시(2-13)는 #16 실제 모델 검증과 연결 |
| [#13](https://github.com/Agent-Project-2/agent-proj/issues/13) | 0/3(체크 안 됨)         | #65·#125·#153                 | 완료 기준별 결과 기록                                |
| [#15](https://github.com/Agent-Project-2/agent-proj/issues/15) | 0/4(체크 안 됨)         | #65·#134·#148                 | 완료 기준별 결과 기록                                |
| [#24](https://github.com/Agent-Project-2/agent-proj/issues/24) | 4/4                     | #50·#59·#66·#67·#71·#120·#146 | 종료 근거 정리                                       |

## 제안 (A와 합의 후 진행)

1. 위 15건의 Assignees를 본문 담당에 맞춘다. 단독 이슈는 담당자, 공동 이슈는 두 사람.
2. B 이슈 6건은 B가 완료 기준별 결과를 이슈에 기록하고, 기준을 충족한 이슈는 관련 PR과 함께 종료를 제안한다.
3. 보드 값 대조는 1-3의 접근 문제 정리 뒤 이 표에 이어서 적는다.
