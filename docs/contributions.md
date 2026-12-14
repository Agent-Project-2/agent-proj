# 팀원별 기여 기록

AI 기반 적응형 사회 추리 게임 · 2026년 12월 6일 기준

실제 수행한 기획, 개발, 검증 및 협업 업무를 팀원별로 정리한다. 개인별 작성·구현·검토 기여와 공동 결정은 구분하며, 미병합 작업은 별도로 표시한다.

## 1. 김민경 (A)

### 기획 및 설계

- **프로젝트 최초 기획:** AI 기반 적응형 사회 추리 게임의 주제와 상세 기획서 v0.1을 제안·작성했다. NPC의 기억·관계·소문·자율 판단과 플레이어의 수사 행동이 서로 영향을 주는 핵심 구조, 고정된 사건 진실과 가변적 판단, MVP 및 비교 시연 방향을 설계했다. [초기 기획 회의록](meetings/2026-11-23.md)
- **사건 및 수사 시스템 설계:** 사전 설계 사건을 우선 제작하는 방향을 제안하고, 무연리 세계관과 CASE 01 《돌아오지 말았어야 할 사람》, NPC 4명, 증거 E01~E16, 대체 수사 경로 및 판정 조건을 설계했다. 사건 후보를 비교하고 기존 사건을 보완하여 최종 설계·인계 문서 5개를 작성했다. 문서 기반 논리 검산 24건을 수행하고 후속 구현 이슈에 자료를 인계했다. 개인 설계·인계 완료. #73 공동 검토 종료 및 E05·E12 시간 근거와 E09 발췌별 판정·공개 조건을 후속 문서에 반영했다. [PR #128](https://github.com/Agent-Project-2/agent-proj/pull/128) · [#73](https://github.com/Agent-Project-2/agent-proj/issues/73). [#3](https://github.com/Agent-Project-2/agent-proj/issues/3) · [PR #35](https://github.com/Agent-Project-2/agent-proj/pull/35) · [PR #42](https://github.com/Agent-Project-2/agent-proj/pull/42)
- **엔딩 및 적응형 반응 설계:** 네 가지 기본 엔딩과 NPC의 기억·관계에 따라 같은 판정에서도 마지막 반응이 달라지는 기능을 제안했다. AI 대사 생성과 게임 화면 표시의 담당 경계를 구분했다. [#39](https://github.com/Agent-Project-2/agent-proj/issues/39)

- **NPC 자율성 및 공식 진술 설계:** 기준 사실의 의미와 실제 발화를 분리하고 공개 여부·시점·표현은 NPC의 기억·목표·관계·상황에 따른 판단에 맡기도록 제안했다. 정보 공개와 전달 권한을 분리하고 E09를 두 발췌로 구분하되 한 증거로 집계하는 기준, NPC의 직접 지식까지 고려한 정보 전달 후보 공급 및 판정 근거의 경계를 제안했다. 세부 규격은 양측 합의 후 A 담당 계약과 면담 검증에 반영했다. [12/07 회의록](meetings/2026-12-07.md) · [#73](https://github.com/Agent-Project-2/agent-proj/issues/73) · [#76](https://github.com/Agent-Project-2/agent-proj/issues/76) · [PR #119](https://github.com/Agent-Project-2/agent-proj/pull/119) · [PR #129](https://github.com/Agent-Project-2/agent-proj/pull/129)

### 기술 연구 및 선정

- **AI 런타임 및 기술 검증:** 무료 기술을 우선 비교하고 Gemini, MCP SDK, Harness 및 Agent Skills의 독립 실행을 검증했다. 구조화 응답, 실제 MCP 조회·상태 변경, Skill 로딩, 비용·지연·장애 대응과 기술 선택 근거를 ADR에 기록했다. #4 개인 검증 완료이며 실제 게임 연동은 #16 범위다. [PR #43](https://github.com/Agent-Project-2/agent-proj/pull/43) · [ADR 0002](decisions/0002-npc-runtime-validation.md)
- **공통 계약 및 AI 아키텍처 설계:** 데이터 소유권, 정보 공개·공유 권한, 상태 변경, 이벤트·중복 방지 및 API·MCP·판정 경계를 설계했다. 게임 서버와 에이전트의 기존 계약 차이를 검토하고 구조화 면담 응답, 오류·재시도, 저장·복원, NPC 관찰 및 버전 관련 세부 규격을 제안했다. 구체적으로 요청 결과 조회와 미적용 종결의 분리, 지연 적용 방지, 승인 직전 검증, NPC 상태·커서의 동일 체크포인트 저장, 초기화 성공 후 세션 활성화, 응답 제한 5초 및 명시적 종결 기준 30초를 제안했다. #76 세부 규격 합의와 #78 A 측 반영은 종료됐고, #5·#80 공동 최종 확인은 남아 있다. [12/05 회의록](meetings/2026-12-05.md) · [12/06 회의록](meetings/2026-12-06.md). [PR #45](https://github.com/Agent-Project-2/agent-proj/pull/45) · [PR #62](https://github.com/Agent-Project-2/agent-proj/pull/62) · [#76](https://github.com/Agent-Project-2/agent-proj/issues/76)

### 기능 개발 및 구현

- **공통 계약 및 NPC Mock (#5·#74):** JSON Schema 4종과 CASE 01 예시, 서버 승인 이벤트 기반 NPC Mock을 구현하고 B 측 입력·예시와 대조했다. 병합 및 개인 초안·Mock 완료. #78의 확정 계약·예시·Mock과 종결 응답, E09 발췌별 권한을 반영하여 독립 검증을 마쳤다. #78 종료; #80 공동 확인은 별도. [PR #99](https://github.com/Agent-Project-2/agent-proj/pull/99) · [PR #106](https://github.com/Agent-Project-2/agent-proj/pull/106) · [PR #119](https://github.com/Agent-Project-2/agent-proj/pull/119). [PR #45](https://github.com/Agent-Project-2/agent-proj/pull/45)
- **NPC 기억·비밀 (#9):** NPC별 상태와 기억·비밀 접근 격리, 정보 출처, 허용된 반증, 승인 이벤트·중복 방지 및 JSON 스냅샷 복원 구현. 신규 테스트 39개, 계약 포함 회귀 194개 통과 보고. 병합·개인 완료. [PR #46](https://github.com/Agent-Project-2/agent-proj/pull/46) (PR #45에 포함)
- **방향성 관계·소문 (#11):** 방향별 독립 관계, 전달 정보의 원출처, 수신 기억, 중복·순환 방지와 저장·복원 구현. 병합 후 전체 회귀 252개 통과 보고. 병합·개인 완료. [PR #51](https://github.com/Agent-Project-2/agent-proj/pull/51)
- **심문·행동 모델링 (#10):** 질문·설득·약속·증거 제시를 분석하고 NPC 성격·기억·신뢰·압박에 따른 판단, 허용 후보 및 안전 응답을 구현했다. 전체 회귀 292개 통과 보고. 병합·개인 완료. 구조화 응답의 공식 진술 공개·정정 계약과 제품 HTTP 면담 연동은 후속 PR에 반영했다. [PR #129](https://github.com/Agent-Project-2/agent-proj/pull/129) · [PR #142](https://github.com/Agent-Project-2/agent-proj/pull/142). [PR #72](https://github.com/Agent-Project-2/agent-proj/pull/72)
- **게임 전용 Agent Skills (#48):** 심문 판단과 사회적 행동 Skill, Harness 로딩, 구조화 판단 및 권한·실패 처리를 구현했다. 독립 테스트 72개, 전체 회귀 364개 통과 보고. 병합·#48 개인 완료. 후속 제품 실행에서 Skills 선택·로딩을 검증하고 실제 Gemini 면담·사회적 판단 및 엔딩을 별도 계측했다. [PR #142](https://github.com/Agent-Project-2/agent-proj/pull/142) · [PR #157](https://github.com/Agent-Project-2/agent-proj/pull/157) · [PR #160](https://github.com/Agent-Project-2/agent-proj/pull/160) · [PR #166](https://github.com/Agent-Project-2/agent-proj/pull/166) (#166 main 병합). [PR #90](https://github.com/Agent-Project-2/agent-proj/pull/90)
- **NPC 상태 MCP 도구 (#81):** 기억·관계 조회와 정보 전달 도구 3종 구현, 인증·권한·승인 이벤트·중복·복원 검증. 신규 테스트 34개, 전체 회귀 326개 통과 보고. 병합·#81 종료. B의 서버 등록과 호스트 함수는 B 담당이며 A는 실제 MCP 클라이언트·제품 연동 및 승인 이벤트의 NPC 상태 반영을 담당했다. [PR #107](https://github.com/Agent-Project-2/agent-proj/pull/107) · [PR #132](https://github.com/Agent-Project-2/agent-proj/pull/132) · [PR #142](https://github.com/Agent-Project-2/agent-proj/pull/142). [PR #91](https://github.com/Agent-Project-2/agent-proj/pull/91)
- **NPC 이름·ID 및 사건 버전 전환 (#77):** 전환 계획과 보존 기준을 수립하고 A 담당 사건 원본·계약 예시·NPC 상태·테스트 18개 파일을 동기화했다. 전체 회귀 297개 통과, 기존 사건 진실·증거·아트 보존 및 저장본 복원 검증 보고. 병합·#77 종료. 기존 B 서버 교차 판정 3건은 #80의 12월 14일 A 담당 재검증에서 모두 통과했다. 양측 최종 호환성 확인은 진행 중이다. [#80](https://github.com/Agent-Project-2/agent-proj/issues/80). [PR #92](https://github.com/Agent-Project-2/agent-proj/pull/92)

- **공식 진술·정보 공개 및 계약 정합성 (#73·#76·#78):** E09 최소 발췌와 공개 조건, 발췌별 전달 권한을 계약·예시·Mock에 반영했다. 구조화 면담에서 공식 사실 공개 선택과 심문 목적을 분리하고 실제 발화의 허용 의미·공개 범위를 검증했다. B의 승인·정정·채점 규칙 구현과 구분한다. 병합. [PR #119](https://github.com/Agent-Project-2/agent-proj/pull/119) · [PR #129](https://github.com/Agent-Project-2/agent-proj/pull/129)
- **NPC 자율 판단 및 MCP 클라이언트 (#16):** 승인 이벤트에 따른 사회적 행동 판단, 허용 후보·권한·호출 예산 검사, MCP 인증·재시도·미확정 결과 조회, 이벤트 소비 및 수신 기억·관계 갱신을 구현했다. 일상 이동은 모델 호출 없이 유지하고 행동 후보가 없거나 실패하면 보류하도록 했다. 병합. [PR #107](https://github.com/Agent-Project-2/agent-proj/pull/107)
- **실제 게임 런타임 및 제품 연동 (#16):** 실제 서버와 AI 런타임을 연결하는 어댑터, 세션별 권한 발급·교체, SQLite 체크포인트, 구조화 HTTP 면담 및 승인 이벤트 처리 경로를 구현했다. 실제 HTTP·공식 MCP SDK·CASE 01·SQLite에 고정 모델을 연결하여 면담·전달·자료 제공·재접속을 검증했다. 병합. [PR #132](https://github.com/Agent-Project-2/agent-proj/pull/132) · [PR #142](https://github.com/Agent-Project-2/agent-proj/pull/142) · [제품 실행 및 재현 안내](npc-product-runtime.md)
- **잔여 제품 연동 및 안정성 보완 (#16):** 비동기 MCP 면담, E09의 남은 발췌와 E13·E14·E16 제공 후보, 승인된 만남 요청의 수락·보류 및 후속 이동 판단, 세션별 이벤트 worker 복구를 구현했다. 고정 모델 제품 집중 검증, A 회귀 517건과 B 교차 검사 126건을 통과했다고 보고했다. 실제 Gemini 면담과 별도 사회적 판단의 서버 공식 진술 승인을 실측했다. PR #166 main 병합; #16 전체 완료는 별도 확인 대상이다. [PR #166](https://github.com/Agent-Project-2/agent-proj/pull/166)
- **적응형 엔딩 및 NPC 문맥 표현 (#83·#39):** 확정된 판정은 유지하고 NPC의 기억·관계·면담 경험·허용된 공개 기록에 따른 마지막 대사와 실패 대체를 구현했다. 제품 엔딩 반응기에 연결하고 공개 소재 선택, 인물별 말투, 시간·호출 제한과 재요청·재접속 시 중복 생성 방지를 보완했다. A 담당 구현 PR 병합·#83 종료. #39 공동 검증 기록은 PR #165로 main에 병합되었다. [PR #108](https://github.com/Agent-Project-2/agent-proj/pull/108) · [PR #157](https://github.com/Agent-Project-2/agent-proj/pull/157) · [PR #160](https://github.com/Agent-Project-2/agent-proj/pull/160) · [PR #165](https://github.com/Agent-Project-2/agent-proj/pull/165)

### 검증 및 문제 해결

- **런타임 안정성:** 구조화 응답의 필수 ID 누락을 보완하고 동일 조건을 재검증했다. 실제 Gemini·MCP 실행에서 승인 후 수신 기억의 변화와 고정 사실 유지 여부를 확인했으며, 공급자·예산 장애 Mock과 실제 로컬 MCP 장애를 구분해 기록했다. [#4](https://github.com/Agent-Project-2/agent-proj/issues/4)
- **교차 호환성과 통합 위험:** 소문 전달 원인 결함과 F-09 교차 호환성 문제를 재현·보완했다. 관계 문맥, 권한 거부, 과거 실측 해시의 재현 범위를 분리하고 독립 구현과 실제 제품 통합의 완료 기준을 대조했다. 이름 전환 후 발생한 판정 불일치의 재현 조건과 후속 동기화 범위도 인계했다. [PR #51](https://github.com/Agent-Project-2/agent-proj/pull/51) · [PR #72](https://github.com/Agent-Project-2/agent-proj/pull/72) · [PR #90](https://github.com/Agent-Project-2/agent-proj/pull/90) · [PR #92](https://github.com/Agent-Project-2/agent-proj/pull/92)

- **양방향 공통 계약 호환성 검증 (#5·#80):** main `5c805d0`에서 공통 스키마, 양측 Mock 및 승인 이벤트 예시를 대조했다. A 517건·B 서버 489건·클라이언트 52건 통과, 과거 교차 판정 실패 3건 해소를 보고했다. B 승인 이벤트의 A 수신·중복 재생·복원, 식별자·권한·오류·공개 범위 및 E09·공식 진술 규격을 검증했다. 외부 모델 호출 0회; 양측 공동 확인은 남아 있다. [#80](https://github.com/Agent-Project-2/agent-proj/issues/80)
- **실제 게임·MCP 및 모델 검증 (#16·#39):** 고정 모델의 실제 제품 실행과 별도로 Gemini 면담 및 사회적 판단을 실측했다. #166에서 추가 사회적 판단 요청 2회 모두 HTTP 200, 서버 공식 진술 승인과 공개 버전 갱신을 확인했다. #160 최종 엔딩 실측은 선우 한 명의 Incomplete 두 경로에 한정했고 4회 모두 HTTP 200이었다. 한 경로는 표현 계획을 생략해 기본 반응을 사용했다. 두 대사에서 비공개 정보 노출은 관찰되지 않았고 판정은 유지됐다. 다른 NPC의 실제 표현·반복성 검증은 남아 있다. #166은 main에 병합되었다. [PR #160](https://github.com/Agent-Project-2/agent-proj/pull/160) · [PR #166](https://github.com/Agent-Project-2/agent-proj/pull/166)
- **신뢰·압박 경로 및 통합 QA (#14·#17·#19):** main `5c805d0`에서 실제 MCP 승인·권한·중복·재전달·복원, 수신 기억과 후속 판단, 신뢰·압박 경로의 증거 및 판정, 장애 대체·호출 예산을 검증했다. #14 MCP 18건, 약속·런타임 집중 144개, #19 브라우저 14건·집중 54개를 기록했다. #17에서 약속 기억과 실제 이행 이벤트의 연결 누락을 확인하고 승인된 이행 근거를 기억·관계에 반영하는 방안을 제안했다. A 검증 기록 PR 제출·병합 대기; 증거 조회 범위, 약속 이행 연결, 제품 관계 변화 재검증 및 공동 확인은 남아 있다. [PR #126](https://github.com/Agent-Project-2/agent-proj/pull/126) · [PR #168](https://github.com/Agent-Project-2/agent-proj/pull/168) · [#17](https://github.com/Agent-Project-2/agent-proj/issues/17)
- **최종 실행 검증 준비 (#20):** 잠금 의존성 기반 AI 실행·검사 절차, 모델 호출 제한·안전 대체 및 제품 실행 재현 근거를 정리했다. A 담당 실행 안내와 기존 검증 결과를 인계했으며 최종 MVP 동결·공동 재현은 별도다. [PR #127](https://github.com/Agent-Project-2/agent-proj/pull/127) · [PR #142](https://github.com/Agent-Project-2/agent-proj/pull/142) · [#20](https://github.com/Agent-Project-2/agent-proj/issues/20)

### 프로젝트 관리 및 협업 조율

- **역할·협업 구조 정비:** 코드 충돌과 작업 의존성을 줄이기 위해 기존 플레이어·NPC 중심 분담을 게임 시스템·AI 에이전트 중심으로 재설계했다. 게임·에이전트·공동 작업의 세부 담당안을 직접 작성하고 대화 UI와 AI 판단 로직의 경계를 정의했다. 이에 맞춰 `game/`, `agent/`, `shared/`, `docs/`, `.github/` 등을 포함한 디렉터리 구조안을 직접 설계·제시했으며 B가 이를 저장소와 협업 문서에 반영했다. 교수 제공 PRD 양식 적용 및 한국어 커밋 설명을 제안하고, 상대 승인 필수·squash merge 설정을 적용하여 보호 규칙을 검증했다. 변경 후 승인 무효화 복구와 리뷰 요청 시점 조정도 제안했다. [#2](https://github.com/Agent-Project-2/agent-proj/issues/2) · [역할 분담 회의록](meetings/2026-11-24.md) · [PR #26](https://github.com/Agent-Project-2/agent-proj/pull/26) · [PR #27](https://github.com/Agent-Project-2/agent-proj/pull/27) · [PR #29](https://github.com/Agent-Project-2/agent-proj/pull/29)
- **개발 일정 및 업무 관리:** 전체 개발 일정과 통합·QA·제출 준비 목표를 수립하고, 선행 의존성·MCP 역할·PR 병합 순서를 조정했다. 개인 이슈 자율 분리 규칙을 제안하고 개인 구현·독립 검증과 공동 검증의 종료 조건을 분리했다. #18의 실행 안내와 최종 검증 중복을 줄이기 위해 #20·#21로 이관하는 방향을 정리했다. [12/08 회의록](meetings/2026-12-08.md). [PR #38](https://github.com/Agent-Project-2/agent-proj/pull/38) · [PR #49](https://github.com/Agent-Project-2/agent-proj/pull/49) · [#5](https://github.com/Agent-Project-2/agent-proj/issues/5) · [#14](https://github.com/Agent-Project-2/agent-proj/issues/14) · [#21](https://github.com/Agent-Project-2/agent-proj/issues/21)
- **기술적 조율:** 중복 문서 작성 대신 양측 구현 차이를 중심으로 공통 계약을 검토하는 방식을 제안했다. 증거·면담·권한·이벤트·저장·엔딩·NPC 식별자 등 7개 쟁점을 정리하고 NPC 판단과 서버 승인·실행의 책임을 구분했다. [계약 검토 회의록](meetings/2026-12-03.md) · [#76](https://github.com/Agent-Project-2/agent-proj/issues/76)

### 코드 리뷰 및 품질 관리

- **계약·서버 안정성 검토:** 잘못된 입력 타입과 상태 버전 검증, 수첩·판정 요청의 오류 처리, 이벤트 커서·재시도 규격을 검토하고 보완을 요청했다. SQLite 커밋 실패 후 후속 요청 장애를 로컬에서 재현하여 롤백·복구 테스트 추가를 요청했다. 증거 시각·알리바이와 요청 ID 처리도 대조했다. [PR #53](https://github.com/Agent-Project-2/agent-proj/pull/53) · [PR #61](https://github.com/Agent-Project-2/agent-proj/pull/61) · [PR #65](https://github.com/Agent-Project-2/agent-proj/pull/65) · [PR #68](https://github.com/Agent-Project-2/agent-proj/pull/68) · [PR #69](https://github.com/Agent-Project-2/agent-proj/pull/69)
- **게임·화면 검토:** 사건 설계와 증거 공개·해금 조건, 면담 응답 경계, NPC 아트·조사 화면을 검토했다. 미확정 요청의 ID 유실 및 중복 실행 위험, 이미지 로딩 실패 시 대체 화면 처리 등을 지적했다. #70·#71은 이후 병합됐다. [PR #57](https://github.com/Agent-Project-2/agent-proj/pull/57) · [PR #58](https://github.com/Agent-Project-2/agent-proj/pull/58) · [PR #59](https://github.com/Agent-Project-2/agent-proj/pull/59) · [PR #66](https://github.com/Agent-Project-2/agent-proj/pull/66) · [PR #67](https://github.com/Agent-Project-2/agent-proj/pull/67) · [PR #70](https://github.com/Agent-Project-2/agent-proj/pull/70) · [PR #71](https://github.com/Agent-Project-2/agent-proj/pull/71)

### 문서화 및 발표 준비

- PRD·TodoList·AGENTS.md·README·협업 ADR 등 공통 문서의 요구사항과 개발 계획을 전반적으로 검토·보완했다. 상세 기술 요구사항 분리, 공통 개발·검증 지침, 변경 이력·이슈 양식·평가 증빙 기준을 마련하고 문서 간 일관성을 정비했다. 최초 문서 작성과 후속 요구사항 설계·수정 기여를 구분한다. [PR #33](https://github.com/Agent-Project-2/agent-proj/pull/33) · [PR #38](https://github.com/Agent-Project-2/agent-proj/pull/38) · [PR #41](https://github.com/Agent-Project-2/agent-proj/pull/41) · [PR #44](https://github.com/Agent-Project-2/agent-proj/pull/44)
- 회의록 양식과 누락 회의록을 보완하고 런타임·관계·심문·Skills·도구의 개발 기록, 검증 결과 및 기술 인계 문서를 정리했다. 발표 근거 정리는 #85에서 관리한다. [PR #30](https://github.com/Agent-Project-2/agent-proj/pull/30) · [PR #31](https://github.com/Agent-Project-2/agent-proj/pull/31) · [PR #32](https://github.com/Agent-Project-2/agent-proj/pull/32) · [PR #37](https://github.com/Agent-Project-2/agent-proj/pull/37) · [PR #47](https://github.com/Agent-Project-2/agent-proj/pull/47) · [PR #87](https://github.com/Agent-Project-2/agent-proj/pull/87)

- 최종 README의 16개 대항목·목차·필수 표 및 개인별 기여 기록 양식을 설계·정비했다. README의 프로젝트 개요, 기획 의도·차별성·팀 구성, AI 실행 안내, 핵심 기술 및 문제 해결 과정의 A 담당 본문을 작성했다. 12월 5~8일의 추가 회의록 4개를 작성하고 공통 계약·이슈·TodoList의 변경 및 검증 상태를 관리했다. [PR #98](https://github.com/Agent-Project-2/agent-proj/pull/98) · [PR #109](https://github.com/Agent-Project-2/agent-proj/pull/109) · [PR #127](https://github.com/Agent-Project-2/agent-proj/pull/127) · [PR #130](https://github.com/Agent-Project-2/agent-proj/pull/130) · [PR #131](https://github.com/Agent-Project-2/agent-proj/pull/131) · [PR #140](https://github.com/Agent-Project-2/agent-proj/pull/140) · [PR #141](https://github.com/Agent-Project-2/agent-proj/pull/141)

AI 활용: Codex가 구현·테스트·문서화·오류 재현 및 검증을 보조했다. 개발자의 요구사항 설정·설계 선택·검토·승인과 보조 실행은 구분한다.

## 2. 윤청우 (B)

### 기획 및 설계

- **게임 범위 및 시각적 방향:** AI 사건 생성 방식을 제안하고 이미지 생성 비용·시각적 일관성 문제를 검토했다. 장소 5곳 구성과 배경 아트 방향을 제안했으며 A의 사건 원안을 검토했다. [사건 방식 회의록](meetings/2026-11-27.md) · [범위 조정 회의록](meetings/2026-11-29.md) · [PR #35](https://github.com/Agent-Project-2/agent-proj/pull/35)
- **사건의 게임 반영 검토:** 최종 사건 설계와 조사·증거 배치, 수첩·UI·픽셀 에셋의 구현 가능성을 대조했다. 검토 문서 병합, 공동 결론은 #73에서 진행한다. [PR #58](https://github.com/Agent-Project-2/agent-proj/pull/58)

### 기술 연구 및 선정

- **게임 목업 및 계약 탐색:** 박물관 예시 및 무연리 조사·심문 목업, 장소·상태·권한 관련 계약 예시를 준비했다. 초기 목업은 미병합 종료됐으며 후속 구현과 중복 집계하지 않는다. [PR #34](https://github.com/Agent-Project-2/agent-proj/pull/34) · [PR #36](https://github.com/Agent-Project-2/agent-proj/pull/36) · [PR #40](https://github.com/Agent-Project-2/agent-proj/pull/40)
- **게임 기술 및 세부 계약:** 오류 코드·요청 중복·재시도·이벤트 커서·저장 및 버전 규격을 제안하고 A의 검토 의견을 반영했다. 공식 MCP SDK 및 stdio 실행을 적용하고 PixelLab MCP·Python 보정을 활용한 아트 제작 방식을 적용했다. 저장·복원 독립 제안 #60은 철회됐고 #61은 제안 문서로 병합됐다. [PR #60](https://github.com/Agent-Project-2/agent-proj/pull/60) · [PR #61](https://github.com/Agent-Project-2/agent-proj/pull/61) · [PR #66](https://github.com/Agent-Project-2/agent-proj/pull/66) · [PR #68](https://github.com/Agent-Project-2/agent-proj/pull/68)

### 기능 개발 및 구현

- **저장소·협업 기반:** 초기 저장소와 린트·포맷·CI, PR·회의록·ADR 양식 구성. A가 제시한 디렉터리 설계에 맞춰 폴더 및 공용 검사 경로를 실제 정리했다. 병합. [PR #22](https://github.com/Agent-Project-2/agent-proj/pull/22) · [PR #27](https://github.com/Agent-Project-2/agent-proj/pull/27)
- **게임 서버 (#7):** 세션 생성·초기화, SQLite 저장·복원, 이동·시간·이벤트·NPC 일정 및 행동 검증·중복 방지 구현. 테스트 46개 통과 보고. 병합. [PR #53](https://github.com/Agent-Project-2/agent-proj/pull/53)
- **게임 계약 예시 및 Mock (#5):** 세션·HTTP 행동·MCP 도구 예시, 게임 도구 Mock 및 서버·계약 차이 정리. A의 JSON Schema 기반 예시 43건 및 서버 테스트 95개 통과 보고. 병합; 공동 확정 별도. [PR #54](https://github.com/Agent-Project-2/agent-proj/pull/54) · [PR #56](https://github.com/Agent-Project-2/agent-proj/pull/56)
- **현장 조사·증거 (#6):** E02~E12·E15 획득 및 선행 증거 해금, 중복 획득·비공개 노출 방지 구현. 병합. [PR #57](https://github.com/Agent-Project-2/agent-proj/pull/57)
- **게임 화면·아트 (#24·#8):** 시작·지도·조사·면담·수첩 Mock 화면과 서버 연결, 장소 배경·외관·단서 아트, NPC 4명의 초상화와 4방향 스프라이트 제작 및 조사 화면 개선. 화풍·후보 선정과 일부 직접 편집을 수행했다. 병합; NPC 아트의 실제 화면 연결은 후속 범위다. [PR #50](https://github.com/Agent-Project-2/agent-proj/pull/50) · [PR #59](https://github.com/Agent-Project-2/agent-proj/pull/59) · [PR #66](https://github.com/Agent-Project-2/agent-proj/pull/66) · [PR #67](https://github.com/Agent-Project-2/agent-proj/pull/67)
- **수첩 및 추리 판정 (#6·#13·#15):** 수첩 연결·모순·추론 기록, 근거 소유 검증, 최종 추리 채점·기본 엔딩, 타임라인과 보고 UI 구현. 병합; 진술 근거 조합과 공동 판정 경계 검토는 후속 범위다. [PR #65](https://github.com/Agent-Project-2/agent-proj/pull/65)
- **게임 MCP 서버 및 계약 보완 (#12·#5):** 공식 MCP 서버와 게임 도구 5종, 인증·권한·오류 처리·SQLite 트랜잭션 구현. 행동 주체별 중복 처리, `not_sent` 실패 표시, 증거 시각 구조화와 저장본 버전 변경·복원 보완. 서버 전체 208개 통과 보고. 병합; A 클라이언트 연동 별도. [PR #68](https://github.com/Agent-Project-2/agent-proj/pull/68) · [PR #69](https://github.com/Agent-Project-2/agent-proj/pull/69)
- **실행 안내 및 화면 개선 (#18·#8·#24):** 게임 설치·실행·초기화 README 초안, 대기·실패·미확정 요청 UI, 장소 이미지와 단서 레이어 화면 연결 및 모바일 개선. 병합; 실제 기기 검증은 남아 있다. [PR #70](https://github.com/Agent-Project-2/agent-proj/pull/70) · [PR #71](https://github.com/Agent-Project-2/agent-proj/pull/71) · [PR #136](https://github.com/Agent-Project-2/agent-proj/pull/136)
- **확정 계약 반영과 서버 이벤트 (#79·#5):** 오류 판정 순서·`STALE_STATE` 기록, 결과 조회 도구, 서버 이벤트·커서, 새 세션 활성화 순서, CASE 01 이름·ID·사건 버전 동기화, MCP 결과 봉투 버전과 면담 `displayKind` 투영. 병합. [PR #101](https://github.com/Agent-Project-2/agent-proj/pull/101) · [PR #103](https://github.com/Agent-Project-2/agent-proj/pull/103) · [PR #104](https://github.com/Agent-Project-2/agent-proj/pull/104) · [PR #105](https://github.com/Agent-Project-2/agent-proj/pull/105) · [PR #110](https://github.com/Agent-Project-2/agent-proj/pull/110) · [PR #121](https://github.com/Agent-Project-2/agent-proj/pull/121)
- **NPC 행동 실행과 MCP 연결 (#82·#16·#14):** NPC 이동 요청 검증·실행, NPC 도구 서버 등록과 정보 전달 호스트 함수, 사건 데이터 발췌로 전달 후보 공급, 자발적 자료 제공(E08·E15, E13·E14·E16, E09 발췌별), 증거 제시 면담 응답의 잠금 밖 대기. 만남 요청 검증·실행 포함. 병합. [PR #122](https://github.com/Agent-Project-2/agent-proj/pull/122) · [PR #123](https://github.com/Agent-Project-2/agent-proj/pull/123) · [PR #135](https://github.com/Agent-Project-2/agent-proj/pull/135) · [PR #138](https://github.com/Agent-Project-2/agent-proj/pull/138) · [PR #139](https://github.com/Agent-Project-2/agent-proj/pull/139) · [PR #145](https://github.com/Agent-Project-2/agent-proj/pull/145) · [PR #150](https://github.com/Agent-Project-2/agent-proj/pull/150) · [PR #152](https://github.com/Agent-Project-2/agent-proj/pull/152) · [PR #155](https://github.com/Agent-Project-2/agent-proj/pull/155)
- **면담·판정·엔딩 화면 연결 (#8·#13·#15·#39):** 공식 진술 승인과 구조화 면담 응답, 진술 조합·E09 발췌 채점, 확정 판정 뒤 주민 마지막 대사 표시와 반응기에 승인된 공식 진술 전달, 면담에서 수첩 근거 고르기, 인물 관계 탭, 주민 초상화·그림 연결, 주민 행동의 지도 반영. 병합; 실제 외부 모델 응답 표시는 A의 #16 검증과 함께 확인한다. [PR #115](https://github.com/Agent-Project-2/agent-proj/pull/115) · [PR #120](https://github.com/Agent-Project-2/agent-proj/pull/120) · [PR #125](https://github.com/Agent-Project-2/agent-proj/pull/125) · [PR #133](https://github.com/Agent-Project-2/agent-proj/pull/133) · [PR #134](https://github.com/Agent-Project-2/agent-proj/pull/134) · [PR #146](https://github.com/Agent-Project-2/agent-proj/pull/146) · [PR #148](https://github.com/Agent-Project-2/agent-proj/pull/148) · [PR #149](https://github.com/Agent-Project-2/agent-proj/pull/149) · [PR #153](https://github.com/Agent-Project-2/agent-proj/pull/153) · [PR #154](https://github.com/Agent-Project-2/agent-proj/pull/154)

### 검증 및 문제 해결

- **서버·계약 검증:** 입력 타입·버전 및 수첩·판정 검증 오류를 보완하고 회귀 테스트를 추가했다. 실제 MCP 프로토콜·권한·트랜잭션을 검증하고 SQLite 커밋 실패 후 롤백·복구 테스트를 추가했다. [PR #53](https://github.com/Agent-Project-2/agent-proj/pull/53) · [PR #65](https://github.com/Agent-Project-2/agent-proj/pull/65) · [PR #68](https://github.com/Agent-Project-2/agent-proj/pull/68)
- **화면·실행 검증:** 장소 5곳·조사 대상 19건을 브라우저와 서버에서 대조하고 해금·목표 표시를 보완했다. 깨끗한 체크아웃 실행, Mock 오류·초기화, 데스크톱·모바일 에뮬레이션을 검증했다. 실제 휴대폰·Safari·Firefox는 미검증 범위다. [PR #67](https://github.com/Agent-Project-2/agent-proj/pull/67) · [PR #70](https://github.com/Agent-Project-2/agent-proj/pull/70) · [PR #71](https://github.com/Agent-Project-2/agent-proj/pull/71)
- **제품 연동·공동 검증의 B 측 확인 (#14·#17·#19·#20·#80):** A의 제품 조립 위에서 실제 MCP 호출 전후 상태·거부·중복 18건, 재시작 후 게임·NPC 저장본 재개, 고정 모델 브라우저 플레이로 두 수사 경로와 엔딩을 검증했다. 새 체크아웃에서 A의 실행 절차를 재현하며 린트 문제와 판정만 남은 세션의 시작 화면 결함을 고쳤고, A 예시와 서버의 호환성을 대조했다. 병합; 실제 외부 LLM 실행과 공동 대조는 남아 있다. [PR #151](https://github.com/Agent-Project-2/agent-proj/pull/151) · [PR #156](https://github.com/Agent-Project-2/agent-proj/pull/156) · [PR #158](https://github.com/Agent-Project-2/agent-proj/pull/158) · [PR #161](https://github.com/Agent-Project-2/agent-proj/pull/161) · [PR #162](https://github.com/Agent-Project-2/agent-proj/pull/162)

### 프로젝트 관리 및 협업 조율

- 초기 GitHub·개발 환경을 구성하고 A가 작성한 역할 분담안과 디렉터리 구조 제안, 협업 규칙 개선 사항을 실제 저장소·문서에 반영했다. 브랜치 규칙과 리뷰 언어의 정비도 제안했다. A와 일정·MCP 담당 범위·엔딩 UI·개인 이슈 분리 방식을 협의하고 게임 구현 결과와 계약 차이 및 후속 검토 사항을 공유했다. [역할 분담 회의록](meetings/2026-11-24.md) · [일정 협의 회의록](meetings/2026-11-29.md) · [계약 검토 회의록](meetings/2026-12-03.md)

### 코드 리뷰 및 품질 관리

- A의 CASE 01 원안 및 최종 설계, 개발 지침·회의록·계약·런타임·NPC 상태·관계·심문 관련 PR을 검토·승인했다. 실제 승인 기록과 작성·구현 기여는 구분한다. [PR #35](https://github.com/Agent-Project-2/agent-proj/pull/35) · [PR #42](https://github.com/Agent-Project-2/agent-proj/pull/42) · [PR #43](https://github.com/Agent-Project-2/agent-proj/pull/43) · [PR #45](https://github.com/Agent-Project-2/agent-proj/pull/45) · [PR #51](https://github.com/Agent-Project-2/agent-proj/pull/51) · [PR #62](https://github.com/Agent-Project-2/agent-proj/pull/62) · [PR #72](https://github.com/Agent-Project-2/agent-proj/pull/72)

### 문서화 및 발표 준비

- 초기 PRD·TodoList 및 일반 이슈 22건, 역할·협업 지침, 교수 제공 양식에 맞춘 PRD 재구성, 게임 계약·실행 안내 문서를 작성했다. A의 후속 문서 보완과 구분한다. [PR #22](https://github.com/Agent-Project-2/agent-proj/pull/22) · [PR #23](https://github.com/Agent-Project-2/agent-proj/pull/23) · [PR #25](https://github.com/Agent-Project-2/agent-proj/pull/25) · [PR #26](https://github.com/Agent-Project-2/agent-proj/pull/26) · [PR #29](https://github.com/Agent-Project-2/agent-proj/pull/29) · [PR #55](https://github.com/Agent-Project-2/agent-proj/pull/55) · [PR #70](https://github.com/Agent-Project-2/agent-proj/pull/70)
- 게임 구현·화면·시연 절차와 검증 근거(#86)를 작성했다. 최종 README 통합·공동 시연은 #21에서 진행한다. [게임 구현·시연 근거](game-implementation-b.md)

AI 활용: 초기 문서는 Codex, 최근 게임 구현·테스트·문서화는 Claude Code, 아트 제작은 PixelLab MCP 및 Python 보정을 활용했다. 개발자의 선택·직접 수정·검토와 AI 보조 작업은 구분한다.

## 3. 공동 기여 및 의사결정

- **개발 방향:** B의 이미지 비용·일관성 문제 제기와 A의 사전 설계 사건 제안을 바탕으로 사건 1건 우선 제작에 합의했다. 장소 5곳은 B, 네 기본 엔딩 및 적응형 엔딩은 A의 제안으로 공동 채택했다.
- **역할 및 협업 체계:** A가 설계한 역할 분담안·디렉터리 구조안을 B와 협의해 반영했으며, MCP 역할, 전체 일정과 협업 규칙을 협의했다. 문서 브랜치·회의록 양식의 PR #30·#31은 A 작성 PR이며 B 공동 작성 표시를 보존한다.
- **공통 계약 및 통합:** 양측의 계약 초안·예시·Mock·세부 규격은 각자의 기여로 구분한다. 공동 계약 확정, 실제 양측 연동, 통합 QA 및 발표는 완료 근거가 확인되면 갱신한다. [#73](https://github.com/Agent-Project-2/agent-proj/issues/73) · [#76](https://github.com/Agent-Project-2/agent-proj/issues/76) · [#80](https://github.com/Agent-Project-2/agent-proj/issues/80)

## 4. 기록 기준

- 주요 업무 및 산출물을 중심으로 갱신한다. 연락·단순 일정 조율·개별 승인 횟수는 별도 실적으로 나열하지 않는다.
- 제안·작성·구현·검토와 공동 결정을 구분하고, 담당 배정 또는 PR 수만으로 기여도를 판단하지 않는다. 미채택·대체 PR과 반복 회귀 수치를 중복 집계하지 않는다.
- 테스트는 관련 PR의 보고값이며 독립·Mock·실제 실행·제품 통합을 구분한다. 작성자·기존 근거와 상세 이력은 GitHub에서 보존한다. [정비 전 기여 기록](https://github.com/Agent-Project-2/agent-proj/blob/42adcb46733a4b03489a6f3f8c55808a823a434b/docs/contributions.md)도 참조할 수 있다. 개인 대화 원문 및 감정적 기록은 게시하지 않는다.
