# 팀원별 기여 기록

AI 기반 적응형 사회 추리 게임 · 2026년 12월 6일 기준

실제 수행한 기획, 개발, 검증 및 협업 업무를 팀원별로 정리한다. 개인별 작성·구현·검토 기여와 공동 결정은 구분하며, 미병합 작업은 별도로 표시한다.

## 1. 김민경 (A)

### 기획 및 설계

- **프로젝트 최초 기획:** AI 기반 적응형 사회 추리 게임의 주제와 상세 기획서 v0.1을 제안·작성했다. NPC의 기억·관계·소문·자율 판단과 플레이어의 수사 행동이 서로 영향을 주는 핵심 구조, 고정된 사건 진실과 가변적 판단, MVP 및 비교 시연 방향을 설계했다. [초기 기획 회의록](meetings/2026-11-23.md)
- **사건 및 수사 시스템 설계:** 사전 설계 사건을 우선 제작하는 방향을 제안하고, 무연리 세계관과 CASE 01 《돌아오지 말았어야 할 사람》, NPC 4명, 증거 E01~E16, 대체 수사 경로 및 판정 조건을 설계했다. 사건 후보를 비교하고 기존 사건을 보완하여 최종 설계·인계 문서 5개를 작성했다. 문서 기반 논리 검산 24건을 수행하고 후속 구현 이슈에 자료를 인계했다. 개인 설계·인계 완료, 공동 검토는 #73에서 진행한다. [#3](https://github.com/Agent-Project-2/agent-proj/issues/3) · [PR #35](https://github.com/Agent-Project-2/agent-proj/pull/35) · [PR #42](https://github.com/Agent-Project-2/agent-proj/pull/42)
- **엔딩 및 적응형 반응 설계:** 네 가지 기본 엔딩과 NPC의 기억·관계에 따라 같은 판정에서도 마지막 반응이 달라지는 기능을 제안했다. AI 대사 생성과 게임 화면 표시의 담당 경계를 구분했다. [#39](https://github.com/Agent-Project-2/agent-proj/issues/39)

### 기술 연구 및 선정

- **AI 런타임 및 기술 검증:** 무료 기술을 우선 비교하고 Gemini, MCP SDK, Harness 및 Agent Skills의 독립 실행을 검증했다. 구조화 응답, 실제 MCP 조회·상태 변경, Skill 로딩, 비용·지연·장애 대응과 기술 선택 근거를 ADR에 기록했다. #4 개인 검증 완료이며 실제 게임 연동은 #16 범위다. [PR #43](https://github.com/Agent-Project-2/agent-proj/pull/43) · [ADR 0002](decisions/0002-npc-runtime-validation.md)
- **공통 계약 및 AI 아키텍처 설계:** 데이터 소유권, 정보 공개·공유 권한, 상태 변경, 이벤트·중복 방지 및 API·MCP·판정 경계를 설계했다. 게임 서버와 에이전트의 기존 계약 차이를 검토하고 구조화 면담 응답, 오류·재시도, 저장·복원, NPC 관찰 및 버전 관련 세부 규격을 제안했다. 제안 문서는 병합됐으며 공동 확정과 제품 연동은 별도다. [PR #45](https://github.com/Agent-Project-2/agent-proj/pull/45) · [PR #62](https://github.com/Agent-Project-2/agent-proj/pull/62) · [#76](https://github.com/Agent-Project-2/agent-proj/issues/76)

### 기능 개발 및 구현

- **공통 계약 및 NPC Mock (#5·#74):** JSON Schema 4종과 CASE 01 예시, 서버 승인 이벤트 기반 NPC Mock을 구현하고 B 측 입력·예시와 대조했다. 병합 및 개인 초안·Mock 완료. [PR #45](https://github.com/Agent-Project-2/agent-proj/pull/45)
- **NPC 기억·비밀 (#9):** NPC별 상태와 기억·비밀 접근 격리, 정보 출처, 허용된 반증, 승인 이벤트·중복 방지 및 JSON 스냅샷 복원 구현. 신규 테스트 39개, 계약 포함 회귀 194개 통과 보고. 병합·개인 완료. [PR #46](https://github.com/Agent-Project-2/agent-proj/pull/46) (PR #45에 포함)
- **방향성 관계·소문 (#11):** 방향별 독립 관계, 전달 정보의 원출처, 수신 기억, 중복·순환 방지와 저장·복원 구현. 병합 후 전체 회귀 252개 통과 보고. 병합·개인 완료. [PR #51](https://github.com/Agent-Project-2/agent-proj/pull/51)
- **심문·행동 모델링 (#10):** 질문·설득·약속·증거 제시를 분석하고 NPC 성격·기억·신뢰·압박에 따른 판단, 허용 후보 및 안전 응답을 구현했다. 전체 회귀 292개 통과 보고. 병합·개인 완료; 구조화 응답의 실제 게임 연동은 후속 범위다. [PR #72](https://github.com/Agent-Project-2/agent-proj/pull/72)
- **게임 전용 Agent Skills (#48):** 심문 판단과 사회적 행동 Skill, Harness 로딩, 구조화 판단 및 권한·실패 처리를 구현했다. 독립 테스트 72개, 전체 회귀 364개 통과 보고. PR 제출·미병합. 과거 실측 기록과 최신 오프라인 검증을 구분하며 최신 실제 Gemini 재호출은 수행하지 않았다. [PR #90](https://github.com/Agent-Project-2/agent-proj/pull/90)
- **NPC 상태 MCP 도구 (#81):** 기억·관계 조회와 정보 전달 도구 3종 구현, 인증·권한·승인 이벤트·중복·복원 검증. 신규 테스트 34개, 전체 회귀 326개 통과 보고. PR 제출·미병합; 실제 서버 등록 및 연동은 후속 범위다. [PR #91](https://github.com/Agent-Project-2/agent-proj/pull/91)
- **NPC 이름·ID 및 사건 버전 전환 (#77):** 전환 계획과 보존 기준을 수립하고 A 담당 사건 원본·계약 예시·NPC 상태·테스트 18개 파일을 동기화했다. 전체 회귀 297개 통과, 기존 사건 진실·증거·아트 보존 및 저장본 복원 검증 보고. Draft PR 제출; B 서버 교차 판정 3건 실패는 #79 동기화 및 #80 공동 검증 대상으로 남아 있다. [PR #92](https://github.com/Agent-Project-2/agent-proj/pull/92)

### 검증 및 문제 해결

- **런타임 안정성:** 구조화 응답의 필수 ID 누락을 보완하고 동일 조건을 재검증했다. 실제 Gemini·MCP 실행에서 승인 후 수신 기억의 변화와 고정 사실 유지 여부를 확인했으며, 공급자·예산 장애 Mock과 실제 로컬 MCP 장애를 구분해 기록했다. [#4](https://github.com/Agent-Project-2/agent-proj/issues/4)
- **교차 호환성과 통합 위험:** 소문 전달 원인 결함과 F-09 교차 호환성 문제를 재현·보완했다. 관계 문맥, 권한 거부, 과거 실측 해시의 재현 범위를 분리하고 독립 구현과 실제 제품 통합의 완료 기준을 대조했다. 이름 전환 후 발생한 판정 불일치의 재현 조건과 후속 동기화 범위도 인계했다. [PR #51](https://github.com/Agent-Project-2/agent-proj/pull/51) · [PR #72](https://github.com/Agent-Project-2/agent-proj/pull/72) · [PR #90](https://github.com/Agent-Project-2/agent-proj/pull/90) · [PR #92](https://github.com/Agent-Project-2/agent-proj/pull/92)

### 프로젝트 관리 및 협업 조율

- **역할·협업 구조 정비:** 코드 충돌과 작업 의존성을 줄이기 위해 기존 플레이어·NPC 중심 분담을 게임 시스템·AI 에이전트 중심으로 재설계했다. 게임·에이전트·공동 작업의 세부 담당안을 직접 작성하고 대화 UI와 AI 판단 로직의 경계를 정의했다. 이에 맞춰 `game/`, `agent/`, `shared/`, `docs/`, `.github/` 등을 포함한 디렉터리 구조안을 직접 설계·제시했으며 B가 이를 저장소와 협업 문서에 반영했다. 교수 제공 PRD 양식 적용 및 한국어 커밋 설명을 제안하고, 상대 승인 필수·squash merge 설정을 적용하여 보호 규칙을 검증했다. [#2](https://github.com/Agent-Project-2/agent-proj/issues/2) · [역할 분담 회의록](meetings/2026-11-24.md) · [PR #26](https://github.com/Agent-Project-2/agent-proj/pull/26) · [PR #27](https://github.com/Agent-Project-2/agent-proj/pull/27) · [PR #29](https://github.com/Agent-Project-2/agent-proj/pull/29)
- **개발 일정 및 업무 관리:** 전체 개발 일정과 통합·QA·제출 준비 목표를 수립하고, 선행 의존성·MCP 역할·PR 병합 순서를 조정했다. 개인 이슈 자율 분리 규칙을 제안하고 개인 구현·독립 검증과 공동 검증의 종료 조건을 분리했다. [PR #38](https://github.com/Agent-Project-2/agent-proj/pull/38) · [PR #49](https://github.com/Agent-Project-2/agent-proj/pull/49) · [#5](https://github.com/Agent-Project-2/agent-proj/issues/5) · [#14](https://github.com/Agent-Project-2/agent-proj/issues/14) · [#21](https://github.com/Agent-Project-2/agent-proj/issues/21)
- **기술적 조율:** 중복 문서 작성 대신 양측 구현 차이를 중심으로 공통 계약을 검토하는 방식을 제안했다. 증거·면담·권한·이벤트·저장·엔딩·NPC 식별자 등 7개 쟁점을 정리하고 NPC 판단과 서버 승인·실행의 책임을 구분했다. [계약 검토 회의록](meetings/2026-12-03.md) · [#76](https://github.com/Agent-Project-2/agent-proj/issues/76)

### 코드 리뷰 및 품질 관리

- **계약·서버 안정성 검토:** 잘못된 입력 타입과 상태 버전 검증, 수첩·판정 요청의 오류 처리, 이벤트 커서·재시도 규격을 검토하고 보완을 요청했다. SQLite 커밋 실패 후 후속 요청 장애를 로컬에서 재현하여 롤백·복구 테스트 추가를 요청했다. 증거 시각·알리바이와 요청 ID 처리도 대조했다. [PR #53](https://github.com/Agent-Project-2/agent-proj/pull/53) · [PR #61](https://github.com/Agent-Project-2/agent-proj/pull/61) · [PR #65](https://github.com/Agent-Project-2/agent-proj/pull/65) · [PR #68](https://github.com/Agent-Project-2/agent-proj/pull/68) · [PR #69](https://github.com/Agent-Project-2/agent-proj/pull/69)
- **게임·화면 검토:** 사건 설계와 증거 공개·해금 조건, 면담 응답 경계, NPC 아트·조사 화면을 검토했다. 미확정 요청의 ID 유실 및 중복 실행 위험, 이미지 로딩 실패 시 대체 화면 처리 등을 지적했다. #70·#71은 미병합 상태다. [PR #57](https://github.com/Agent-Project-2/agent-proj/pull/57) · [PR #58](https://github.com/Agent-Project-2/agent-proj/pull/58) · [PR #59](https://github.com/Agent-Project-2/agent-proj/pull/59) · [PR #66](https://github.com/Agent-Project-2/agent-proj/pull/66) · [PR #67](https://github.com/Agent-Project-2/agent-proj/pull/67) · [PR #70](https://github.com/Agent-Project-2/agent-proj/pull/70) · [PR #71](https://github.com/Agent-Project-2/agent-proj/pull/71)

### 문서화 및 발표 준비

- PRD·TodoList·AGENTS.md·README·협업 ADR 등 공통 문서의 요구사항과 개발 계획을 전반적으로 검토·보완했다. 상세 기술 요구사항 분리, 공통 개발·검증 지침, 변경 이력·이슈 양식·평가 증빙 기준을 마련하고 문서 간 일관성을 정비했다. 최초 문서 작성과 후속 요구사항 설계·수정 기여를 구분한다. [PR #33](https://github.com/Agent-Project-2/agent-proj/pull/33) · [PR #38](https://github.com/Agent-Project-2/agent-proj/pull/38) · [PR #41](https://github.com/Agent-Project-2/agent-proj/pull/41) · [PR #44](https://github.com/Agent-Project-2/agent-proj/pull/44)
- 회의록 양식과 누락 회의록을 보완하고 런타임·관계·심문·Skills·도구의 개발 기록, 검증 결과 및 기술 인계 문서를 정리했다. 발표 근거 정리는 #85에서 관리한다. [PR #30](https://github.com/Agent-Project-2/agent-proj/pull/30) · [PR #31](https://github.com/Agent-Project-2/agent-proj/pull/31) · [PR #32](https://github.com/Agent-Project-2/agent-proj/pull/32) · [PR #37](https://github.com/Agent-Project-2/agent-proj/pull/37) · [PR #47](https://github.com/Agent-Project-2/agent-proj/pull/47) · [PR #87](https://github.com/Agent-Project-2/agent-proj/pull/87)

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
- **NPC 행동 실행과 MCP 연결 (#82·#16·#14):** NPC 이동 요청 검증·실행, NPC 도구 서버 등록과 정보 전달 호스트 함수, 사건 데이터 발췌로 전달 후보 공급, 자발적 자료 제공(E08·E15, E13·E14·E16, E09 발췌별), 증거 제시 면담 응답의 잠금 밖 대기. 병합; 만남 요청은 PR 제출·리뷰 대기. [PR #122](https://github.com/Agent-Project-2/agent-proj/pull/122) · [PR #123](https://github.com/Agent-Project-2/agent-proj/pull/123) · [PR #135](https://github.com/Agent-Project-2/agent-proj/pull/135) · [PR #138](https://github.com/Agent-Project-2/agent-proj/pull/138) · [PR #139](https://github.com/Agent-Project-2/agent-proj/pull/139) · [PR #145](https://github.com/Agent-Project-2/agent-proj/pull/145) · [PR #150](https://github.com/Agent-Project-2/agent-proj/pull/150) · [PR #152](https://github.com/Agent-Project-2/agent-proj/pull/152) · [PR #155](https://github.com/Agent-Project-2/agent-proj/pull/155)
- **면담·판정·엔딩 화면 연결 (#8·#13·#15·#39):** 공식 진술 승인과 구조화 면담 응답, 진술 조합·E09 발췌 채점, 확정 판정 뒤 주민 마지막 대사 표시와 반응기에 승인된 공식 진술 전달, 면담에서 수첩 근거 고르기, 인물 관계 탭, 주민 초상화·그림 연결, 주민 행동의 지도 반영. 병합; 실제 외부 모델 응답 표시는 A의 #16 검증과 함께 확인한다. [PR #115](https://github.com/Agent-Project-2/agent-proj/pull/115) · [PR #120](https://github.com/Agent-Project-2/agent-proj/pull/120) · [PR #125](https://github.com/Agent-Project-2/agent-proj/pull/125) · [PR #133](https://github.com/Agent-Project-2/agent-proj/pull/133) · [PR #134](https://github.com/Agent-Project-2/agent-proj/pull/134) · [PR #146](https://github.com/Agent-Project-2/agent-proj/pull/146) · [PR #148](https://github.com/Agent-Project-2/agent-proj/pull/148) · [PR #149](https://github.com/Agent-Project-2/agent-proj/pull/149) · [PR #153](https://github.com/Agent-Project-2/agent-proj/pull/153) · [PR #154](https://github.com/Agent-Project-2/agent-proj/pull/154)

### 검증 및 문제 해결

- **서버·계약 검증:** 입력 타입·버전 및 수첩·판정 검증 오류를 보완하고 회귀 테스트를 추가했다. 실제 MCP 프로토콜·권한·트랜잭션을 검증하고 SQLite 커밋 실패 후 롤백·복구 테스트를 추가했다. [PR #53](https://github.com/Agent-Project-2/agent-proj/pull/53) · [PR #65](https://github.com/Agent-Project-2/agent-proj/pull/65) · [PR #68](https://github.com/Agent-Project-2/agent-proj/pull/68)
- **화면·실행 검증:** 장소 5곳·조사 대상 19건을 브라우저와 서버에서 대조하고 해금·목표 표시를 보완했다. 깨끗한 체크아웃 실행, Mock 오류·초기화, 데스크톱·모바일 에뮬레이션을 검증했다. 실제 휴대폰·Safari·Firefox는 미검증 범위다. [PR #67](https://github.com/Agent-Project-2/agent-proj/pull/67) · [PR #70](https://github.com/Agent-Project-2/agent-proj/pull/70) · [PR #71](https://github.com/Agent-Project-2/agent-proj/pull/71)
- **제품 연동·공동 검증의 B 측 확인 (#14·#17·#19·#20·#80):** A의 제품 조립 위에서 실제 MCP 호출 전후 상태·거부·중복 18건, 재시작 후 게임·NPC 저장본 재개, 고정 모델 브라우저 플레이로 두 수사 경로와 엔딩을 검증했다. 새 체크아웃에서 A의 실행 절차를 재현하며 린트 문제와 판정만 남은 세션의 시작 화면 결함을 고쳤고, A 예시와 서버의 호환성을 대조했다. #151·#156·#158 병합, #161·#162 리뷰 대기; 실제 외부 LLM 실행과 공동 대조는 남아 있다. [PR #151](https://github.com/Agent-Project-2/agent-proj/pull/151) · [PR #156](https://github.com/Agent-Project-2/agent-proj/pull/156) · [PR #158](https://github.com/Agent-Project-2/agent-proj/pull/158) · [PR #161](https://github.com/Agent-Project-2/agent-proj/pull/161) · [PR #162](https://github.com/Agent-Project-2/agent-proj/pull/162)

### 프로젝트 관리 및 협업 조율

- 초기 GitHub·개발 환경을 구성하고 A가 작성한 역할 분담안과 디렉터리 구조 제안, 협업 규칙 개선 사항을 실제 저장소·문서에 반영했다. 브랜치 규칙과 리뷰 언어의 정비도 제안했다. A와 일정·MCP 담당 범위·엔딩 UI·개인 이슈 분리 방식을 협의하고 게임 구현 결과와 계약 차이 및 후속 검토 사항을 공유했다. [역할 분담 회의록](meetings/2026-11-24.md) · [일정 협의 회의록](meetings/2026-11-29.md) · [계약 검토 회의록](meetings/2026-12-03.md)

### 코드 리뷰 및 품질 관리

- A의 CASE 01 원안 및 최종 설계, 개발 지침·회의록·계약·런타임·NPC 상태·관계·심문 관련 PR을 검토·승인했다. 실제 승인 기록과 작성·구현 기여는 구분한다. [PR #35](https://github.com/Agent-Project-2/agent-proj/pull/35) · [PR #42](https://github.com/Agent-Project-2/agent-proj/pull/42) · [PR #43](https://github.com/Agent-Project-2/agent-proj/pull/43) · [PR #45](https://github.com/Agent-Project-2/agent-proj/pull/45) · [PR #51](https://github.com/Agent-Project-2/agent-proj/pull/51) · [PR #62](https://github.com/Agent-Project-2/agent-proj/pull/62) · [PR #72](https://github.com/Agent-Project-2/agent-proj/pull/72)

### 문서화 및 발표 준비

- 초기 PRD·TodoList 및 일반 이슈 22건, 역할·협업 지침, 교수 제공 양식에 맞춘 PRD 재구성, 게임 계약·실행 안내 문서를 작성했다. A의 후속 문서 보완과 구분한다. [PR #22](https://github.com/Agent-Project-2/agent-proj/pull/22) · [PR #23](https://github.com/Agent-Project-2/agent-proj/pull/23) · [PR #25](https://github.com/Agent-Project-2/agent-proj/pull/25) · [PR #26](https://github.com/Agent-Project-2/agent-proj/pull/26) · [PR #29](https://github.com/Agent-Project-2/agent-proj/pull/29) · [PR #55](https://github.com/Agent-Project-2/agent-proj/pull/55) · [PR #70](https://github.com/Agent-Project-2/agent-proj/pull/70)
- 게임 구현·화면·시연 절차와 검증 근거(#86), 발표 초안의 B 담당 부분(5-11)을 작성했다. 발표 자료 통합·공동 시연은 #21에서 진행한다. [게임 구현·시연 근거](game-implementation-b.md) · [발표 초안 B](presentation/b-draft.md)

AI 활용: 초기 문서는 Codex, 최근 게임 구현·테스트·문서화는 Claude Code, 아트 제작은 PixelLab MCP 및 Python 보정을 활용했다. 개발자의 선택·직접 수정·검토와 AI 보조 작업은 구분한다.

## 3. 공동 기여 및 의사결정

- **개발 방향:** B의 이미지 비용·일관성 문제 제기와 A의 사전 설계 사건 제안을 바탕으로 사건 1건 우선 제작에 합의했다. 장소 5곳은 B, 네 기본 엔딩 및 적응형 엔딩은 A의 제안으로 공동 채택했다.
- **역할 및 협업 체계:** A가 설계한 역할 분담안·디렉터리 구조안을 B와 협의해 반영했으며, MCP 역할, 전체 일정과 협업 규칙을 협의했다. 문서 브랜치·회의록 양식의 PR #30·#31은 A 작성 PR이며 B 공동 작성 표시를 보존한다.
- **공통 계약 및 통합:** 양측의 계약 초안·예시·Mock·세부 규격은 각자의 기여로 구분한다. 공동 계약 확정, 실제 양측 연동, 통합 QA 및 발표는 완료 근거가 확인되면 갱신한다. [#73](https://github.com/Agent-Project-2/agent-proj/issues/73) · [#76](https://github.com/Agent-Project-2/agent-proj/issues/76) · [#80](https://github.com/Agent-Project-2/agent-proj/issues/80)

## 4. 기록 기준

- 주요 업무 및 산출물을 중심으로 갱신한다. 연락·단순 일정 조율·개별 승인 횟수는 별도 실적으로 나열하지 않는다.
- 제안·작성·구현·검토와 공동 결정을 구분하고, 담당 배정 또는 PR 수만으로 기여도를 판단하지 않는다. 미채택·대체 PR과 반복 회귀 수치를 중복 집계하지 않는다.
- 테스트는 관련 PR의 보고값이며 독립·Mock·실제 실행·제품 통합을 구분한다. 작성자·기존 근거와 상세 이력은 GitHub에서 보존한다. [정비 전 기여 기록](https://github.com/Agent-Project-2/agent-proj/blob/42adcb46733a4b03489a6f3f8c55808a823a434b/docs/contributions.md)도 참조할 수 있다. 개인 대화 원문 및 감정적 기록은 게시하지 않는다.
