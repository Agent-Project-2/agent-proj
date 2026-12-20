"""v7 화면을 다시 조립한다. 렌더링은 다시 하지 않고 추출한 장면 이미지(game/client/yeonri/plates)를 쓴다.

scripts의 page.html과 각 조각을 make.py와 같은 방식으로 채우고, 미리 렌더링한 이미지 자리에는 데이터
URI 대신 같은 출처의 이미지 경로를 넣어 game/client/index.html로 쓴다. 장면·조명·카메라 코드는 그대로다.

사용: python relink.py  (저장소 어디서든)
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_common  # noqa: E402

CLIENT = Path(__file__).resolve().parents[3] / "client"
PLATES = CLIENT / "yeonri" / "plates"
URL = "/yeonri/plates/"


def main() -> None:
    plates = json.loads((PLATES / "plates.json").read_text(encoding="utf8"))
    url = lambda name: URL + name if name else ""  # noqa: E731
    page = build_common.source("page.html")

    def fill(match):
        text = match.group(0)
        if match.group(1) is not None:
            return url(plates["still"].get(match.group(1), ""))
        if text == "DETAILS":
            return json.dumps([url(n) for n in plates["details"]])
        if text == "NIGHTPLATES":
            return json.dumps([url(n) for n in plates["night"]])
        if text == "HALOPLATES":
            return json.dumps([url(n) for n in plates["halo"]])
        return json.dumps(plates["positions"])

    page = build_common.MARKER.sub(fill, page)
    out = CLIENT / "index.html"
    out.write_text(page, encoding="utf8")
    print(out, len(page))


if __name__ == "__main__":
    main()
