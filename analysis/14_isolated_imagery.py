# Week 9 (syllabus week 14): look at the largest isolated groups after the flood on satellite imagery.
# Serves web_v2/ locally, opens it in headless Chromium with the Esri World Imagery basemap of the page, and saves for every group a screenshot of the
# pre-flood map (left) and the post-flood map (right) around it (the village squares, the roads, the flood extent). The imagery is Esri's current mosaic
# (date varies, mostly before the flood), so it shows whether paths exist that OpenStreetMap lacks, not the flood damage itself.
# Input: data/processed/week7_tables/isolated_cells.csv (09_sanity_checks.py). Output: docs/week9/isolated/group_*.png and isolated_groups.csv.
# Usage: python analysis/14_isolated_imagery.py   (needs playwright with Chromium and the internet: Leaflet, Chart.js and the Esri tiles)
import json
import subprocess
import sys
import time
from pathlib import Path

import geopandas as gpd
import pandas as pd
from PIL import Image
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs/week9/isolated"
OUT.mkdir(parents=True, exist_ok=True)
N_GROUPS, ZOOM, PORT = 6, 15, 8799

I = pd.read_csv(ROOT / "data/processed/week7_tables/isolated_cells.csv")
nm = json.loads((ROOT / "web_v2/data/names.json").read_text()); cells = json.loads((ROOT / "web_v2/data/places.json").read_text())["cells"]
before = set(I[(I.state == "P") & (I.kind == "health")].cell)
q = I[(I.state == "Q") & (I.kind == "health")].copy()
q["isolated_before"] = q.cell.isin(before)
g = q.groupby("component").agg(people=("people", "sum"), cells=("cell", "count"), municipality=("municipality", "first"), to_connected_path_m=("cell_to_connected_path_m", "min"),
                                piece_km=("component_km", "first"), isolated_before=("isolated_before", "all"), x=("x", "mean"), y=("y", "mean"), cell_ids=("cell", list))
g = g.sort_values("people", ascending=False).head(N_GROUPS).reset_index()
ll = gpd.GeoSeries(gpd.points_from_xy(g.x, g.y), crs=32645).to_crs(4326)
g["lon"], g["lat"] = ll.x.round(5), ll.y.round(5)


def place(ids):
    for c in sorted(ids, key=lambda c: -cells[c]["pop"]):
        j = nm["cells"]["place"][c]
        if j >= 0:
            return nm["places"][j]["en"]
    return ""


g["near"] = [place(c) for c in g.cell_ids]
srv = subprocess.Popen([sys.executable, "-m", "http.server", str(PORT), "--bind", "127.0.0.1"], cwd=ROOT / "web_v2", stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
time.sleep(1.2)
try:
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(viewport={"width": 1440, "height": 900})
        pg.goto(f"http://127.0.0.1:{PORT}/index.html?lang=en", wait_until="load")
        pg.wait_for_function("window.__bp !== undefined", timeout=40000)
        pg.wait_for_timeout(1200)
        pg.evaluate("__bp.goto('lab', 0.05)"); pg.wait_for_timeout(1200)
        pg.evaluate("document.getElementById('legendBox').open = false")
        pg.hover(".leaflet-control-layers"); pg.wait_for_timeout(300)
        pg.locator(".leaflet-control-layers-base label", has_text="Satellite").click(); pg.wait_for_timeout(800)
        pg.mouse.move(1430, 890); pg.wait_for_timeout(300)                # close the layer list
        pg.add_style_tag(content=".rightcol, .floodcard, .hud, .route, .leaflet-control-layers { display: none !important; }")
        for r in g.itertuples():
            shots = []
            marks = [[cells[c]["lat"], cells[c]["lon"]] for c in r.cell_ids]   # cyan rings on the cells of this group
            pg.evaluate("(pts) => { window.__marks = pts.map(p => L.circleMarker(p, {radius: 26, color: '#00e5ff', weight: 3, fill: false}).addTo(__bp.map)); }", marks)
            for st in ("P", "Q"):
                pg.evaluate("([st, lat, lon, z]) => { __bp.S.st = st; __bp.S.idx = 0; __bp.map.setView([lat, lon], z, {animate: false}); __bp.map.panBy([-200, 0], {animate: false}); __bp.scene.redraw(); }", [st, r.lat, r.lon, ZOOM])
                pg.wait_for_timeout(2500)
                f = OUT / f"_{r.Index}_{st}.png"; pg.screenshot(path=str(f), clip={"x": 640, "y": 110, "width": 560, "height": 700}); shots.append(f)
            pg.evaluate("() => { (window.__marks || []).forEach(m => m.remove()); }")
            ims = [Image.open(f) for f in shots]
            sheet = Image.new("RGB", (ims[0].width * 2 + 20, ims[0].height), "white")
            sheet.paste(ims[0], (0, 0)); sheet.paste(ims[1], (ims[0].width + 20, 0)); sheet.save(OUT / f"group_{r.Index + 1}_{r.near or r.municipality}.png")
            for f in shots:
                f.unlink()
        b.close()
finally:
    srv.terminate()
g.drop(columns=["x", "y", "cell_ids"]).round({"people": 1, "to_connected_path_m": 0, "piece_km": 2}).to_csv(OUT / "isolated_groups.csv", index=False)
print(g.drop(columns=["x", "y", "cell_ids"]).round(2).to_string(index=False))
