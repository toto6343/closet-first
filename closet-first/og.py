"""공유 그림(1200x630 PNG)을 만든다. 제목이나 옷 종류를 바꿨을 때만 다시 실행한다.

    python og.py      Edge 나 Chrome 을 화면 없이 띄워 찍고 src/og/ 에 저장
"""
import html
import re
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import content as c

ROOT = Path(__file__).parent
OUT = ROOT / "src" / "og"
BROWSERS = [r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
            r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
            r"C:\Program Files\Google\Chrome\Application\chrome.exe", "google-chrome", "chromium"]
CSS = """
html,body{width:1200px;height:630px;overflow:hidden}
.tag{position:absolute;left:70px;top:45px;width:1060px;height:540px;padding:46px 60px}.tag::before{inset:14px;border-width:3px}
.name{position:static;color:var(--ink);background:none;margin:0;padding:0;font-size:34px}
h1{font-size:82px;line-height:1.2;margin:12px 0 0;word-break:keep-all}
.symbols{position:absolute;left:60px;right:60px;bottom:40px;margin:0;padding:26px 0 0;border:0;border-top:3px solid var(--rule)}
.symbols li,.symbols .on{font-size:27px;font-weight:700;color:var(--ink)}.symbols svg,.symbols .on svg{width:72px;stroke:var(--ink);stroke-width:3}
"""


def title(key):
    return "사기 전에,<br>집에 있는 옷부터" if key == "home" else f'{html.escape(c.KINDS[key]["label"])},<br>새로 사야 할까?'


def markup(key):
    fabric = "padding" if key == "home" else c.KINDS[key]["garment"]
    icons = re.findall(r"^  \w+: \[\"(.+?)\", '(<path.+?)'\]", (ROOT / "src" / "app.js").read_text(encoding="utf-8"), re.M)
    assert len(icons) == 5
    items = "".join(f'<li><svg viewBox="0 0 48 48">{path}</svg>{label}</li>' for label, path in icons)
    return (f'<!doctype html><html lang="ko"><meta charset="utf-8">'
            f'<link rel="stylesheet" href="{(ROOT / "src" / "style.css").as_uri()}"><style>{CSS}</style>'
            f'<body data-fabric="{fabric}"><div class="tag"><div class="name">옷장부터</div><h1>{title(key)}</h1>'
            f'<ul class="symbols">{items}</ul></div></body></html>')


def shoot(browser, key):
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
        page, shot = Path(d) / "p.html", Path(d) / "p.png"
        page.write_text(markup(key), encoding="utf-8")
        subprocess.run([browser, "--headless=new", f"--user-data-dir={d}/profile", "--no-first-run", "--disable-gpu",
                        "--hide-scrollbars", "--force-device-scale-factor=1", "--window-size=1200,630",
                        "--virtual-time-budget=8000", f"--screenshot={shot}", page.as_uri()],
                       check=True, capture_output=True, timeout=50)
        shutil.copyfile(shot, OUT / f"{key}.png")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    browser = next((b for b in BROWSERS if Path(b).exists() or shutil.which(b)), None)
    if not browser:
        sys.exit("Edge 나 Chrome 을 찾지 못했습니다.")
    OUT.mkdir(exist_ok=True)
    keys = ["home", *c.KINDS]
    with ThreadPoolExecutor(4) as pool:
        list(pool.map(lambda k: shoot(browser, k), keys))
    print(f"공유 그림 {len(keys)}장을 만들었습니다: {OUT}")
