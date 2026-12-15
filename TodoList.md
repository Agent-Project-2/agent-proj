# Todo 리스트: AI 기반 적응형 사회 추리 게임

## 1단계: 협업 환경·공통 계약·초기 Mock (11/24~12/01)

목표: B의 Mock 화면과 A의 실제 AI 호출 결과를 각각 확인하고, #3 사건 설계를 바탕으로 #5 공통 계약과 예시를 정리한다.

- [x] 1-1. 공동(A·B): B가 작성한 저장소 지침·린트·CI·공통 양식의 병합 기록 확인. (관리 근거: 기존 #1·PR #22, AGENTS 자동 검사) · GitHub #1 · P0 · 11/24
- [x] 1-2. A(김민경): 보호·승인 설정과 AI 작업 권한·기여 기록 초안을 대조한다. (관리 근거: AGENTS·기여 기록) · GitHub #2 · P0 · 11/30
- [ ] 1-3. B(윤청우): 기존 Projects의 존재·권한·연결을 확인해 접근 문제의 원인을 정리한다. (관리 근거: AGENTS·기여 기록) · GitHub #2
- [ ] 1-4. 공동(A·B): 합의된 문서·이슈 담당·보드 값이 일치하는지 대조한다. (관리 근거: AGENTS·기여 기록) · GitHub #2 · B 측: 12/13 이슈 38건의 TodoList·본문 담당·Assignees 대조, 본문과 Assignees가 다른 15건과 종료 후보 B 이슈 6건 기록([B 측 대조 기록](docs/issue-assignee-audit-b.md)), 리뷰 대기. 보드 값은 1-3 이후, 수정은 A와 합의 후.
- [x] 1-5. A(김민경): 무연리 세계관과 CASE 01 원안, NPC 4명의 성격·목표·초기 지식·비밀의 기본 설정을 문서화했다. (PRD #2, #4-2, #4-4, #7-3, #9-1) · GitHub #3 · P0 · PR #35
- [x] 1-6. A(김민경): AI를 활용해 사건 인과·NPC 판단·대체 증거 경로·기본 엔딩의 팀 검토용 보완안을 준비했다. (PRD #2, #4-2, #4-4, #7-3, #9-1) · GitHub #3
- [x] 1-7. B(윤청우): 장소 5곳·증거 배치·조사 흐름을 기존 초안(PR #36)과 대조해 검토한다. (PRD #2, #4-2, #4-4, #7-3, #9-1) · GitHub #73 · [B 검토](docs/game-design/cases/case-01/locations.md): PR #36 초안·최종 설계·PR #57 구현의 증거 16종 대조, 비협조 경로 확인. NPC 자발적 제공 경로와 E15 조건은 1-9 공동 검토로 넘김.
- [x] 1-8. B(윤청우): 기존 게임·UI 요구사항과 픽셀 에셋을 기준으로 조사·수첩 화면에 보완안을 반영할 수 있는지 검토한다. (PRD #2, #4-2, #4-4, #7-3, #9-1) · GitHub #73 · [B 검토](docs/game-design/cases/case-01/locations.md#2-조사수첩-화면-반영-가능성-1-8): 기존 배경 5장·단서 레이어 4장으로 공식 경로 반영 가능. 조사 대상 ID·좌표 불일치를 PR #57에서 수정, 나머지는 2-18~2-23·3-13·3-14.
- [x] 1-9. 공동(A·B): 사건 진실, 핵심 단서의 대체 경로와 해금 조건, 기본 엔딩 4종의 증거·판정 경계를 검토한다. (PRD #2, #4-2, #4-4, #7-3, #9-1) · GitHub #73 · #73 종료 및 PR #128·#119·#129의 합의·반영 근거 확인. 제품 경로 검증은 별도.
- [x] 1-10. A(김민경): 공동 검토 결과를 반영해 사건·인물 설계 문서를 확정한다. (PRD #2, #4-2, #4-4, #7-3, #9-1) · GitHub #73 · 12/03 기존 목표 경과 · 새 기한 미확정 · [CASE 01 설계 병합 PR #42](https://github.com/Agent-Project-2/agent-proj/pull/42), 문서 기반 검산 24건 기록. A 개인 설계·인계는 #3 완료, 공동 검토 결과 [PR #128](https://github.com/Agent-Project-2/agent-proj/pull/128) 양측 검토·main 병합; 제품 연동은 별도.
  - [x] A(김민경): 기준 사건 범위·초기 상태·증거 예시와 미확정 항목을 #5에 전달했다. · 12/01 기존 목표, 실제 전달 12/02 · [#3](https://github.com/Agent-Project-2/agent-proj/issues/3)·[#74](https://github.com/Agent-Project-2/agent-proj/issues/74) · 상대 열람·공동 채택과 구분.
  - [x] A(김민경): 개인 설계 병합본과 남은 제약을 #5 및 후속 구현 이슈 11건에 인계했다. · 12/02 · [#3](https://github.com/Agent-Project-2/agent-proj/issues/3) 종료 근거. 공동 확정본 반영은 1-10에서 별도 추적.
- [x] 1-11. A(김민경): 실제 Gemini 3.5 Flash-Lite로 구조화 v2 판단을 실행했다. 동일 초기 입력 재시험에서 공유 ID 두 개가 유효했고, Skill을 켠 경우의 구조화 보류도 기록했다. (PRD #7-1, #7-2, #7-5, #9-2) · GitHub #4 · P0 · 11/30 · [재시험 JSON](https://github.com/Agent-Project-2/agent-proj/blob/6b0b5bd2238cd3549fb0ec863def721eb8c992ef/agent/runtime_validation/gemini-v2-live-trust-off-recheck-results.json)
- [x] 1-12. A(김민경): 검증 서버의 실제 stdio MCP에서 도구 목록, 기억·관계 조회와 승인된 단서 공유를 실행했다. 수신 기억은 1→2, 사건 확정 사실은 불변이었다. (PRD #7-1, #7-2, #7-5, #9-2) · GitHub #4 · [stdio 실행 JSON](https://github.com/Agent-Project-2/agent-proj/blob/6b0b5bd2238cd3549fb0ec863def721eb8c992ef/agent/runtime_validation/mcp-stdio-results.json)
- [x] 1-13. A(김민경): Harness의 검증용 social-decision Skill을 발견·선택·로딩·문맥 적용했다. 실제 Gemini 요청에도 로딩 이후 Skill 문맥이 기록됐다. (PRD #7-1, #7-2, #7-5, #9-2) · GitHub #4 · [Skill 활성 실호출 JSON](https://github.com/Agent-Project-2/agent-proj/blob/6b0b5bd2238cd3549fb0ec863def721eb8c992ef/agent/runtime_validation/gemini-v2-live-trust-on-results.json)
- [x] 1-14. A(김민경): 비정상 출력·호출 실패·시간과 요청 예산 초과에서 안전 보류를 확인했다. MCP 응답 유실 시 적용 불명으로 처리하고 자동 재전송을 막았다. (PRD #7-1, #7-2, #7-5, #9-2) · GitHub #4 · [장애 검증 JSON](https://github.com/Agent-Project-2/agent-proj/blob/6b0b5bd2238cd3549fb0ec863def721eb8c992ef/agent/runtime_validation/resilience-results.json)
- [x] 1-15. A(김민경): 실제 Gemini 요청 15회·12,573토큰과 표준 단가 추정 US$0.0049797을 기록했다. 단일 재시험의 유효 판단은 2,387 ms, 전체는 2,526.20 ms였다. (PRD #7-1, #7-2, #7-5, #9-2) · GitHub #4 · [비용·지연 ADR 0002](https://github.com/Agent-Project-2/agent-proj/blob/6b0b5bd2238cd3549fb0ec863def721eb8c992ef/docs/decisions/0002-npc-runtime-validation.md)
- [x] 1-16. A(김민경): NPC 문맥·대화·기억·관계·판단·NPC 도구의 계약 예시를 작성한다. (PRD #7-1~#7-6, #9-3) · GitHub #74 · P0 · 12/01 · [PR #45](https://github.com/Agent-Project-2/agent-proj/pull/45)의 A(김민경) 계약 초안·예시 작성 확인. PR #45 main 병합 및 #74 종료 확인. 공동 계약 채택은 별도.
  - [x] A(김민경): AI를 활용해 기존 계약·#3 선행 자료 및 B의 Mock·예시를 분석했다. #36·#40·#42·#43 고정 자료에 대해 재구성 보고서의 정적 대조 10건을 확인했다.
  - [x] A(김민경): 공통 요구사항과 기술 대안을 비교하고 데이터·API·MCP·권한·이벤트·엔딩의 12항목 설계 초안을 작성했다. 기술 선택은 공동 검토용 제안이다.
  - [x] A(김민경): 12/02 GitHub로 대상·채널·기준 버전·미확정 항목을 기록하고 전달했다. · [#74](https://github.com/Agent-Project-2/agent-proj/issues/74)·[#3](https://github.com/Agent-Project-2/agent-proj/issues/3) · 상대 열람·합의는 별도.
- [x] 1-17. A(김민경): NPC 계약에 맞춘 Mock을 작성한다. (PRD #7-1~#7-6, #9-3) · GitHub #74 · [PR #45의 A(김민경) Mock과 독립 검증](https://github.com/Agent-Project-2/agent-proj/pull/45). 공동 호환성 검증은 별도.
- [x] 1-18. B(윤청우): 세션·시간·증거·판정·게임 도구·화면 계약 예시를 작성한다. (PRD #7-1~#7-6, #9-3) · GitHub #75 · [게임 측 예시](shared/contracts/game/README.md) 작성. 세션·HTTP 행동은 #53 서버 실행값, 판정은 A의 deduction 예시 사용. 스키마 검증 43건 통과, [PR #54](https://github.com/Agent-Project-2/agent-proj/pull/54) A(김민경) 승인 후 병합.
- [x] 1-19. B(윤청우): 게임 계약에 맞춘 Mock을 작성한다. (PRD #7-1~#7-6, #9-3) · GitHub #75 · `game/server/app/mcp/game_tools.py`에 게임 도구 Mock, `game/server/tests/test_contract_examples.py`에 계약 예시 회귀 검사를 추가. 서버와 공통 계약의 차이·수정 필요 사항은 [별도 정리](shared/contracts/game/server-contract-gaps.md)에 남기고 1-20에서 공동 결정. [PR #56](https://github.com/Agent-Project-2/agent-proj/pull/56) A(김민경) 승인 후 병합.
- [ ] 1-20. 공동(A·B): 원본 데이터 담당·배치·등록·권한·ID·오류·이벤트·중복 처리 및 실행 방식을 검토한다. (PRD #7-1~#7-6, #9-3) · GitHub #5 · B 측 오류 코드·중복 판별·재시도·이벤트 커서·스냅샷 버전 [세부 규격 제안](shared/contracts/game/spec-proposals.md)(PR #61). 2026-12-05 #5 A 검토·후속 의견을 반영해 개정(면담 `displayKind`·NPC 이벤트 `payload`·저장소 분리·E09 분담 포함). 공동 확정은 #76, 반영은 A #78·B #79, Mock 호환 검증은 #80. · #76 댓글에서 분담·예시·종결 방식·일정 합의(공식 진술 후속 보완 및 공동 검증 별도). #78·#79 12/08, #80 12/09.
  - [x] 공동(A·B): #76 세부 규격 합의 근거와 이슈 완료 기준을 대조한다. · [합의 댓글](https://github.com/Agent-Project-2/agent-proj/issues/76#issuecomment-7441261091), PR #129 병합 및 #76 종료 확인.
  - [x] A(김민경): #77 CASE 01 NPC 이름·ID 및 사건 버전 전환. · [PR #92](https://github.com/Agent-Project-2/agent-proj/pull/92) main 병합·이슈 종료. 신규 스냅샷 형식 2·계약 버전 1 유지, 이전 사건 버전 거부. 양측 최종 호환성은 #80.
  - [x] A(김민경): #78 합의 규격의 계약·예시·Mock 반영 및 독립 검증. · P0 · 12/08 · 실제 클라이언트 재시도·결과 조회·이벤트 처리는 #16. · PR #99·#106·#119 병합 및 #78 종료. #76의 후속 진술 계약 PR #129 main 병합; B 연동 검증 별도.
  - [x] B(윤청우): #79 게임 측 확정 계약과 #77 이름·ID·버전 동기화 및 독립 검증. · P0 · 12/08. · 오류 판정 순서·`STALE_STATE` 기록(PR #101), `get_action_result`(PR #103), 서버 이벤트·커서와 HTTP `contractVersion`(PR #104), 새 세션 활성화 순서(PR #105), 이름·ID·사건 버전 동기화(PR #110) main 병합 확인. MCP 결과 봉투 `contractVersion`·`structuredContent` 봉투 전달과 면담 `displayKind`(`dialogue`) 투영·화면 처리([PR #121](https://github.com/Agent-Project-2/agent-proj/pull/121)) main 병합 확인. `testimony`·`notice` 투영([PR #133](https://github.com/Agent-Project-2/agent-proj/pull/133))과 E09 제목·발췌([PR #137](https://github.com/Agent-Project-2/agent-proj/pull/137)) main 병합 확인, 사건 데이터 발췌 공급([PR #139](https://github.com/Agent-Project-2/agent-proj/pull/139)) main 병합 확인, 병합 뒤 main에서 B 서버 424개·화면 40개 회귀 통과. 실제 제품 연동은 #82·#15·#16, 공동 호환 검증은 #80.
  - [ ] 공동(A·B): #80 양측 Mock·권한·오류·이벤트·참조·복원·판정 호환성을 검증하고 #5를 확정한다. · P0 · 12/09. · B 측: A 예시 4종(`case-01-npc`·`host-protocol`·`official-statements`·`session-initialization`)을 서버 동작과 대조하는 `test_agent_examples.py`를 추가해 main `c2ffa63` 기준 게임 서버 484건 통과, 형식 차이 4건 기록([B 측 확인 기록](docs/contract-compat-verification-b.md)), 리뷰 대기. A 측 확인·공동 대조와 #5 확정은 남음.
    - [x] A(김민경): main `5c805d0`에서 양측 Mock·예시 대조(A 517·서버 489·화면 52 통과, 과거 판정 실패 3건 해소, 외부 LLM 0회). [#80 A 결과](https://github.com/Agent-Project-2/agent-proj/issues/80) 및 PR #161 병합 확인. B의 최종 대조와 예시 차이 처리 확인은 남음.
- [x] 1-21. B(윤청우): 11/27 중간 목표로 시작·마을·조사·대화 진입 화면을 Mock으로 연결해 브라우저에서 보여 준다. 기본 도형으로 먼저 확인하고 확정 아트는 2단계에서 보완한다. (PRD #4-1~#4-3, #6, #7-6) · GitHub #24 · P1 · [PR #59](https://github.com/Agent-Project-2/agent-proj/pull/59)에서 `game/client`의 시작·지도·현장·면담·수첩 화면을 #7 게임 서버에 연결하고 `GAME_MOCK_RESPONDER=1`의 `[Mock 응답]`으로 면담 흐름을 확인했다. 현장 조사 대상은 main 기준 광장 1건이며 #6(PR #57) 병합 후 2-22에서 대조한다.

1-20의 A(김민경)는 [에이전트 세부 규격 제안](shared/contracts/agent/spec-proposals.md)을 작성했다. PR #62 및 B의 PR #61은 main에 병합됐다. 세부 규격 합의 댓글은 확인했으며 실제 반영과 양측 Mock 검증은 #78~#80에서 진행한다. 12/07 공식 진술 계약 합의([#76](https://github.com/Agent-Project-2/agent-proj/issues/76#issuecomment-7484105190)): 기준 의미·자율 표현 분리, 같은 턴 승인, 정정 중복 방지. A 후속 PR #129 main 병합; 추가 표현 보완 제안과 제품 연동 검증은 별도.

[#43](https://github.com/Agent-Project-2/agent-proj/pull/43)의 검증용 실행·회귀 결과로 1-11~1-15를 확인했다. 공급자 장애는 HTTP Mock, MCP 장애는 로컬 stdio에서 검증했다. 2026-12-02(KST) 팀 합의로 #4의 완료 범위는 독립 기술 검증으로 확정했다. 기존 실제 게임 서버 상호운용 검증은 [#16](https://github.com/Agent-Project-2/agent-proj/issues/16)의 MCP 호출 및 서버 승인 전후 상태 기준에 연결한다. #5의 A 분석·설계는 재구성 보고서와 고정 커밋 대조에 근거하며 실제 자료 전달은 #3·#74에서 확인했다. 공동 계약의 반영·호환성 검증과 최종 확정은 #76~#80에서 추적한다.

확인 방법: 브라우저에서 시작→마을→조사·대화 화면으로 이동한다. 별도로 실제 LLM 응답·MCP 호출 전후 상태·Skills 적용 로그를 확인한다. 사건·계약 초안과 보호 설정 증빙을 검토한다.

## 2단계: 조사·세션·NPC 상태와 초기 화면 (12/01~12/05)

목표: Mock 화면에 세션·조사·기억을 붙여 대화·증거·저장 상태를 확인한다.

- [x] 2-1. B(윤청우): 유효한 조사에서 증거·추가 단서를 저장한다. (PRD #4-2, #4-5, #7-3, #10-1) · GitHub #6 · P1 · 12/04 · [PR #57](https://github.com/Agent-Project-2/agent-proj/pull/57)에서 구현. CASE 01 [증거 사양](docs/game-design/cases/case-01/investigation.md)의 공식 경로(현장 조사·기록관 조회)로 E02~E12·E15 획득과 선행 증거 기반 해금(모두 필요·대체 조건)을 구현. NPC 자발적 제공 경로(E08·E09 대체, E10 진술, E13·E14·E16)는 #16 NPC 행동 요청과 함께 구현. · 공식 경로 병합 확인. 자발적 제공 `offer_evidence`(#16 합의: 제공 가능 주민·미확보·같은 장소·판정 전, `voluntary_disclosure`)를 E08·E15(해원)로 구현, [PR #135](https://github.com/Agent-Project-2/agent-proj/pull/135) main 병합 확인. E13(여진)·E14(태석)·E16(선우) 개인 자료 제공은 [#16 A 답변](https://github.com/Agent-Project-2/agent-proj/issues/16#issuecomment-7477245385)(`offer_evidence` 형식 유지, E14 판정 근거 제외)과 사건 설계대로 [PR #150](https://github.com/Agent-Project-2/agent-proj/pull/150) main 병합 확인. E09 발췌별 제공은 [#16 A 답변](https://github.com/Agent-Project-2/agent-proj/issues/16#issuecomment-7617228851)(12/11, 1번 안: `e09-protection` 먼저, 추가 제공 시 `e09-identity`)대로 [PR #152](https://github.com/Agent-Project-2/agent-proj/pull/152) main 병합 확인(`b15f4d6`). 공식 경로·자발적 제공 경로가 모두 병합됐다.
- [x] 2-2. B(윤청우): 중복 획득과 비공개 정보 노출 방지를 검증한다. (PRD #4-2, #4-5, #7-3, #10-1) · GitHub #6 · 반복 조사·재전송·다른 경로의 같은 증거가 중복 등록되지 않고 최초 획득 출처를 보존함, 잠긴 대상과 미획득 증거 내용이 공개 상태에 없음을 테스트로 확인. · PR #57의 `test_investigation.py`(반복 조사·재전송·다른 경로 최초 출처 보존·미획득 증거 비공개)로 확인. 수첩 조회도 확보한 증거·공개 진술만 내는지 `test_notebook.py`에서 확인. [PR #65](https://github.com/Agent-Project-2/agent-proj/pull/65) main 병합 확인.
- [x] 2-3. B(윤청우): 공개 증거·진술·출처·연결·모순을 수첩 데이터로 저장하고 다시 조회한다. (PRD #4-2, #4-5, #7-3, #10-1) · GitHub #6 · `GameSession.notebook_records`·`add_record`, `GET/POST /api/notebook`, MCP Mock `get_investigation_records`·`add_investigation_record`로 구현. 소유한 근거만 연결·모순·추론으로 기록하고, 재전송·충돌·재시작 후 재조회를 `test_notebook.py`로 확인. 진술 ID는 면담 이벤트 ID를 임시로 사용([차이 정리](shared/contracts/game/server-contract-gaps.md) 2-2). [PR #65](https://github.com/Agent-Project-2/agent-proj/pull/65) main 병합 확인.
- [x] 2-4. B(윤청우): 서버에서 세션 생성·조회·초기화를 구현하고 동일 초기 조건을 확인한다. (PRD #4-1, #7-3, #7-5, #10-1) · GitHub #7 · P1 · 12/04 · `b/7-세션-이동-시간` 브랜치에서 구현. 새 세션 두 개의 공개 상태가 세션 ID 외에 같음을 테스트로 확인. [PR #53](https://github.com/Agent-Project-2/agent-proj/pull/53) A(김민경) 승인 후 병합.
- [x] 2-5. B(윤청우): 세션 저장·복원을 구현하고 재접속 상태를 확인한다. (PRD #4-1, #7-3, #7-5, #10-1) · GitHub #7 · SQLite 스냅샷 저장·복원과 서버 재시작 후 쿠키 재접속을 테스트·실제 실행으로 확인. [PR #53](https://github.com/Agent-Project-2/agent-proj/pull/53) A(김민경) 승인 후 병합.
- [x] 2-6. B(윤청우): 이동·일정·행동 시간 처리를 구현하고 일상 이동에서 LLM을 호출하지 않는다. (PRD #4-1, #7-3, #7-5, #10-1) · GitHub #7 · 행동별 시간(이동 5·조사 3·면담 2·종료 1분)과 규칙 기반 일정 엔진 구현. 일정 이동 시 응답기 미호출을 테스트로 확인. CASE 01 일정 값은 시작 배치를 유지하며 이동 시간대는 공동 검토 대상. [PR #53](https://github.com/Agent-Project-2/agent-proj/pull/53) A(김민경) 승인 후 병합.
- [x] 2-7. B(윤청우): 행동 권한 검증을 구현한다. (PRD #4-1, #7-3, #7-5, #10-1) · GitHub #7 · 플레이어 행동의 형식·세션·상태 버전·장소·NPC 위치·미획득 증거 검증 구현. NPC 행동 요청 검증은 #14(3-22·3-23). [PR #53](https://github.com/Agent-Project-2/agent-proj/pull/53) A(김민경) 승인 후 병합.
- [x] 2-8. B(윤청우): 상태·이벤트가 한 번만 반영되는지 검증한다. (PRD #4-1, #7-3, #7-5, #10-1) · GitHub #7 · 같은 요청 재전송은 `replayed` 결과만 반환하고 다른 행동은 `REQUEST_CONFLICT`로 거절함을 복원 후까지 확인. [PR #53](https://github.com/Agent-Project-2/agent-proj/pull/53) A(김민경) 승인 후 병합.
- [x] 2-9. B(윤청우): Mock으로 NPC 초상화와 대화창을 구현한다. (PRD #4-3, #6, #7-6) · GitHub #8 · P1 · 12/05 · [PR #59](https://github.com/Agent-Project-2/agent-proj/pull/59) Mock 대화창 병합, [PR #66](https://github.com/Agent-Project-2/agent-proj/pull/66) NPC 아트 병합. 확정 아트 화면 연결: 면담 창·주민 목록에 초상화, 현장·지도에 정면 서 있는 그림을 연결하고 불러오지 못하면 기존 도형을 유지. [PR #120](https://github.com/Agent-Project-2/agent-proj/pull/120) main 병합 확인(12/08).
- [x] 2-10. B(윤청우): 자연어 질문 입력과 이전 대화 표시를 구현한다. (PRD #4-3, #6, #7-6) · GitHub #8 · [PR #59](https://github.com/Agent-Project-2/agent-proj/pull/59) Mock 화면 범위 병합·검증; 실제 응답은 2-13.
- [x] 2-11. B(윤청우): 증거 제시 UI를 구현한다. (PRD #4-3, #6, #7-6) · GitHub #8 · [PR #59](https://github.com/Agent-Project-2/agent-proj/pull/59) Mock 화면 범위 병합·검증; 실제 응답은 2-13.
- [x] 2-12. B(윤청우): 설득·약속·대화 종료 흐름을 구현한다. (PRD #4-3, #6, #7-6) · GitHub #8 · [PR #59](https://github.com/Agent-Project-2/agent-proj/pull/59) Mock 화면 범위 병합·검증; 실제 응답은 2-13.
- [x] 2-13. B(윤청우): 실제 #10 응답을 대화 UI에 연결한다. (PRD #4-3, #6, #7-6) · GitHub #8 · #10 독립 모델 병합(3-1~3-4). 게임 측 구조화 응답 수용(`InterviewResponse` → `dialogue`·`testimony`·`notice`, 잠금 밖 5초 호출·적용 전 재검증)과 면담 화면의 공식 진술 표시를 Mock·고정 응답으로 구현, [PR #133](https://github.com/Agent-Project-2/agent-proj/pull/133) main 병합 확인. A 런타임 어댑터(PR #132)의 실제 주입·실제 모델 확인은 #16. · 12/12 [B 브라우저 플레이 검증](docs/play-flow-verification-b.md): A 제품 조립(구조화 면담)과 고정 모델로 질문 답변·설득 뒤 공식 진술·증거 제시 답변이 면담 창에 표시됨을 브라우저에서 확인, 리뷰 대기. 실제 외부 모델 응답 표시는 #16 Gemini 검증과 함께 확인. · 12/14 [실제 Gemini 화면 검증](docs/live-gemini-verification-b.md): 실제 모델의 답변·공식·정정 진술·대체 안내가 면담 화면과 수첩에 표시됨을 확인.
- [x] 2-14. B(윤청우): #6 공개 기록을 대화 UI에 연결한다. (PRD #4-3, #6, #7-6) · GitHub #8 · 면담 화면에 이 주민의 공개 진술·제시 증거를 근거로 쓴 수첩 기록(연결·모순·추론) 칸, 진술을 다음 수첩 기록 근거로 고르는 버튼, 증거 제시 시 출처·사건 시각 표시를 추가. 고른 근거는 수첩 연결·모순 탭 양식에 그대로 선택돼 저장되고 다시 면담하면 칸에 보임을 브라우저(Mock 응답기, 1280×900·iPhone SE 넘침 0·콘솔 오류 0)로 확인. 리뷰 대기.
- [x] 2-15. B(윤청우): 대기·거부·실패·복구 표시를 확인한다. (PRD #4-3, #6, #7-6) · GitHub #8 · [PR #70](https://github.com/Agent-Project-2/agent-proj/pull/70) Mock 장애 표시·안전 재시도 검증, main 병합 확인(12/06). 실제 NPC 응답의 지연·오류 표시는 2-13.
- [x] 2-16. A(김민경): 성격·목표·비밀·초기 지식을 NPC별 허용 범위에 맞게 저장·조회한다. (PRD #4-3, #7-3, #7-4) · GitHub #9 · P1 · 12/04 · [PR #46](https://github.com/Agent-Project-2/agent-proj/pull/46)의 모듈 구현·독립 검증. PR #45 브랜치에 병합됨.
- [x] 2-17. A(김민경): 기억 유형·출처·시점·직접 경험 여부·열람 범위·관련 사건이 저장 후 유지되는지 확인한다. (PRD #4-3, #7-3, #7-4) · GitHub #9 · [PR #46](https://github.com/Agent-Project-2/agent-proj/pull/46)의 모듈 스냅샷 복원 검증 포함 194개 통과. 2026-12-02(KST) 팀 합의에 따라 #9는 독립 모듈 구현·검증과 [PR #45](https://github.com/Agent-Project-2/agent-proj/pull/45)의 main 반영 및 회귀 통과까지 추적한다. 실제 게임 저장·재접속은 [#7](https://github.com/Agent-Project-2/agent-proj/issues/7), 플레이 통합 검증은 [#17](https://github.com/Agent-Project-2/agent-proj/issues/17)·[#19](https://github.com/Agent-Project-2/agent-proj/issues/19)의 기존 기준에 연결한다.
- [x] 2-18. B(윤청우): 재사용할 기본 픽셀 아트로 장소 5곳을 구성한다. (PRD #4-1~#4-3, #6, #7-6) · GitHub #24 · P1 · 12/05 · [PR #50](https://github.com/Agent-Project-2/agent-proj/pull/50) 장소 아트 병합, [PR #71](https://github.com/Agent-Project-2/agent-proj/pull/71) 화면 연결: 장소 배경 5장·단서 레이어 4장을 현장 조사 화면에 연결(배경 위 핫스폿 좌표 일치, 단서 레이어는 대상이 열렸을 때만 표시, 불러오지 못하면 그림만 지우고 기존 화면 유지). 새 그림은 생성하지 않음. 두 PR main 병합 확인(PR #71 12/06).
- [x] 2-19. B(윤청우): NPC 4명의 기본 픽셀 아트를 구성한다. (PRD #4-1~#4-3, #6, #7-6) · GitHub #24 · [PR #66](https://github.com/Agent-Project-2/agent-proj/pull/66) NPC 초상화·스프라이트 원본 병합; 실제 화면 연결과 ID 동기화 별도.
- [x] 2-20. B(윤청우): 마을·조사·대화 진입 화면을 구성한다. (PRD #4-1~#4-3, #6, #7-6) · GitHub #24 · [PR #59](https://github.com/Agent-Project-2/agent-proj/pull/59) Mock 화면 병합; [PR #71](https://github.com/Agent-Project-2/agent-proj/pull/71) 확정 아트 연결 병합(12/06): 지도 선택 장소에 외관 그림 표시, 현장 조사 화면 배경 연결. 모바일 기기 에뮬레이션(iPhone SE·13, Pixel 7, iPad Mini)에서 시작→지도→현장(단서 레이어)→면담→수첩→최종 보고 흐름의 가로 넘침 0, 24px 미만 터치 대상 0, 콘솔 오류 0 확인. 좁은 화면의 버튼 줄바꿈과 터치 안내 문구 수정. NPC 초상화·스프라이트 화면 연결은 2-9([PR #120](https://github.com/Agent-Project-2/agent-proj/pull/120))에서 반영. 12/12 기록관에서 서 있는 여진 그림이 "추가 감식 회신" 조사 대상을 가려 그림으로 누를 수 없던 문제를 발견해, 현장에서 주민을 조사 대상보다 먼저 그리도록 수정(1280×900·iPhone SE에서 장소 5곳 조사 대상 19건 가림 0, 주민 그림 클릭 유지), [PR #154](https://github.com/Agent-Project-2/agent-proj/pull/154) main 병합 확인(12/12).
- [x] 2-21. B(윤청우): #7을 연결해 새 세션·초기화·이동을 확인한다. (PRD #4-1~#4-3, #6, #7-6) · GitHub #24 · [PR #70](https://github.com/Agent-Project-2/agent-proj/pull/70) 새 세션·초기화·이동 브라우저 검증, main 병합 확인(12/06).
- [x] 2-22. B(윤청우): #6을 연결해 조사 대상·증거 상세·획득·해금 상태를 확인한다. (PRD #4-1~#4-3, #6, #7-6) · GitHub #24 · PR #57 병합 후 장소 5곳 조사 대상 19건을 브라우저(Playwright)에서 서버 공개 상태와 대조. 현장 표시·목록 버튼·해금 시점·증거 상세(출처·사건 시각·최초 획득 경로)·조사 완료 표시·수첩 증거 13건 일치. 옛 Mock 필드(`comparison`)에 기대던 수사 목표 진행과, 해금된 대상의 안내 부재를 수정. [PR #67](https://github.com/Agent-Project-2/agent-proj/pull/67) main 병합 확인.
- [x] 2-23. B(윤청우): #8을 연결해 대화 진입을 확인한다. (PRD #4-1~#4-3, #6, #7-6) · GitHub #24 · [PR #70](https://github.com/Agent-Project-2/agent-proj/pull/70) 대화 진입 Mock 검증, main 병합 확인(12/06).

확인 방법: NPC를 찾아 말을 걸고 조사 대상을 눌러 증거를 얻는다. 같은 증거는 한 번만 기록된다. 새 게임·초기화와 재접속 상태, 직접 경험과 소문의 저장 구분을 확인한다. A의 기억 저장과 B의 UI·서버는 계약으로 병렬 진행한다.

#6·#7·#9는 #5의 공통 계약을 사용한다. #8은 #4의 기술 검증과 #5 계약을 바탕으로 12/05까지 Mock UI를 확인한다. #24의 화면 연동은 #6·#7·#8과 대조한다. 합의된 계약과 Mock으로 독립 작업을 병행할 수 있다.

## 3단계: NPC·MCP·수첩·판정 연결 (12/05~12/12)

목표: 플레이어 행동을 해석한 NPC 판단이 실제 도구 호출을 거쳐 화면과 수첩에 반영된다.

#10은 #8의 화면·입력 계약, #11은 #9의 NPC 상태를 바탕으로 진행한다. #12는 #4·#6·#10, #13은 #6·#8과 연동한다. #8 화면에서 실제 심문 응답과 증거 권한을 확인하는 작업은 #10·#12가 준비된 뒤 별도로 검증한다. #14는 #4·#7·#11·#12를, #15는 #3·#12·#13을, #16은 #7·#10·#12·#14를 선행 작업으로 둔다.

- [x] 3-1. A(김민경): 질문·추궁·증거·약속·공유 신호 분석을 검증한다. (PRD #4-3, #4-4, #7-2, #7-5) · GitHub #10 · P1 · 12/07 · [PR #72](https://github.com/Agent-Project-2/agent-proj/pull/72) 병합·#10 종료. 독립 계약·Mock 범위; 실제 구조화 면담·UI·Skills 연동은 #76·#8·#16.
- [x] 3-2. A(김민경): NPC 문맥과 분석 결과를 반영한 심문 응답을 계약 입력으로 검증한다. (PRD #4-3, #4-4, #7-2, #7-5) · GitHub #10 · [PR #72](https://github.com/Agent-Project-2/agent-proj/pull/72) 병합·#10 종료. 독립 계약·Mock 범위; 실제 구조화 면담·UI·Skills 연동은 #76·#8·#16.
- [x] 3-3. A(김민경): 심문·증거 처리의 기능 요구·허용 문맥·거부 기준과 예시를 #48에 제공하고 응답 계약을 Mock으로 검증한다. (PRD #4-3, #4-4, #7-2, #7-5) · GitHub #10 · [PR #72](https://github.com/Agent-Project-2/agent-proj/pull/72) 병합·#10 종료. 독립 계약·Mock 범위; 실제 구조화 면담·UI·Skills 연동은 #76·#8·#16.
- [x] 3-4. A(김민경): 응답·대화 기록·실패 결과 반환을 확인한다. (PRD #4-3, #4-4, #7-2, #7-5) · GitHub #10 · [PR #72](https://github.com/Agent-Project-2/agent-proj/pull/72) 병합·#10 종료. 독립 계약·Mock 범위; 실제 구조화 면담·UI·Skills 연동은 #76·#8·#16.
- [x] 3-5. A(김민경): 방향별 신뢰·갈등·보호 의지를 저장하고 주민 판단에서 사용할 수 있게 한다. (PRD #4-4, #7-4, #10-3) · GitHub #11 · P1 · 12/07 · [PR #51](https://github.com/Agent-Project-2/agent-proj/pull/51) 병합·#11 종료. 병합 후 집중 114개·전체 252개 통과 보고; 실제 게임 연동은 #14·#16.
- [x] 3-6. A(김민경): 발신자·수신자·출처를 보존한 메시지의 수신 반영을 확인한다. (PRD #4-4, #7-4, #10-3) · GitHub #11 · [PR #46](https://github.com/Agent-Project-2/agent-proj/pull/46)의 승인 이벤트 픽스처에서 발신자·수신자·원출처 보존을 확인했다.
- [x] 3-7. A(김민경): 메시지 중복·무한 전파 방지를 검증한다. (PRD #4-4, #7-4, #10-3) · GitHub #11 · [PR #51](https://github.com/Agent-Project-2/agent-proj/pull/51) 병합·#11 종료. 병합 후 집중 114개·전체 252개 통과 보고; 실제 게임 연동은 #14·#16.
- [x] 3-8. B(윤청우): 공통 서버와 도구 등록 지점을 구현한다. (PRD #7-2, #7-3, #10-5, #10-6) · GitHub #12 · P1 · 12/09 · `app/mcp/server.py`: 공식 MCP SDK(`mcp==2.3.0`) stdio 서버에 계약 `Call` 인자 스키마로 게임 도구 5종을 등록. 호출 주체는 `_meta` 토큰으로 결정(A의 #4 검증 서버와 같은 방식, 발급 방식은 1-20). NPC 도구 등록 지점은 3-21에서 사용. [PR #68](https://github.com/Agent-Project-2/agent-proj/pull/68) main 병합 확인. · 독립 게임 MCP 서버 범위; A 실제 클라이언트 연동은 #16.
- [x] 3-9. B(윤청우): 테스트 클라이언트의 실제 MCP 연결을 확인한다. (PRD #7-2, #7-3, #10-5, #10-6) · GitHub #12 · `test_mcp_server.py`가 SDK 클라이언트로 서버 프로세스를 띄워 initialize·tools/list·tools/call을 실제 실행하고 결과를 공통 계약 스키마로 확인. [PR #68](https://github.com/Agent-Project-2/agent-proj/pull/68) main 병합 확인. · 독립 게임 MCP 서버 범위; A 실제 클라이언트 연동은 #16.
- [x] 3-10. B(윤청우): #6·#7 상태에 연결한 증거 도구를 검증한다. (PRD #7-2, #7-3, #10-5, #10-6) · GitHub #12 · 세계 상태·증거 조회와 증거 제시가 SQLite 세션 상태에 반영되고, 같은 파일을 쓰는 HTTP 서버와 이어짐을 확인. 응답기 장애는 저장하지 않음. [PR #68](https://github.com/Agent-Project-2/agent-proj/pull/68) main 병합 확인. · 독립 게임 MCP 서버 범위; A 실제 클라이언트 연동은 #16.
- [x] 3-11. B(윤청우): #6·#7 상태에 연결한 기록 도구를 검증한다. (PRD #7-2, #7-3, #10-5, #10-6) · GitHub #12 · 수첩 기록 추가가 한 번만 반영되고(재전송 `replayed`) MCP·HTTP 양쪽에서 조회됨을 확인. [PR #68](https://github.com/Agent-Project-2/agent-proj/pull/68) main 병합 확인. · 독립 게임 MCP 서버 범위; A 실제 클라이언트 연동은 #16.
- [x] 3-12. B(윤청우): 세션·비공개 정보 접근 거부를 검증한다. (PRD #7-2, #7-3, #10-5, #10-6) · GitHub #12 · 토큰 없음·NPC의 조사관 도구 호출은 `FORBIDDEN`, 다른 세션은 `SESSION_MISMATCH`, 미획득 증거는 내용 없이 `EVIDENCE_NOT_ACQUIRED`, 알 수 없는 도구는 프로토콜 오류로 거절하고 상태 불변을 확인. [PR #68](https://github.com/Agent-Project-2/agent-proj/pull/68) main 병합 확인. · 독립 게임 MCP 서버 범위; A 실제 클라이언트 연동은 #16.
- [x] 3-13. B(윤청우): #6 저장과 연결한 증거·진술·출처 UI를 확인한다. (PRD #4-5, #6, #7-6) · GitHub #13 · P1 · 12/09 · 수첩의 연결·모순 탭에서 증거·진술 근거 선택과 출처 표시, 닫았다 열어도 유지되는 기록을 브라우저(Playwright)로 확인. [PR #65](https://github.com/Agent-Project-2/agent-proj/pull/65) main 병합 확인.
- [x] 3-14. B(윤청우): 관계·타임라인·모순 UI를 확인한다. (PRD #4-5, #6, #7-6) · GitHub #13 · 모순·연결 기록과 확보 시각순 타임라인(증거의 사건 시각 표시) 구현. 인물 관계 UI는 #11 관계 데이터 연동 후 진행. · PR #65 병합 확인. 인물 관계는 [#13 A 답변](https://github.com/Agent-Project-2/agent-proj/issues/13)(12/12, 1번 안)에 따라 사건 데이터의 알려진 관계 4건과 조사로 드러나는 사실(E03 뒤 태석의 보호 정황, E03과 태석의 승인된 공식 보호 동기 진술 뒤 보호 동기, E09 `e09-identity` 확보 뒤 여진·선우 남매)을 `GET /api/relationships`와 수첩 인물 관계 탭으로 구현, [PR #153](https://github.com/Agent-Project-2/agent-proj/pull/153) main 병합 확인(12/12).
- [x] 3-15. B(윤청우): 범인·방법·동기·증거 제출 UI를 Mock으로 확인한다. (PRD #4-5, #6, #7-6) · GitHub #13 · 최종 보고 화면(주장 7종 선택·근거 선택·제출 확인)을 계약 예시와 실제 서버로 확인. 오답 선택지 문구는 B 초안이며 1-9 공동 검토 대상. [PR #65](https://github.com/Agent-Project-2/agent-proj/pull/65) main 병합 확인.
- [x] 3-16. B(윤청우): 성공·실패·오류 결과 화면을 Mock으로 확인하고 #15 계약과 대조한다. (PRD #4-5, #6, #7-6) · GitHub #13 · 판정 결과 화면(엔딩·주장별 입증 상태)과 거절·연결 실패 표시를 `deduction.json` 예시와 실제 서버로 확인. #39 반응은 `pending` 표시. [PR #65](https://github.com/Agent-Project-2/agent-proj/pull/65) main 병합 확인.
- [x] 3-17. A(김민경): NPC 기억 조회 도구 모듈을 구현한다. (PRD #7-2~#7-5, #10-5, #10-6) · GitHub #81 · P1 · 12/10 · [PR #91](https://github.com/Agent-Project-2/agent-proj/pull/91) 독립 도구 34개·전체 회귀 326개 통과, main 병합·#81 종료.
- [x] 3-18. A(김민경): NPC 관계 조회 도구 모듈을 구현한다. (PRD #7-2~#7-5, #10-5, #10-6) · GitHub #81 · PR #91 독립 검증 완료, main 병합·#81 종료.
- [x] 3-19. A(김민경): 정보 공유 도구 모듈을 구현한다. (PRD #7-2~#7-5, #10-5, #10-6) · GitHub #81 · PR #91 승인 이벤트·권한·중복 방지 검증, main 병합·#81 종료.
- [x] 3-20. A(김민경): 수신 정보를 NPC 기억에 반영하는 처리를 구현한다. (PRD #7-2~#7-5, #10-5, #10-6) · GitHub #81 · [PR #46](https://github.com/Agent-Project-2/agent-proj/pull/46)의 승인 이벤트 독립 실행에서 수신 기억 반영과 재시도 중복 방지를 확인했다.
- [x] 3-21. B(윤청우): NPC 도구의 공통 서버 등록을 구현한다. (PRD #7-2~#7-5, #10-5, #10-6) · GitHub #82 · `create_server(npc_tool_handler=)`로 A의 `get_npc_memory`·`get_relationship`·`send_message`를 등록하고, `send_message`의 게임 측 호스트 함수(서버 발췌 재확인·같은 장소 조건·중복 처리·수신 NPC 전용 `information_shared` 이벤트)를 구현. `scripts/check_npc_tools_bridge.py`로 A의 실제 `NpcTools`와 공식 MCP SDK 호출(조회·이동 후 전달 승인·전달 기억 반영·재시도·충돌) 확인. [PR #123](https://github.com/Agent-Project-2/agent-proj/pull/123) main 병합 확인. 처리기는 #82 합의대로 실행 진입점에서 주입. A 실제 게임 런타임 [PR #132](https://github.com/Agent-Project-2/agent-proj/pull/132) 병합. 정상 실행의 필수 도구 확인([PR #138](https://github.com/Agent-Project-2/agent-proj/pull/138))과 사건 데이터 발췌로 전달 후보를 내는 `case_fragments`(E04·E09, [PR #139](https://github.com/Agent-Project-2/agent-proj/pull/139)) main 병합 확인. A [PR #142](https://github.com/Agent-Project-2/agent-proj/pull/142) main 병합으로 제품 진입점(`agent/app/play.py` `product_app` → `game_execution`)이 `create_server(npc_tool_handler=, require_npc_tools=True)`와 `fragments=case_fragments`를 주입함을 B가 확인. main `1bcf6d6`에서 `scripts/check_npc_product.py`(실제 HTTP·공식 MCP SDK·CASE 01·SQLite, 고정 모델: E04 전달 뒤 수신 기억, 주민별 E09 발췌 공급)·`check_npc_tools_bridge.py`·`check_npc_runtime_game.py` 통과, 외부 LLM 호출 0회. 실제 모델 검증은 #14·#16 공동.
- [x] 3-22. B(윤청우): 게임 상태 조회의 권한 검증을 구현한다. (PRD #7-2~#7-5, #10-5, #10-6) · GitHub #82 · NPC의 `get_world_state`는 자기 위치(승인된 이동 반영)와 자신만, `get_accessible_evidence`는 공유 승인 전 빈 목록, 수첩·증거 제시는 `FORBIDDEN`, 사건에 없는 NPC·토큰 없음 `FORBIDDEN`, 다른 세션 `SESSION_MISMATCH`, 이벤트 커서는 조회 주체가 볼 수 있는 이벤트만(`test_game_tools.py`·`test_mcp_server.py` 권한 검사, `test_events.py`, [PR #122](https://github.com/Agent-Project-2/agent-proj/pull/122) `test_npc_world_state_follows_move`). NPC 도구(기억·관계·전달) 호출 주체 확인은 [PR #123](https://github.com/Agent-Project-2/agent-proj/pull/123). 운영 NPC 호스트에 커서 페이지를 넘기는 연결 위치는 [#82 A 답변](https://github.com/Agent-Project-2/agent-proj/issues/82#issuecomment-7476385378)(12/07: 실행 진입점 주입, NPC 상태·커서는 A 저장 구조)대로 A [PR #142](https://github.com/Agent-Project-2/agent-proj/pull/142)의 `GameNpcBridge`가 주민별 `event_page`를 읽어 NPC 체크포인트(`afterSequence`)에 저장함을 B가 확인.
- [x] 3-23. B(윤청우): 이동·증언 요청의 권한 검증과 실행을 구현한다. (PRD #7-2~#7-5, #10-5, #10-6) · GitHub #82 · NPC 이동(`move`)의 권한·조건 검증과 실행, `npc_action_applied` 이벤트·공개 요약·중복 처리를 후속 PR에서 구현. A `GameClient`로 실제 MCP stdio 이동 요청 확인. 공식 진술·정정(`publish_statement`·`correct_statement`)은 #76·#73 합의와 #129 계약대로 사건 데이터 후보·공개 조건·정정 사슬·같은 장소 조건을 검증해 `StatementRecord`·`statement_published`로 반영(`test_statements.py`), [PR #122](https://github.com/Agent-Project-2/agent-proj/pull/122)·[PR #133](https://github.com/Agent-Project-2/agent-proj/pull/133) main 병합 확인. 실제 A 모듈과의 MCP 통합 검증은 #14. 만남 요청(`request_meeting`)은 [#16 A 답변](https://github.com/Agent-Project-2/agent-proj/issues/16#issuecomment-7477245385)(12/07: 서버가 실행 조건 검증, 수락은 NPC 판단, 요청만으로 만남·이동 확정 안 함)대로 요청한 NPC·상대 NPC만 보는 서버 이벤트로 구현(`test_npc_meeting.py`), 리뷰 대기. 상대 NPC의 수락 판단·이동 요청 연결은 A #16.
- [ ] 3-24. 공동(A·B): 실제 MCP 호출의 전후 상태를 검증한다. (PRD #7-2~#7-5, #10-5, #10-6) · GitHub #14 · A: PR #132·#142의 실제 제품 SDK와 승인된 E04 전달·수신 기억·관계 확인. #166 실제 Gemini 공식 진술 승인 기록 main 병합. · A 측 `5c805d0`에서 실제 SDK 조회·이동·증언·공유 승인과 NPC 상태 반영을 확인했다. [#14 A 검증](docs/npc-route-qa.md#14-mcp-연동)
- [ ] 3-25. 공동(A·B): 비허용 요청 거부를 검증한다. (PRD #7-2~#7-5, #10-5, #10-6) · GitHub #14 · A: PR #132·#142에서 권한 거부 및 발췌 제한 검증. · A 측 타 NPC·조사관의 비허용 조회와 비공개 이벤트 격리를 확인했다. [증거 조회 1안 협의](https://github.com/Agent-Project-2/agent-proj/issues/14#issuecomment-7678453482)에 따른 서버 반영·재검증은 남았다. · B 측: 1안(제시받은 자료와 자기 보유 자료, E09 발췌별 권한)을 게임 서버 `get_accessible_evidence`에 반영하고 `test_npc_evidence.py`로 다른 NPC에게 제시된 자료·조사관만 확보한 자료가 보이지 않음을 확인, 리뷰 대기. A 측 재검증과 공동 확인은 남음.
- [ ] 3-26. 공동(A·B): 중복 처리 방지를 검증한다. (PRD #7-2~#7-5, #10-5, #10-6) · GitHub #14 · A: PR #132·#142·#156에서 재생·세션 교체·저장본 재개 확인. · A 측 동일 요청 재시도·이벤트 재전달·저장본 재개에서 기억과 관계 중복 반영이 없음을 확인했다. 공동 결과 확인은 남았다. [#14 A 검증](docs/npc-route-qa.md#14-mcp-연동)
- [x] 3-27. B(윤청우): UI 없이 범인·방법·동기·획득한 관련 증거의 판정과 실패 이유를 검증한다. (PRD #4-5, #7-3, #10-5) · GitHub #15 · P1 · 12/11 · `app/game/deduction.py` 구현. A의 `deduction.json` 네 엔딩·미획득 근거 거절 예시와 일치, 범인만·무관 근거·필수 근거 누락·오답·Bad 조건을 `test_deduction.py`로 확인. 진술 조합(해원 밀침·낙상 진술 + E10·E12·E05, 태석·선우 공식 진술 + E01·E04)은 승인된 공식 진술만, 정정 사슬은 마지막 기록만 채점하도록 반영해 E11·E03 없이 True 도달을 `test_deduction.py`로 확인, [PR #134](https://github.com/Agent-Project-2/agent-proj/pull/134) main 병합 확인. 엔딩 경계는 1-9 공동 검토 대상. [PR #65](https://github.com/Agent-Project-2/agent-proj/pull/65) main 병합 확인. · 기록·진술 조합 판정 구현 병합. 1-9 공동 검토에서 엔딩 경계가 바뀌면 판정 데이터와 테스트를 갱신.
- [x] 3-28. B(윤청우): #6 증거·#13 제출 화면을 연결해 유효한 서로 다른 증거 조합으로 결말을 확인한다. (PRD #4-5, #7-3, #10-5) · GitHub #15 · 공식 경로로 모은 증거로 브라우저에서 True 판정까지 확인(Mock 응답기 사용). · 12/12 main `fda3d35`에서 브라우저(Playwright, `GAME_MOCK_RESPONDER=1`)로 두 조합 모두 True 확인, 콘솔 오류 0: ① 물증 조합(E11·E12·E05, E01·E03·E04 등) ② 진술 조합(해원 밀침·낙상 공식 진술 + E10·E12·E05, 태석·선우 공식 진술 + E01·E04로 E11·E03 미사용). 면담 화면에서 설득으로 받은 공식 진술을 최종 보고 근거로 고름. 실제 모델 응답의 진술 경로는 #16·#19 공동.
- [x] 3-29. A(김민경): #48에서 독립 검증한 Skills를 실제 게임 이벤트·NPC 문맥·호출 경로에 연결한다. (PRD #4-4, #7-2, #7-4, #7-5) · GitHub #16 · P1 · 12/12 · [PR #107](https://github.com/Agent-Project-2/agent-proj/pull/107) 독립 구현 병합; PR #142 제품 이벤트·Skills 연결 및 고정 모델 검증 병합. PR #166의 실제 Gemini 두 Skill 로딩·적용은 리뷰 대기.
- [x] 3-30. A(김민경): NPC 자율 판단을 구현한다. (PRD #4-4, #7-2, #7-4, #7-5) · GitHub #16 · PR #107 독립 구현 병합; PR #142 제품 자율 판단 병합. PR #166의 E09 추가 발췌·E13·E14·E16·만남 수락/보류와 실제 사회 판단 승인 검증은 리뷰 대기.
- [x] 3-31. A(김민경): MCP 클라이언트로 행동을 요청하는 처리를 구현한다. (PRD #4-4, #7-2, #7-4, #7-5) · GitHub #16 · PR #107 독립 클라이언트 병합; PR #132·#142 제품 MCP 호출 검증 병합. PR #166 실제 모델의 MCP 공식 진술 승인(공개 버전 7→8)은 리뷰 대기.
- [ ] 3-32. A(김민경): 타임아웃·비정상 출력·한도·재시도 시 대체 동작을 검증한다. (PRD #4-4, #7-2, #7-4, #7-5) · GitHub #16 · PR #107 독립 검증 완료; PR #142 제품 고정 모델 면담 지연·장애 검증 병합. PR #166 worker 장애 후 재개 및 예산·대체 검증 기록은 리뷰 대기. 실제 공급자 장애는 미실측.
- [ ] 3-33. A(김민경): 판단·호출·실행 결과의 인과 로그를 검증한다. (PRD #4-4, #7-2, #7-4, #7-5) · GitHub #16 · PR #107 독립 검증 완료; PR #142 고정 모델 제품 인과 기록 병합. PR #166 실제 Gemini 생성 요청 총 6회(응답 5회 확인), 면담 2.123초·사회 판단 4.103초 및 서버 승인 기록은 리뷰 대기.

3-34~3-40의 재사용 분석과 설계는 12/01부터 병행할 수 있다. 독립 검증은 #4의 기술 검증과 #5의 계약 버전을 근거로 진행하며, 실제 게임 연동은 #16에서 검증한다.

- [x] 3-34. A(김민경): #4·#43 검증용 Skill·로더·회귀 사례를 분석하고 재사용 판단과 한계를 기록한다. (PRD #7-2, #9-2) · GitHub #48 · P1 · 12/01 시작 · 12/08 마감 · [PR #90](https://github.com/Agent-Project-2/agent-proj/pull/90) 독립 Skill 72개·전체 회귀 364개 통과, main 병합·#48 종료.
- [x] 3-35. A(김민경): 게임 전용 Skill 구성, 책임·트리거·허용 문맥과 입력·출력·보류를 설계한다. (PRD #4-3~#4-5, #7-2~#7-5) · GitHub #48
- [x] 3-36. A(김민경): 필요한 자체 SKILL.md와 보조 예시·자료를 작성한다. 이름·수·배치는 검증에 따라 검토한다. (PRD #7-2, #7-3) · GitHub #48
- [x] 3-37. A(김민경): 독립 환경의 Skill 선택·로딩·판단·형식 검증과 권한·비밀·진실·판정 보호를 구현한다. (PRD #7-2~#7-5) · GitHub #48
- [x] 3-38. A(김민경): 독립 Mock·회귀에서 정상·권한 거부·오류·실패·재시도 및 대체를 검증한다. (PRD #7-5, #10-3~#10-7) · GitHub #48
- [x] 3-39. A(김민경): 독립 환경에서 같은 초기 상태의 신뢰·압박 및 전달 전후 사례를 실제 LLM으로 검증한다. (PRD #7-2, #10-4~#10-7) · GitHub #48 · 과거 2.0·2.1 실측 로그 보존; 최신 제출본에서 Gemini 재호출 0회, 2.0 구현 해시 재검증 미완료(PR #90).
- [x] 3-40. A(김민경): 기술 선택·차별점, 사용 버전·입력·실행 근거·제약과 #16 인수 조건을 기록한다. (PRD #2, #7-6, #10-6~#10-7) · GitHub #48 · PR #90 인계 문서 병합; #16 실제 연동 별도.

확인 방법: 대화·증거 제시 후 수첩에서 출처를 확인한다. 유효한 MCP 행동은 상태를 바꾸고 금지된 조회·행동·재처리는 거부된다. Skills 적용과 오류 대체 동작을 보고, 유효한 추리를 제출해 결말을 확인한다.

## 4단계: 조기 연동·전체 통합·실행 재현 (12/05~12/16)

목표: 12/14까지 시작부터 기본 엔딩과 #39 적응형 엔딩까지 통합하고, 12/16까지 두 수사 경로를 QA하고 README로 재현한다.

### 조기 연동과 전체 통합

#17의 전체 통합에는 #15·#16·#24가 필요하다. 계약과 Mock으로 시작하고 실제 서비스와 연결되는 시점을 구분한다.

- [ ] 4-1. 공동(A·B): 12/05~12/07에 NPC 2명의 대화→기억→전달→다음 판단을 Mock으로 연결하고, 12/12까지 실제 MCP·Skills로 검증한다. (PRD #4-1~#4-5, #10-4, #10-6) · GitHub #17 · P1 · 12/14 · A 조기 E04 Mock 3개 통과 보고; PR #142 제품 E04 전달·수신·후속 판단 및 #158 브라우저 검증 병합. PR #166 실제 Gemini 면담·사회 판단은 리뷰 대기. 약속 이행 연쇄와 공동 확인은 남음.
- [ ] 4-2. A(김민경): 신뢰 경로의 NPC 판단·기억·관계·Skills·MCP 인과 로그를 확인한다. (PRD #4-1~#4-5, #10-4, #10-6) · GitHub #17 · A: #142 제품 고정 모델 연동, #166 실제 면담·사회 판단 승인 기록(main 병합). 약속과 증거 제시의 원인 연결 누락 발견; 검증된 `PROMISE_KEPT` 신호의 신뢰 50→58·중복 방지 확인. 제품 연쇄 재검증 대기. B 측: 약속에 보여 줄 증거(`promisedEvidenceId`)를 붙이고, 그 증거를 같은 주민에게 제시하면 제시 이벤트에 원 약속 ID(`fulfilledPromiseEventId`)를 남기는 서버·면담 화면 구현(`test_promise.py`), [PR #176](https://github.com/Agent-Project-2/agent-proj/pull/176) main 병합. A 호스트의 `PROMISE_KEPT` 연결과 제품 연쇄 재검증은 A. · A 측 `5c805d0`에서 E04 제시→전달 승인→선우의 기억·신뢰 변화→공식 증언·수첩→추리 제출을 고정 모델로 확인했다. 브라우저에서 약속 발화와 승인 제시는 기록됐으나 이행 신호가 없어 신뢰는 그대로였다. [#17 A 검증](docs/npc-route-qa.md#17-신뢰-경로) · [약속 이행 협의](https://github.com/Agent-Project-2/agent-proj/issues/17#issuecomment-7678816918)
- [x] 4-3. B(윤청우): 시작·마을·조사·대화·수첩·판정 화면을 연결해 증언 근거로 결말까지 확인한다. (PRD #4-1~#4-5, #10-4, #10-6) · GitHub #17 · 12/12 [B 브라우저 플레이 검증](docs/play-flow-verification-b.md): A 제품 조립·고정 모델로 시작→지도→현장 조사→면담 3명→수첩→최종 보고→판정→마지막 대사→종료를 화면만으로 진행, 해원·태석·선우 공식 진술 3건을 근거로 E11 없이 True 엔딩 확인, [PR #158](https://github.com/Agent-Project-2/agent-proj/pull/158) main 병합 확인. #157 병합 뒤 main `732493f`에서 다시 실행해 마지막 대사가 제품 반응기 생성 대사로 표시됨(기본 대사 0)을 확인.
- [x] 4-9. 공동(A·B): 12/12까지 적응형 엔딩의 계약·Mock과 실제 연동 준비를 확인한다. 12/14까지 같은 엔딩에서 수사 경로에 따라 NPC 반응이 달라지고, 네 가지 기본 엔딩의 서버 판정과 사건 진실이 유지되는지 검증한다. Mock과 실제 연동 결과를 구분한다. · GitHub #39 · P1 · 12/14 · [PR #157](https://github.com/Agent-Project-2/agent-proj/pull/157)·[PR #160](https://github.com/Agent-Project-2/agent-proj/pull/160) main 병합 및 양측 검증 확인.
  - [x] A(김민경): #83 허용 문맥 기반 마지막 대사 생성·누설/판정 변경 방지·실패 대체 대사를 독립 검증한다. · P1 · 12/14. · [PR #108](https://github.com/Agent-Project-2/agent-proj/pull/108) main 병합·#83 종료. 공동 게임 연동은 #39.
  - A(김민경) 제품 연동 검증 · PR #157에서 실제 서버·고정 모델·Chromium으로 경로별 대사, 판정 유지, 공개 경계, 실패 대체, 중복 호출 방지 및 종료 흐름을 확인했다. PR #160 최종 헤드 `9eae32b`에서 Gemini 4회(HTTP 200)로 같은 Incomplete·`reflect`의 선우 두 경로 대사 차이와 판정 유지, 재요청 추가 호출 0회를 확인했다. 한 경로는 표현 계획 생략으로 기존 대사를 사용했으며 다른 NPC의 실모델 자연스러움은 미검증이다.
  - [x] B(윤청우): #84 확정 판정 후 대사·대기·실패·기본 대사 표시와 종료 흐름을 독립 검증한다. · P1 · 12/14. · 판정 뒤 면담한 주민의 마지막 대사 요청(`POST /api/deduction/reactions`)·대기·실패 후 다시 불러오기·주민별 기본 대사 표시·종료 흐름을 Mock 반응기로 구현·검증, [PR #115](https://github.com/Agent-Project-2/agent-proj/pull/115) main 병합 확인. A `ending_reaction()` 실제 연결은 #39. 반응기 요청의 `approvedStatements`에 세션의 승인된 공식 진술(`StatementRecord`) 중 그 주민이 열람할 수 있는 것을 넣는 후속(#84 댓글)은 [PR #149](https://github.com/Agent-Project-2/agent-proj/pull/149) main 병합 확인(12/12, Mock 반응기로 확인).
  - 공동 대조 · B의 PR #160 승인 리뷰에서 에이전트 517개, 서버 469개, 클라이언트 51개 및 브라우저 13건(콘솔 오류 0, 고정 모델)을 확인했다. #84 종료 및 #160 main 병합(`c2ffa63`). 조사 문법과 표현 반복성은 비차단 품질 한계로 기록하고 전체 플레이 검증은 #17·#19에서 이어간다.

#39는 #3·#5를 바탕으로 시작하며 실제 연동에는 #8·#9·#11·#15·#16이 필요하다. A는 허용된 NPC 문맥으로 마지막 대사를 생성하고 정보 노출·판정 변경을 방지하며 비정상 출력·호출 실패 시 기본 대사를 제공한다. B는 확정 판정 후 기존 출력 UI를 연결하고 로딩·실패·기본 대사 표시·종료를 확인한다.

12/13에는 중간 통합과 진행 상황을 점검한다. 12/14에는 #17의 전체 기능과 #39의 적응형 엔딩을 통합한다.

### 실행 재현과 통합 QA

#20의 실행 재현은 #17 이후 완료하며 README 초안은 먼저 작성할 수 있다. #18 이관은 [12/08 B 사후 동의](https://github.com/Agent-Project-2/agent-proj/issues/18#issuecomment-7500519823)로 확인했다. #19는 #16·#17과 연동해 두 수사 경로 및 #39의 판정 유지·정보 공개 제한·대체 대사를 확인한다.

- [ ] 4-4. A(김민경): AI 환경변수·실행·Skills·실패 복구 절차를 README에 작성한다. (PRD #7-6, #10-7) · GitHub #20 · P1 · 12/16 · [PR #127](https://github.com/Agent-Project-2/agent-proj/pull/127) 실행 안내·새 환경 독립 재현 main 병합; PR #142 제품 실행·재현 문서 병합. README 제품 안내 확정과 A의 상대 절차 재현은 남음.
- [x] 4-5. B(윤청우): 게임 설치·실행·세션 초기화·검사와 서버·클라이언트 절차를 작성한다. (PRD #7-6, #10-7) · GitHub #20 · README 5절에 게임 서버·화면 설치·실행·세션 초기화·검사와 게임 MCP 서버 실행 절차 작성([PR #136](https://github.com/Agent-Project-2/agent-proj/pull/136) main 병합 확인, 깨끗한 체크아웃에서 AI 설치와 같은 셸로 재현). PR #70은 화면 장애 표시 수정만 병합되어 README 초안은 반영되지 않았음. 실제 AI 응답기 연결 실행 안내는 #16 연결 후, 상대 재현은 4-6.
- [ ] 4-6. 공동(A·B): 상대가 작성한 절차를 새 환경에서 따라 두 경로를 재현하고 검토 결과를 남긴다. (PRD #7-6, #10-7) · GitHub #20 · B 측: 12/13 main `c2ffa63` 깨끗한 체크아웃에서 A의 README §5.2~5.4와 #16 제품 실행 절차를 따라 재현, 고정 모델 통합 검사·B 검사 모두 통과. 저장소 안 `.venv`를 ESLint가 검사해 공통 검사가 실패하던 문제를 수정([최종 검증 B 측 기록](docs/final-verification-b.md) 1절), PR #162 main 병합 확인. 12/14 A가 확정한 README §5(#173·#174)를 main `f4fcaa1` 새 클론에서 따라 설치·실행·테스트·브라우저 검사까지 재현([최종 검증 B 측 기록](docs/final-verification-b.md) 5절). A의 B 절차 재현과 양측 대조는 남음.
- [ ] 4-7. A(김민경): 두 경로의 판단·Skills·호출 수·지연·비용·대체 동작을 비교하고 수정 결과를 기록한다. (PRD #10-1~#10-7) · GitHub #19 · P1 · 12/16 · [PR #126](https://github.com/Agent-Project-2/agent-proj/pull/126) 사전 QA main 병합. PR #142 제품 고정 모델 검증·#160 실제 엔딩 실측 병합. #166 실제 면담·사회 판단 실측 main 병합. 실제 모델의 두 전체 경로 비교와 약속 이행 재검증은 남음. · A 측 `5c805d0` 브라우저 14건·집중 54개·제품 예산 검증을 완료했다. 두 경로의 고정 모델·실제 MCP 계측과 별도 기준선의 Gemini 실측을 기록했다. 제품 두 경로에서 관계 수치 차이는 재현되지 않아 #17 반영 후 공동 대조가 남았다. [#19 A 검증](docs/npc-route-qa.md#19-경로-비교와-장애-qa)
- [x] 4-8. B(윤청우): 두 경로의 화면·상태·대체 증거·판정·복원 및 비허용 요청을 검증하고 수정 결과를 기록한다. (PRD #10-1~#10-7) · GitHub #19 · 12/12 [B 브라우저 플레이 검증](docs/play-flow-verification-b.md): 신뢰 경로(공식 진술·해원의 E08 자발적 제공)와 압박 경로(현장·기록·E11 제시, 물증 E11·E03)가 같은 진실·True 판정에 도달, 새로고침 복원, 비허용 요청 4건과 판정 뒤 재제출 거절(상태 불변), Normal·Bad·Incomplete 화면 확인, 콘솔 오류 0. 수정 필요 결함 없음(판정만 있는 세션의 시작 화면 표시는 기록만), PR #158 main 병합 확인. 실제 모델 실측은 4-7. · 12/13 `c2ffa63`에서 다시 실행해 14건 통과. 기록만 했던 '판정만 있는 세션의 시작 화면' 결함을 상태 버전 기준으로 수정하고 브라우저 검사에 추가([최종 검증 B 측 기록](docs/final-verification-b.md) 2절), [PR #162](https://github.com/Agent-Project-2/agent-proj/pull/162) main 병합 확인.

확인 방법: 두 새 세션에서 신뢰 경로의 자발적 증언과 압박 경로의 물증·기록 대조를 비교한다. 서로 다른 경로가 같은 진실로 이어지고 전달→판단→행동→단서 변화가 로그와 화면에 남는지 확인한다.

## 5단계: 기능 동결·최종 제출 검증·발표 (12/17~12/23)

목표: 12/17 기능을 동결하고, 12/19~12/20 최종 제출본을 검증한다. #20은 실행 재현과 #19 통합 QA를 바탕으로 진행한다. #21은 #4·#19의 근거를 사용하며 발표 초안 준비는 병행할 수 있다.

- [ ] 5-1. 공동(A·B): 새 게임과 초기화가 같은 초기 조건으로 시작되고, 재접속 후에도 게임·NPC 상태와 수사 기록을 이어 볼 수 있다. (PRD #10-1) · GitHub #20 · P1 · 12/17 · B 측: 게임·NPC 저장본을 다시 열어 같은 쿠키로 게임 상태·NPC 체크포인트·기억이 이어지고, 새 이벤트는 커서 다음부터만 소비되며, 새 조사는 초기 조건과 같음을 `scripts/check_npc_restart.py`(A 제품 진입점·공식 MCP SDK·실제 SQLite, 모델 호출 0회)로 확인, [PR #156](https://github.com/Agent-Project-2/agent-proj/pull/156) main 병합 확인. 12/13 판정만 남은 세션도 시작 화면에서 이어 볼 수 있게 수정([최종 검증 B 측 기록](docs/final-verification-b.md)). 실제 브라우저·실제 모델 재접속은 공동 확인.
- [ ] 5-2. 공동(A·B): PC 브라우저에서 장소 5곳·NPC 4명을 포함한 마을·조사·대화·수첩 화면을 이용하고, 자유롭게 질문하며 증거·진술의 출처를 확인할 수 있다. (PRD #10-2) · GitHub #20 · B 측: 장소 5곳·주민 4명의 지도·조사·면담·수첩·최종 보고를 PC 브라우저(1280×900)에서 화면 조작만으로 진행, 콘솔 오류 0([최종 검증 B 측 기록](docs/final-verification-b.md) 3절), [PR #162](https://github.com/Agent-Project-2/agent-proj/pull/162)·[#171](https://github.com/Agent-Project-2/agent-proj/pull/171) main 병합 확인. A 측 확인·공동 대조는 남음.
- [ ] 5-3. 공동(A·B): NPC가 이전 경험을 다음 판단에 반영하고 직접 경험·소문·추측을 구분한다. 같은 이벤트를 다시 전달해도 기억·행동이 중복되거나 소문이 반복 전파되지 않는다. (PRD #10-3) · GitHub #20 · A: PR #46·#107의 기억·출처·중복 회귀 및 #142 제품 전달·수신·후속 판단, #156 저장본 재개 근거. 최종 커밋 공동 재검증은 별도.
- [ ] 5-4. 공동(A·B): 같은 초기 사건에서 신뢰·압박 경로를 각각 시연해, 플레이어 행동 → 첫 주민의 판단 → 정보 전달 → 다음 주민의 행동 → 단서 접근 변화를 확인할 수 있다. 증언 중심 경로와 물증·기록 중심 경로 모두 근거를 갖춰 같은 진실에 도달한다. (PRD #10-4) · GitHub #20 · B 측: 신뢰·압박 경로가 같은 진실·True 판정에 도달(브라우저 검사). 주민 간 연쇄 시연은 #17 4-1과 공동([최종 검증 B 측 기록](docs/final-verification-b.md) 3절), [PR #162](https://github.com/Agent-Project-2/agent-proj/pull/162)·[#171](https://github.com/Agent-Project-2/agent-proj/pull/171) main 병합 확인. A 측 확인·공동 대조는 남음.
- [ ] 5-5. 공동(A·B): 사건 진실 변경·무권한 조회·불가능한 행동 요청은 거부된다. 범인만 맞히거나 얻지 않은 증거·무관한 증거를 제출해도 사건 해결로 처리되지 않는다. (PRD #10-5) · GitHub #20 · B 측: 비허용 요청·판정 뒤 재제출·미획득 근거 거절과 상태 불변, 진실 변경 도구 없음 확인([최종 검증 B 측 기록](docs/final-verification-b.md) 3절), [PR #162](https://github.com/Agent-Project-2/agent-proj/pull/162)·[#171](https://github.com/Agent-Project-2/agent-proj/pull/171) main 병합 확인. A 측 확인·공동 대조는 남음.
- [ ] 5-6. 공동(A·B): 실제 MCP 조회·행동 요청과 Skills 로딩·적용을 실행 로그로 보여 줄 수 있다. 승인된 도구 호출 전후의 상태 변화도 확인할 수 있다. (PRD #10-6) · GitHub #20 · B 측: 실제 MCP 조회·NPC 행동 요청과 호출 전후 상태 확인(#14 B 기록). Skills 로그는 A([최종 검증 B 측 기록](docs/final-verification-b.md) 3절), [PR #162](https://github.com/Agent-Project-2/agent-proj/pull/162)·[#171](https://github.com/Agent-Project-2/agent-proj/pull/171) main 병합 확인. A 측 확인·공동 대조는 남음.
- [ ] 5-7. 공동(A·B): LLM 타임아웃·호출 오류·비정상 출력·호출 한도 상황에서도 대체 동작으로 조사를 이어 갈 수 있다. 상대 팀원이 README를 따라 실행하고 두 경로와 검증 결과를 재현할 수 있다. (PRD #10-7) · GitHub #20 · B 측: 응답기 장애·시간 초과의 상태 불변과 엔딩 기본 대사, A README 절차 새 체크아웃 재현. 실제 LLM 실측은 A(4-7)([최종 검증 B 측 기록](docs/final-verification-b.md) 3절), [PR #162](https://github.com/Agent-Project-2/agent-proj/pull/162)·[#171](https://github.com/Agent-Project-2/agent-proj/pull/171) main 병합 확인. A 측 확인·공동 대조는 남음.
- [ ] 5-8. 공동(A·B): 12/17 기능 동결 기준 커밋·CI·리뷰·남은 결함을 기록한다. (PRD #10-1~#10-7; 관리 근거: 수업 제출 일정, 기존 #20) · GitHub #20
- [ ] 5-9. 공동(A·B): 12/19~12/20 제출 코드와 실행 절차를 최종 검증한다. (PRD #10-1~#10-7; 관리 근거: 수업 제출 일정, 기존 #20) · GitHub #20
- [ ] 5-10. A(김민경): 주제·AI 활용·실패 해결·테스트·최초 기획 기여와 실제 결정의 근거를 발표 초안에 정리한다. (관리 근거: 수업 발표·기여도 평가) · GitHub #21 · P1 · 12/18 · [PR #109](https://github.com/Agent-Project-2/agent-proj/pull/109) README 기획·팀 구성 병합; PR #141 README AI 핵심 기술·문제 해결 사례 병합, #85 종료. A 발표 초안은 별도.
  - [x] A(김민경): #85 기존 AI 활용·기술 선택·오류 해결·기여 근거 정리. · #85 완료·종료. 발표 초안과 공동 시연은 5-10·#21에서 별도.
- [ ] 5-11. B(윤청우): 게임 구조·디자인·시연·게임 측 결정과 기존 환경·문서 기여 근거를 발표 초안에 정리한다. (관리 근거: 수업 발표·기여도 평가) · GitHub #21
  - [x] B(윤청우): #86 게임 구현·화면·시연 절차 및 검증 근거 정리. · P2 · 12/18. · [게임 구현·시연 근거](docs/game-implementation-b.md) 작성(구현 영역별 PR, 시연 절차·두 경로, 검증 근거, 확인하지 않은 것), README §8.8·§8.9·§14.2 B 부분과 기여 기록 갱신, [PR #163](https://github.com/Agent-Project-2/agent-proj/pull/163) main 병합, #86 종료 확인.
- [ ] 5-12. 공동(A·B): 역할·한계·회고를 검토한다. (관리 근거: 수업 발표·기여도 평가) · GitHub #21
- [ ] 5-13. 공동(A·B): 12/21~12/22 허용된 발표 자료를 보완하고 마무리한다. (관리 근거: 수업 발표·기여도 평가) · GitHub #21
- [ ] 5-14. 공동(A·B): 12/21~12/22에 발표 리허설을 진행한다. (관리 근거: 수업 발표·기여도 평가) · GitHub #21

확인 방법: 작업 5-1~5-7은 PRD §10-1~§10-7과 순서대로 일대일 대응한다. 기능 동결과 제출 직전 검증 결과를 각각 남긴다.

- 12/17 기능 동결, 12/18 발표자료 초안 완료.
- 12/19~12/20 최종 제출 검증. 공식 코드 제출 마감은 **2026-12-20 23:59 KST**.
- **2026-12-21 00:00 KST부터 기능 코드 커밋 금지**. 12/21~12/22에는 README와 발표자료만 보완하고 발표 리허설을 진행한다.
- 12/23 최종 발표.

## 추가 작업: 평가 및 시연용 배포 (일정 협의 중)

목표: 기존 MVP 및 제출 일정과 별도로 #182의 제한적 배포 환경을 구축한다. 환경 구성 및 독립 검증은 병행하되 최종 배포는 운영 기준 합의와 검증된 제품을 전제로 진행한다. 운영 기간과 접근 제한 방식은 미정이다. (PRD #11 · GitHub #182 · P2)

- [ ] 6-1. 공동(A·B): 운영 기간·접근 제한 방식을 확정하고 최종 운영 기준을 기록한다. (PRD #11) · GitHub #182
- [ ] 6-2. B(윤청우): Docker·Render 환경 구성, 접근 제한·배포 환경변수·수동 배포 설정을 완료한다. (PRD #11) · GitHub #182 · PR #181에서 Docker 구성 및 자동 배포 비활성화 반영, 접근 제한 검토 중.
- [ ] 6-3. A(김민경): 기존 호출량 관리 코드를 점검하고 평가용 API 키 관리, 세션별·전체 호출량 제한 및 한도 초과 대응을 구성한다. (PRD #11) · GitHub #182
- [ ] 6-4. A(김민경): 배포 환경에서 실제 Gemini·NPC 판단·MCP·Agent Skills 연동 및 모델 실패 시 대체 동작을 검증한다. (PRD #11) · GitHub #182
- [ ] 6-5. B(윤청우): 배포 환경에서 게임 서버·클라이언트, 접속 제한, 시작 지연 및 재시작 시 저장 데이터 초기화 동작을 검증한다. (PRD #11) · GitHub #182
- [ ] 6-6. 공동(A·B): 검증된 버전의 실제 플레이와 AI 연동을 확인하고 접근 제한·호출량 제한·키 비노출·무료 이용 범위를 대조한다. (PRD #11) · GitHub #182
- [ ] 6-7. 공동(A·B): README에 로컬 실행 방법과 운영 제약을 안내하고 운영 종료 일정 및 서버 중지·평가용 API 키 폐기 절차를 확정한다. (PRD #11) · GitHub #182

확인 방법: 기존 #17·#19·#20의 구현 및 검증 근거를 재사용하고 배포 환경의 추가 검증만 기록한다. 구축 완료와 실제 운영 종료를 구분하고 기존 기능 동결 및 공식 제출 일정은 변경하지 않는다.

## 하지 않기로 한 것

- 제외-1. 복수 사건, 주민 수 확대, 자동 사건 생성. (PRD #5)
- 제외-2. 복잡한 경제, 대규모 NPC 자율 활동, 장기간 시뮬레이션. (PRD #5)
- 제외-3. 음성 대화, 동적 날씨, 복잡한 그래픽 효과. (PRD #5)
