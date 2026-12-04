# Runs the code cells of notebooks/week8_web_v2_colab.ipynb outside Colab (as a kernel would), in a temporary folder: download of the page zip from its
# Google Drive share link, fingerprint check, unpacking, web server. Then opens the served page in headless Chromium and checks that it loads without errors.
# Usage: python tests/check_colab_notebook.py   (needs internet and playwright with Chromium)
import contextlib
import io
import json
import os
import sys
import tempfile
from pathlib import Path

from playwright.sync_api import sync_playwright

NB = Path(__file__).resolve().parents[1] / "notebooks/week8_web_v2_colab.ipynb"
work = tempfile.mkdtemp(prefix="bp_colab_check_")
os.chdir(work)
ns = {"__name__": "__main__"}
for i, c in enumerate(cl for cl in json.load(open(NB))["cells"] if cl["cell_type"] == "code"):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        exec(compile("".join(c["source"]), f"cell{i}", "exec"), ns)
    first = buf.getvalue().strip().splitlines()[:1]
    print(f"cell {i}:", first[0][:150] if first else "")
errs = []
try:
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(viewport={"width": 1440, "height": 900})
        pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.goto(f"http://127.0.0.1:{ns['PORT']}/index.html?lang=en", wait_until="load")
        pg.wait_for_function("window.__bp !== undefined", timeout=40000)
        pg.wait_for_timeout(1500)
        print("page:", pg.evaluate("document.querySelector('h1').innerText"), "| pre/post-flood hospital 60 min:",
              pg.evaluate("[__bp.D.meta.health60.P, __bp.D.meta.health60.Q]"))
        b.close()
finally:
    ns["server"].terminate()
print("no console errors" if not errs else f"console errors: {errs[:3]}")
sys.exit(1 if errs else 0)
