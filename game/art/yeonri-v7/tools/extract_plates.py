"""원본 v7 단일 HTML(Yeonri-Village-v7.html)에서 미리 렌더링된 장면 이미지를 한 번 추출한다.

v7 렌더링을 다시 하지 않고 원본 픽셀을 그대로 쓰기 위한 도구다. 원본 page.html(v7 그대로)을 조립해
고정 문구 사이의 값을 원본 HTML에서 잘라 낸다. 배포 화면은 3배율(level 1)만 쓰므로 그 장면과 상세·밤
이미지만 파일로 남기고, 쓰지 않는 2·4·5배 자리는 빈 값으로 둔다.

사용: python extract_plates.py <원본 v7 HTML> <원본 v7 page.html이 있는 scripts 폴더> <출력 폴더>
"""

import base64
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_common  # noqa: E402

SCENES = 10
USED_LEVEL = 1


def main(built_path: str, original_scripts: str, out_dir: str) -> None:
    build_common.SCRIPTS = Path(original_scripts).resolve()
    page = build_common.source("page.html")
    built = Path(built_path).read_text(encoding="utf8")
    parts = build_common.MARKER.split(page)
    markers = list(build_common.MARKER.finditer(page))
    # split은 캡처 그룹도 돌려주므로 리터럴 조각만 고른다.
    literals = parts[0::2]
    pos = 0
    assert built.startswith(literals[0])
    pos = len(literals[0])
    values = []
    for marker, literal in zip(markers, literals[1:], strict=True):
        end = built.index(literal, pos) if literal else len(built)
        values.append((marker, built[pos:end]))
        pos = end + len(literal)
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)

    def save(name: str, uri: str) -> str:
        if not uri.startswith("data:image/png;base64,"):
            return ""
        (out / name).write_bytes(base64.b64decode(uri.split(",", 1)[1]))
        return name

    plates = {"still": {}, "details": [], "night": [], "halo": [], "positions": None}
    for marker, value in values:
        text = marker.group(0)
        if marker.group(1) is not None:
            n = int(marker.group(1))
            if n // SCENES == USED_LEVEL and n not in plates["still"]:
                plates["still"][n] = save(f"still-{n:02}.png", value)
        elif text == "DETAILS" and not plates["details"]:
            plates["details"] = [
                save(f"detail-{i:02}.png", u) for i, u in enumerate(json.loads(value))
            ]
        elif text == "NIGHTPLATES" and not plates["night"]:
            items = json.loads(value)
            used = set(range(USED_LEVEL * SCENES, USED_LEVEL * SCENES + SCENES)) | set(
                range(4 * SCENES, len(items))
            )
            plates["night"] = [
                save(f"night-{i:02}.png", u) if i in used else "" for i, u in enumerate(items)
            ]
        elif text == "HALOPLATES" and not plates["halo"]:
            items = json.loads(value)
            used = {USED_LEVEL * SCENES + r for r in range(SCENES)} | {
                4 * SCENES + USED_LEVEL * SCENES + r for r in range(SCENES)
            }
            plates["halo"] = [
                save(f"halo-{i:02}.png", u) if i in used else "" for i, u in enumerate(items)
            ]
        elif text == "@@positions@@" and plates["positions"] is None:
            plates["positions"] = json.loads(value)
    plates["still"] = {str(k): v for k, v in sorted(plates["still"].items())}
    (out / "plates.json").write_text(json.dumps(plates, ensure_ascii=False), encoding="utf8")
    print(out, len(list(out.glob("*.png"))), "files")


if __name__ == "__main__":
    main(*sys.argv[1:4])
