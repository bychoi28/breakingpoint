# Builds the folder to publish on GitHub Pages: dist/pages/ = the page web_v2/ (index.html, method.html, app.js, style.css, data/) plus .nojekyll,
# and checks it in headless Chromium (loads in three languages, no console errors, the Method page opens). Nothing is pushed: publishing (a repository
# under the chosen account, a commit and a push, then Settings -> Pages) is done only after the user's go.
# Usage: python docs/report/make_pages_site.py   (needs playwright with Chromium; Leaflet, Chart.js and the Nepali font come from the internet)
import hashlib
import shutil
import subprocess
import sys
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

REPO = Path(__file__).resolve().parents[2]
SRC, OUT = REPO / "web_v2", REPO / "dist/pages"
FILES = ["index.html", "method.html", "app.js", "style.css"]

if OUT.exists():
    shutil.rmtree(OUT)
(OUT / "data").mkdir(parents=True)
for f in FILES:
    shutil.copyfile(SRC / f, OUT / f)
for f in sorted((SRC / "data").iterdir()):
    if f.is_file():
        shutil.copyfile(f, OUT / "data" / f.name)
(OUT / ".nojekyll").write_text("")          # serve the files as they are (no Jekyll processing)
files = sorted(p for p in OUT.rglob("*") if p.is_file())
size = sum(p.stat().st_size for p in files)
print(f"wrote {OUT} ({len(files)} files, {size / 1e6:.2f} MB)")
digest = hashlib.sha256(b"".join(p.relative_to(OUT).as_posix().encode() + p.read_bytes() for p in files)).hexdigest()
print("fingerprint of the folder:", digest[:16])

PORT = 8796
srv = subprocess.Popen([sys.executable, "-m", "http.server", str(PORT), "--bind", "127.0.0.1"], cwd=OUT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
time.sleep(1.2)
errs = []
try:
    with sync_playwright() as p:
        b = p.chromium.launch()
        for lang in ("ko", "en", "ne"):
            pg = b.new_page(viewport={"width": 1280, "height": 800})
            pg.on("console", lambda m, l=lang: errs.append((l, m.text)) if m.type == "error" else None)
            pg.on("pageerror", lambda e, l=lang: errs.append((l, str(e))))
            pg.goto(f"http://127.0.0.1:{PORT}/?lang={lang}", wait_until="load")          # served as the folder root, as on GitHub Pages
            pg.wait_for_function("window.__bp !== undefined", timeout=40000)
            pg.wait_for_timeout(1200)
            h = pg.evaluate("[__bp.D.meta.health60.P, __bp.D.meta.health60.Q]")
            pg.click("#methodLink"); pg.wait_for_load_state("load"); pg.wait_for_timeout(500)
            title = pg.evaluate("[...document.querySelectorAll('h1')].filter(e => e.offsetParent !== null).map(e => e.innerText).join(' + ')")
            pg.go_back(); pg.wait_for_function("window.__bp !== undefined", timeout=40000)
            print(f"{lang}: hospital 60 min {h[0]}% -> {h[1]}% | Method page: {title} | back on the map")
            pg.close()
        b.close()
finally:
    srv.terminate()
print("no console errors" if not errs else f"console errors: {errs[:4]}")
sys.exit(1 if errs else 0)
