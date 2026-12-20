# 연리마을 v7

완성 HTML은 브라우저에서 직접 열 수 있다. 첫 사용자 입력으로 음향이 활성화된다.

- 조사 대상이나 이름표를 더블 클릭해 확대한다. 장면을 다시 더블 클릭하거나 Esc로 축소한다.
- 지도에서 현재 장소를 다시 선택하면 실내와 외부를 전환한다. 의료원은 골목을 포함한다. 좌우 방향키로도 이동한다.
- 좁은 창에서는 드래그로 잘린 영역을 살핀다. 넓은 창의 실시간 모드에서는 드래그로 회전하고 Shift와 함께 드래그해 좌우로 이동한다.
- M 키로 배경 음악과 효과음을 함께 끄거나 켠다.

## 빌드

Python 3 및 Playwright와 Chromium이 필요하다. Chromium이 PATH에 없으면 CHROMIUM 환경 변수에 실행 파일 경로를 지정한다. scripts 폴더에서 `python make.py`를 실행하면 상위에 Yeonri-Village.html이 생성된다.

v6의 3배율 렌더링을 유지한다. game.css와 info.js에서 창 크기에 맞춰 화면과 조사 좌표를 함께 조정한다. 이전 도구 모음의 요소는 내부 장면 전환과 빌드 호환용으로 숨기고 사용자 입력에서 제외한다. 기존 개발용 버튼을 직접 클릭하는 v6 검사 스크립트는 배포용 화면에서 사용하지 않는다.

## 저장소에서의 빌드와 데이터 연결

배포 화면(`game/client/index.html`)은 이 폴더의 `scripts`를 조립한 생성물이다. 렌더링은 다시 하지 않는다.

- `tools/extract_plates.py`: 원본 v7 단일 HTML에서 미리 렌더링한 장면·상세·밤 이미지를 한 번 추출해 `game/client/yeonri/plates`에 둔다. 배포 화면은 3배율만 쓰므로 2·4·5배 장면은 빈 값으로 둔다.
- `tools/relink.py`: `scripts/page.html`을 make.py와 같은 방식으로 채우고, 이미지 자리에 `/yeonri/plates/` 경로를 넣어 `game/client/index.html`을 쓴다. scripts를 고친 뒤에는 이것만 다시 실행한다(`python game/art/yeonri-v7/tools/relink.py`).
- 실제 데이터 연결: `scripts/bridge.js`가 v7 장면·조사 위치 번호를 서버의 장소·조사 대상·증거·주민 ID와 잇고, `game/client/src/yeonri/live.js`(모듈)가 서버 상태와 요청(이동·조사·면담·수첩 기록·최종 보고)을 채운다. 요청 재시도·서버 깨우기·주민 행동 동기화는 이전 화면의 모듈을 그대로 쓴다.
- 이전 수첩 화면은 `/casebook.html`에 남아 있다.
