# 발표 초안: B(윤청우) 담당 부분 (TodoList 5-11)

B(윤청우) 작성 초안. 게임 구조·디자인·시연·게임 측 결정과 기존 환경·문서 기여를 발표 슬라이드 순서로 정리했다. 발표 자료 통합, 시연 순서 확정, 역할·한계·회고 검토(5-12), 리허설(5-14)은 A와 함께 [#21](https://github.com/Agent-Project-2/agent-proj/issues/21)에서 한다. 각 슬라이드의 근거는 [게임 구현·시연 근거](../game-implementation-b.md)와 연결된 PR이다. 수치는 main `c2ffa63` 기준이다.

## 슬라이드 1. 게임 구조: "진실은 서버에, 판단은 NPC에"

- 화면(브라우저) → 게임 서버(HTTP·MCP) ← A의 NPC 런타임(MCP 클라이언트). 사건 진실·위치·시간·증거·판정은 게임 서버가 단일 원본으로 갖고, NPC 기억·관계·판단은 A 쪽이 갖는다.
- NPC나 LLM의 출력은 "요청"일 뿐이다. 서버가 형식·권한·위치·게임 규칙을 다시 확인한 뒤에만 상태가 바뀐다.
- 말할 내용: 같은 사건 진실을 지키면서 NPC 반응이 수사 경로를 바꾸는 구조(주제 "전례 없는"과의 연결은 공동 발표 부분에서).
- 근거: [#53](https://github.com/Agent-Project-2/agent-proj/pull/53)·[#68](https://github.com/Agent-Project-2/agent-proj/pull/68)·[#122](https://github.com/Agent-Project-2/agent-proj/pull/122), [서버·계약 차이](../../shared/contracts/game/server-contract-gaps.md)

## 슬라이드 2. 무연리 화면과 아트

- 장소 5곳(광장·구 사무소·기록관·카페·진료소), 주민 4명, 조사 대상 19건. 지도 → 현장 → 면담 → 수첩 → 최종 보고.
- 아트: PixelLab MCP로 후보를 만들고 화풍·후보를 고른 뒤 Python 보정과 직접 편집. 그림이 없을 때는 도형 표시로 대체.
- 화면에 넣을 것: 지도·현장·면담·수첩·판정 화면 캡처(브라우저 검사 `--shots` 옵션으로 같은 화면을 다시 찍을 수 있다).
- 근거: [#50](https://github.com/Agent-Project-2/agent-proj/pull/50)·[#66](https://github.com/Agent-Project-2/agent-proj/pull/66)·[#71](https://github.com/Agent-Project-2/agent-proj/pull/71)·[#120](https://github.com/Agent-Project-2/agent-proj/pull/120)·[#153](https://github.com/Agent-Project-2/agent-proj/pull/153)

## 슬라이드 3. 시연: 같은 사건, 두 수사 경로

| 신뢰 경로                                       | 압박 경로                             |
| ----------------------------------------------- | ------------------------------------- |
| 설득 → 공식 진술 3건(해원·태석·선우)            | 녹음 테이프(E11) 확보 → 해원에게 제시 |
| 해원이 E08을 자발적으로 제공(서버 검증 뒤 반영) | 현장·기록 대조                        |
| 공식 진술을 근거로 True 엔딩                    | E11·E03 물증을 근거로 True 엔딩       |

- 말할 내용: 근거와 확보 경로는 다르지만 같은 진실·같은 판정. 범인만 맞히면 Incomplete.
- 시연 실행: [게임 구현·시연 근거](../game-implementation-b.md) 2절. 실제 모델로 시연할지, 고정 모델 재현으로 할지는 A와 정한다(실제 모델 검증은 A 4-7).
- 근거: [브라우저 플레이 검증](../play-flow-verification-b.md) 14건 통과(#162 반영 기준)

## 슬라이드 4. 게임 측 결정과 이유

| 결정                                                    | 이유                                                                                | 근거                                                                                                                          |
| ------------------------------------------------------- | ----------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------- |
| 행동 주체별 요청 ID로 중복 처리, 같은 요청은 `replayed` | 네트워크 재시도·모델 재호출에도 상태와 이벤트가 한 번만 바뀌게                      | [#61](https://github.com/Agent-Project-2/agent-proj/pull/61)·[#69](https://github.com/Agent-Project-2/agent-proj/pull/69)     |
| 모델 응답을 쓰기 잠금 밖에서 기다리고 적용 직전 재검증  | 느린 모델 때문에 다른 요청이 막히지 않게, 기다리는 동안 상태가 바뀌면 반영하지 않게 | [#133](https://github.com/Agent-Project-2/agent-proj/pull/133)·[#145](https://github.com/Agent-Project-2/agent-proj/pull/145) |
| 응답기 장애는 상태를 바꾸지 않는 `failed`(`not_sent`)   | 모델이 실패해도 조사를 이어 갈 수 있게                                              | [#69](https://github.com/Agent-Project-2/agent-proj/pull/69)·[#70](https://github.com/Agent-Project-2/agent-proj/pull/70)     |
| 판정은 증거 조합과 승인된 공식 진술 조합 둘 다 인정     | 증언 중심 경로와 물증 중심 경로가 모두 해결에 도달하게                              | [#65](https://github.com/Agent-Project-2/agent-proj/pull/65)·[#134](https://github.com/Agent-Project-2/agent-proj/pull/134)   |
| 일상 이동은 규칙 기반, 주요 행동만 NPC 판단             | 호출 비용과 지연을 줄이고 예측 가능한 마을을 유지                                   | [#53](https://github.com/Agent-Project-2/agent-proj/pull/53)·[#122](https://github.com/Agent-Project-2/agent-proj/pull/122)   |

공동 결정(사건 범위, 장소 5곳, 엔딩 4종, 공통 계약)은 공동 발표 부분에서 A와 함께 말한다.

## 슬라이드 5. 검증과 한계

- 서버 476건·화면 51건 회귀, 실제 MCP 전후 상태·거부·중복 18건, 브라우저 두 경로 플레이, 새 체크아웃 재현(#161·#162 반영 시 서버 484건·화면 52건·브라우저 14건).
- 한계: 브라우저 시연 근거는 고정 모델 결과다. 실제 LLM 결과는 A 실측과 함께 말한다. PC Chromium만 확인했다.
- 근거: [최종 검증 B 측 기록](../final-verification-b.md)

## 슬라이드 6. 기존 환경·문서 기여 (B)

- 초기 저장소·린트·포맷·CI, PR·회의록·ADR 양식, 폴더 구조 정리: [#22](https://github.com/Agent-Project-2/agent-proj/pull/22)·[#27](https://github.com/Agent-Project-2/agent-proj/pull/27)
- 초기 PRD·TodoList·이슈 초안과 PRD 양식 재구성: [#29](https://github.com/Agent-Project-2/agent-proj/pull/29)
- 게임 계약 예시·세부 규격 제안·실행 안내: [#54](https://github.com/Agent-Project-2/agent-proj/pull/54)·[#61](https://github.com/Agent-Project-2/agent-proj/pull/61)·[#136](https://github.com/Agent-Project-2/agent-proj/pull/136)
- AI 활용: 초기 문서는 Codex, 게임 구현·테스트·문서화는 Claude Code, 아트는 PixelLab MCP. AI 결과는 테스트·브라우저 검사로 확인하고 B가 검토·결정했다([기여 기록](../contributions.md)).
