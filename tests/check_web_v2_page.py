# Browser check of the second web page (web_v2/): serves it locally, opens it in headless Chromium in Korean, English and Nepali and in both themes,
# scrolls through every chapter, and checks the numbers that the page computes itself (routes against the stored travel times, the flood card, the
# "where to watch out" chapter, a simulation run, the assumptions panel). Prints a short report and exits with 1 if anything failed.
# Usage: python tests/check_web_v2_page.py [screenshot folder]   (needs playwright with Chromium; Leaflet and Chart.js come from the internet)
import subprocess
import sys
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

WEB = Path(__file__).resolve().parents[1] / "web_v2"
SHOTS = Path(sys.argv[1]) if len(sys.argv) > 1 else None
PORT = 8797
FAIL = []


def check(cond, what):
    print(("  ok   " if cond else "  FAIL ") + what)
    if not cond:
        FAIL.append(what)


srv = subprocess.Popen([sys.executable, "-m", "http.server", str(PORT), "--bind", "127.0.0.1"], cwd=WEB, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
time.sleep(1.2)
try:
    with sync_playwright() as p:
        b = p.chromium.launch()
        for lang, theme in (("ko", "dark"), ("en", "light"), ("ne", "dark")):
            print(f"== {lang}, {theme}")
            pg = b.new_page(viewport={"width": 1440, "height": 900})
            errs = []
            pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
            pg.on("pageerror", lambda e: errs.append(str(e)))
            pg.goto(f"http://127.0.0.1:{PORT}/index.html?lang={lang}", wait_until="load")
            pg.wait_for_function("window.__bp !== undefined", timeout=40000)
            pg.wait_for_timeout(1200)
            pg.click(f".themes button[data-theme-set={theme}]")
            for ch in pg.evaluate("__bp.chapters.map(c => c.id)"):
                pg.evaluate("(c) => __bp.goto(c, 0.4)", ch)
                pg.wait_for_timeout(700)
                if SHOTS:
                    SHOTS.mkdir(parents=True, exist_ok=True)
                    pg.screenshot(path=str(SHOTS / f"{lang}_{theme}_{ch}.png"))
            if lang == "ko":
                rc = pg.evaluate("__bp.routeCheck()")
                print("  route check:", rc)
                check(rc["all"]["differ"] == 0, "browser routes equal all stored travel times")
                fl = pg.evaluate("(() => { const F = __bp.FL; return F ? {goneN: F.goneN, goneIn: F.goneIn, people: F.lost.health.people, cells: F.lost.health.cells.length, inside: F.lost.health.inside, insideShare: F.insideShare} : null; })()")
                print("  flood card:", fl)
                check(fl is not None and fl["goneN"] == pg.evaluate("__bp.D.gone.reduce((a, b) => a + b, 0)"), "flood card counts every lost piece")
                pg.evaluate("__bp.goto('watch', 0)"); pg.wait_for_timeout(1500)
                print("  watch:", pg.evaluate("document.getElementById('hzStat').innerText.replace(/\\n/g, ' | ')"))
                for hz in ("slides15", "flood25"):              # the 2015 landslides and the 2025 flood (since 2026-12-03)
                    pg.click(f"[data-hz={hz}]"); pg.wait_for_timeout(900)
                    st_ = pg.evaluate("document.getElementById('hzStat').innerText.replace(/\\n/g, ' | ')")
                    print(f"  watch {hz}:", st_[:150])
                    check(pg.evaluate("__bp.S.hz") == hz and "km" in st_, f"watch chapter shows the {hz} sites")
                    if SHOTS:
                        pg.screenshot(path=str(SHOTS / f"ko_watch_{hz}.png"))
                pg.click("[data-hz=all]"); pg.wait_for_timeout(300)
                rv = pg.evaluate("""() => { let out = null;
                    __bp.runJob({st: 'P', methods: ['river_first'], nFor: () => 20, seed: 7}, null, r => { out = r; }, true);
                    const c = out.river_first.curves.health.mean, st = __bp.D.sim.P.steps, stored = __bp.D.sim.P.curves.river_first.health.mean;
                    return {uncut: c[0], at30: c[st.indexOf(30)], stored30: stored[st.indexOf(30)], example: out.river_first.curves.example}; }""")
                print("  river-first fresh run (20 draws):", rv)
                check(abs(rv["at30"] - rv["stored30"]) < 3, "fresh river-first run agrees with the stored curve at 30% cut (within 3 points)")
                check(rv["example"] is not None, "fresh runs pick the draw closest to the median as the example")
                pg.evaluate("__bp.goto('lab', 0.05)"); pg.wait_for_timeout(1000)
                pg.click("[data-preset=more]")
                pg.wait_for_function("__bp.S.st === 'Q' && document.getElementById('run').textContent.indexOf('중지') < 0", timeout=120000)
                pg.wait_for_timeout(800)
                print("  'more after the flood' run:", pg.evaluate("document.getElementById('runstat').innerText"))
                pg.click("[data-tab=repair]"); pg.wait_for_function("__bp.S.st === 'U'", timeout=60000); pg.wait_for_timeout(800)
                print("  repair tab, HUD:", pg.evaluate("document.getElementById('hudBig').innerText"))
                pg.click("#assumeBox summary"); pg.wait_for_timeout(300); pg.click("[data-apreset=pess]"); pg.click("#aApply")
                pg.wait_for_function("document.getElementById('aStat').innerText.indexOf('적용됨') >= 0 && document.getElementById('run').textContent.indexOf('중지') < 0", timeout=180000)
                print("  pessimistic assumptions:", pg.evaluate("document.getElementById('aStat').innerText")[:160])
            check(not errs, f"no console errors ({lang}) {errs[:2]}")
            pg.close()
        for lang in ("ko", "en", "ne"):                                      # the method page
            pg = b.new_page(viewport={"width": 1200, "height": 900}); errs = []
            pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None); pg.on("pageerror", lambda e: errs.append(str(e)))
            pg.goto(f"http://127.0.0.1:{PORT}/method.html?lang={lang}", wait_until="load"); pg.wait_for_timeout(600)
            h1 = pg.evaluate("Array.from(document.querySelectorAll('h1')).filter(h => h.offsetParent).map(h => h.innerText)")
            check(len(h1) == 1 and not errs, f"method page ({lang}) shows one language: {h1} {errs[:1]}")
            if SHOTS: pg.screenshot(path=str(SHOTS / f"method_{lang}.png"), full_page=False)
            pg.close()
        b.close()
finally:
    srv.terminate()
print("FAILED:" if FAIL else "all checks passed", FAIL if FAIL else "")
sys.exit(1 if FAIL else 0)
