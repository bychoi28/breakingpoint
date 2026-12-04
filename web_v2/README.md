# Breaking Point: web page, version 2 (dark terrain design, prototype)

Same data, same numbers and same Korean/English text as `web/`; a new look and a scroll-driven story. `web/` is untouched. Nothing is deployed.

```
web_v2/
  index.html   page structure (fixed map "stage", scrolling chapters, charts and text below)
  style.css    dark theme, mobile layout (cards at the bottom below 900 px)
  app.js       scenes, scroll driver, one canvas layer (rivers + network + village cells), HUD, before/after divider, charts, text
  data/*.json  the files of analysis/07_make_web_data.py plus terrain.webp, terrain_light.webp, terrain.json, rivers.json, flood_gone.json, route_graph.json (analysis/11_web_v2_data.py)
```

What is new
* **Terrain basemap** made from the DEM of week 6b (shaded relief, edges fade into the page background) instead of OpenStreetMap; OSM and satellite stay available in the layer control (bottom left of the map).
* **Village cells are 1 km squares** (size grows with population); cells with no path are hollow pink rings, so they no longer dominate the map.
* **Story:** 7 chapters scroll over the fixed map: the network, travel times, random cuts (the scroll position sets the share cut, 0-40%), most-used first (0-20%), bridges first, the August 2026 flood as a before/after divider (the scroll position moves it; drag it too), and the last chapter with the controls of version 1.
* **Cuts light up:** segments cut by the last move flash white, then stay as red dashes. The number in the top-right panel counts up or down, has a small curve with the 100-draw band, and a **BREAKING POINT** banner appears once the 100-draw *average* has fallen below half of its uncut value (the half-point of the text).
* **Click a village cell:** the map zooms to the route from that village to the nearest hospital (or school) and draws it with moving dashes (the first and last stretch, off the roads, are dotted); a panel gives the minutes, the facility and, after cuts, the detour ("37 min before the cut -> +95 min"). Scroll or move the slider and the route turns into a detour, a faint dotted line shows the route before the cut, and a village with no path left says so. In the flood chapter both maps get a route, each on its own side of the divider. Click the cell again, the cross or Esc to clear (the map returns to where it was). The route is found in the browser (Dijkstra over the segments that are not cut), from `data/route_graph.json`.
* **Light and dark theme:** buttons in the top bar (default: the system setting, remembered in the browser). Every color is a token in `style.css`; the map canvases read the same tokens, and the light theme has its own pale relief image (`terrain_light.webp`).
* **Simulations that run in the browser** (last chapter, three tabs; a row of shortcuts starts the August 2026 flood case):
  * *Cut:* choose the network (before or after the flood), what to cut first, the destination and the number of draws (30, 100, 300) and a random seed, press **Run it yourself**: the page draws fresh random cutting orders, calculates every step in the browser, and replaces the stored example and the average with its 10-90% band. The example shown is the draw closest to the median curve (as in the stored files since week 9). The same seed gives the same result; Stop and "back to the stored values" are there. With the before/after view on, both networks are run.
  * *Repair after the flood:* the 269 pieces that the flood took away (319 before week 9) are put back on the post-flood network in three orders: random, most-used first, and largest gain when put back alone. The slider is the share restored; the number, the curve and the map follow.
  * *Cut by hand:* click road pieces to cut or restore them, with buttons for all bridges, for the pieces the flood took from the pre-flood map, and to restore all.
* **The August 2026 flood is easy to see:** the flood extent (only about 300 m wide and 60 km long, 18.8 km2) is drawn as a wide glowing blue band with a switch in the legend (on by default in the flood chapter, the before/after view and the lab on the post-flood and repair networks); cells inside it get a blue ring, cells that fell from within to beyond 60 minutes of a hospital because of the flood get an amber ring, the pieces the flood took away stay visible as a dotted orange trace on the post-flood map, and a card gives the numbers (people inside, share of the lost pieces inside, people pushed beyond 60 minutes and how many of them live outside the extent).
* **Cut nearest to the river first** (week 9, 2026-12-03): a fifth cutting order in the curves and the lab. Segments go in 50 m bands of distance to the nearest river or canal line, nearest band first, at random within a band (`caution.json` carries every segment's distance). Hospital access halves only after 31.2% cut (random 16.2%), but the first 5% hurt more than random ones; the August flood lies between the two.
* **The 2015 landslides and the July 2025 flood** (week 9): two more buttons in the watch chapter. "2015 landslide sites" marks roads within 50 m of the 890 landslides mapped after the 2015 earthquake (Thapa et al. 2025, Rasuwa only; outlines drawn) and "2025 flood sites (radar)" roads along the main river where the EOS-RS radar damage proxy changed (`caution.json` bits 6-7, `analysis/17_past_events.py`).
* **Method page** (week 9): `method.html` (link "Method" in the top bar) explains data, travel time, the two maps, the cutting orders, repair, where to watch out, checks and limits in Korean, English and Nepali.
* **Change the assumptions** (panel in the last chapter): speeds of roads, tracks and trails, walking speed off the roads, how villages attach to the roads (nearest node, or the fastest original node within 500 m, 1 km or 2 km), and the slope correction of week 6b (trails only, or all roads). "Recalculate" rebuilds every example at once and then the curves of all five cutting methods on both networks (the view in front first, about 5 s for 30 draws each); the repair orders are recalculated when that tab is opened. The story chapters keep the published assumptions; only the last chapter uses the reader's. The data come from `data/assume.json` (speed class and slope factor of every segment, candidate nodes of every cell within 2 km), loaded only when the panel is used.
* **Tipping window, the actual flood and three classes** (2026-11-15): the curves shade the tipping window (the 10% of the cut over which the 100-draw average falls most, the C1 rule of week 7; random cuts on the pre-flood map: 10-20%), a blue diamond marks the August 2026 flood on the pre-flood curves (since week 9: 4.1% of the segments, 81.2% within 60 min; before: 3.1%, 84.6%; on the random curve either way), and the number panel splits the people into normal (within 60 min), delayed (over 60 min) and isolated (no path).
* **Update of 2026-11-20:** names for unnamed hospitals, schools and village cells (nearest named place); colors for color-blind readers (one-hue travel-time scale, magenta cuts, bridges as double lines, crossed circles on cut and washed-out bridges and on the HOT-assessed bridges); Nepali (नेपाली) as a third language; Ctrl/⌘ + wheel (or the magnifier button) zooms the map; a new chapter "Where to watch out" with the valley's past disasters and the roads exposed to each phenomenon (`data/names.json`, `data/caution.json`).
* **Easier to read overall:** municipality names on the map, a scale bar, a "back to the first view" button, hospital names at larger zoom, bolder road lines, larger minimum cell size and larger small text.
* First-screen notice in the top bar: a research simulator, model values, not for real travel or evacuation decisions.

## Run it on your computer

```bash
cd web_v2
python -m http.server 8000
```

then open <http://localhost:8000> (add `?lang=en` for English). Leaflet and Chart.js come from the internet.

## Run it in Google Colab (no repository needed)

`notebooks/week8_web_v2_colab.ipynb` (on Drive: `breaking-point/colab/week8_web_v2_colab_v6.ipynb` since 2026-12-03, shared as "anyone with the link"; the earlier versions v1-v5 are kept) downloads `breaking_point_web_v2.zip` (this folder with its data, 2.1 MB) from a Google Drive share link, checks its SHA-256, starts a small web server in Colab and gives a link that opens the page in a new tab. It asks for no Drive access. The page's calculations run in the reader's browser. Notebook and zip are made by `docs/report/make_web_v2_notebook.py` (`zip`, then upload and share, then `notebook`); the file ids are in `docs/report/web_v2_share.json`. After any change of this folder: make a new zip, upload it under the same name only if the old one should stop working, and rebuild the notebook (it carries the zip's fingerprint, so an old notebook refuses a new zip instead of showing a mix).

## Rebuild the extra data files

```bash
python analysis/11_web_v2_data.py
```

Needs the DEM tiles of `analysis/10_river_slope.py` (`data/raw/dem/terrarium_z12/`), `data/raw/osm/rivers.json` and `network_states_arrays.npz`. It writes `web_v2/data/terrain.webp`, `terrain_light.webp`, `terrain.json`, `rivers.json`, `flood_gone.json` and `route_graph.json` (needs `data/processed/network_study_area.gpkg` and `access_baseline.gpkg` as well). The other JSON files are written by `analysis/07_make_web_data.py`, since 2026-12-03 directly into `web_v2/data/` (this page replaced the week-6 page, which is archived in `archive/web_v1/`).

## Which map (week 9, 2026-12-03)

Since week 9 the pre-flood network is the OpenStreetMap state of the day before the flood (25 August 2026), and the post-flood network is the same map without the ways that HOT recorded as destroyed (matched by OSM way id, else by geometry) and the washed-out bridges. Weeks 2-8 used the state of 7 October 2026 with the destroyed roads restored; that version of the data is kept outside the repository and in git. Browser check of the whole page: `python tests/check_web_v2_page.py`.

## Data schema

The structure of every file in `data/` is described in `docs/web_v2_data_schema.md` (schema v3, frozen 2026-12-03). After regenerating any file, check it before publishing (from the top folder of the repository, in the project environment):

```bash
python analysis/12_check_web_v2_data.py
```

## Known limits of the prototype
* **Assumption panel.** It reproduces the Python tables before any cut: all 14 scenarios of week 7 (224 numbers, largest difference 0.005 percentage points) and the slope scenarios of week 6b (same). The attachment radius follows week 7's rule (every village may use the fastest node within the radius); the radius table of the week-7 sanity checks re-attaches only villages without any path and so gives lower numbers (for example 95.3% instead of 96.0% at 1 km). Only original nodes are candidates (as in Python). Speeds and slope can be combined freely; Python ran them one at a time.
* **The browser simulations are fresh samples, not copies.** They use another random number generator than the Python runs, so a 100-draw run here differs from the stored 100-draw curve by sampling noise (mean absolute difference 0.2 to 0.3 percentage points, up to about 2 points at one step; two own samples of 200 draws differ by 0.1 to 0.4). A run of 30 draws takes about 1 s, 300 draws about 10 s on a laptop-class machine; slower on phones.
* **Repair orders.** Every lost piece is assumed to cost the same to restore and to be restorable at any time; the pieces are the segments that HOT recorded as destroyed (recorded damage only), so the repair curves say which pieces of the *model* matter, not what should be built. The "largest gain" order scores each piece alone on the post-flood network and misses pieces that only work together (and uses hospital access for the score, also when schools are shown); the 'most-used' order ranks by the people beyond each piece on the fully repaired network. The two ordered strategies use 5 draws that only break ties at random.
* **Route minutes against the colors.** Since week 9 the browser routes equal all stored travel times (464,940 with the five cutting methods) (`__bp.routeCheck()`); in weeks 5-8, 438 of them differed by up to 2 minutes because the simulation files added the times of parallel restored segments.
* Cells cannot be reached by keyboard (mouse or touch only).
* Tested in headless Chromium at 1440 x 900 and 390 x 844 (no console errors; one canvas draw takes about 3 ms); not yet in Safari, Firefox or on real phones.
* On phones the map cannot be dragged or zoomed (so that the page scrolls); tap a cell for its details.
* The DEM covers little more than the study area, so the terrain fades out at its edges and the eastern part of the study-area outline lies outside it.
* The magenta "missing after the flood" lines are the segments the flood removed (269 since week 9, the same count as the event table; before week 9 they were 319 rows against 241, because Q was the OSM of October and P a reconstruction).
