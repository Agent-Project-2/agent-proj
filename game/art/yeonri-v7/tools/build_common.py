"""v7 빌드 공통: make.py와 같은 방식으로 page.html의 @@파일@@ 자리를 채운다(Playwright 없이)."""

import base64
import re
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
MARKER = re.compile(
    r"data:image/png;base64,STILL(\d+)|DETAILS|NIGHTPLATES|HALOPLATES|@@positions@@"
)


def _image(path: Path) -> str:
    return "data:image/png;base64," + base64.b64encode(path.read_bytes()).decode()


def source(name: str) -> str:
    """make.py source()와 같다. mini/ 조각, 글꼴·음원 base64, PNG 데이터 URI, @@이름@@ 재귀 치환."""
    if name.startswith("mini/"):
        f, start, end = {
            "mesh": ("mesh.js", "const PI=", "function loft("),
            "roof": ("cafe/market.js", "function roof(", "function windowpane("),
            "gl": ("engine.js", "function program(", "// Two ink tones"),
            "ramp": ("engine.js", "let ramp=[]", "const palette="),
            "grade": ("engine.js", "float k=dot(col,vec3(.3,.59,.11));", "if(kind==2)col="),
        }[name[5:]]
        src = (SCRIPTS / f).read_text(encoding="utf8")
        a = src.index(start)
        return src[a : src.index(end, a)].replace("Float32Array(42000000)", "Float32Array(550000)")
    if name.endswith((".woff2", ".mp3")):
        return base64.b64encode((SCRIPTS / name).read_bytes()).decode()
    if name == "positions":
        return "@@positions@@"
    if name.endswith(".png"):
        return _image(SCRIPTS / name)
    text = (SCRIPTS / ("app.js" if name == "app" else name)).read_text(encoding="utf8")
    return re.sub(r"@@([\w./-]+)@@", lambda m: source(m[1]), text)
