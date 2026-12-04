# Week 8: checks the 18 data files of the second web page (`web_v2/data/`) against the frozen schema (v2 since 2026-11-20; docs/web_v2_data_schema.md).
# Every key, type, array length, encoding and value range that the page relies on is tested, and the files are tested against each other (number of cells, segments, nodes, steps).
# A file that is regenerated (07_make_web_data.py, 11_web_v2_data.py, or the re-run of weeks 3-5b) must pass this script before the page is published; a failure means the schema has changed
# and the page code and docs/web_v2_data_schema.md must be changed with it (schema v2).
# Usage: python analysis/12_check_web_v2_data.py [data folder, default web_v2/data]
# [한국어 설명]  웹페이지 v2가 읽는 자료 파일 18개가 동결한 형식(스키마 v1)과 맞는지 확인합니다. 파일을 다시 만든 뒤 페이지를 올리기 전에 실행합니다.
import base64
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
DATA = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "web_v2/data"
SCHEMA = 4                                            # v1 2026-11-15; v2 2026-11-20 adds names.json and caution.json; v3 2026-12-03 adds caution.river_dist_m and the method river_first;
                                                      # v4 2026-12-03 (evening) adds caution bits 6-7 (2015 landslide site, 2025 flood site), caution.past and caution.landslides2015
N_STEPS, METHODS, KINDS, MUNIS = 41, ["random", "bridges_first", "cluster", "important_first", "river_first"], ["health", "school"], ["Bidur", "Kalika", "Uttargaya", "Gosaikunda"]
LON, LAT = (84.9, 86.0), (27.6, 28.6)                 # a box around the study area (its boundary reaches 85.80 E)
n_ok = 0


def ok(cond, what):
    global n_ok
    if not cond:
        raise SystemExit(f"schema v{SCHEMA} FAILED: {what}")
    n_ok += 1


def load(name):
    p = DATA / name
    ok(p.exists(), f"{name} is missing")
    return json.load(open(p))


def arr(b64, dtype, n=None, what=""):
    ok(isinstance(b64, str), f"{what} is not a base64 string")
    raw = base64.b64decode(b64, validate=True)
    a = np.frombuffer(raw, dtype=dtype)
    ok(len(raw) == a.size * a.itemsize, f"{what}: byte length {len(raw)} is not a multiple of {a.itemsize}")
    if n is not None:
        ok(a.size == n, f"{what}: {a.size} values, expected {n}")
    return a


def keys(o, want, what):
    ok(isinstance(o, dict) and set(want) <= set(o), f"{what}: keys {sorted(o) if isinstance(o, dict) else type(o).__name__}, needs {sorted(want)}")


def in_box(lons, lats, what):
    lons, lats = np.asarray(lons, float), np.asarray(lats, float)
    ok(((lons >= LON[0]) & (lons <= LON[1]) & (lats >= LAT[0]) & (lats <= LAT[1])).all(), f"{what}: coordinates outside the study box")


def polygon_fc(o, what):
    keys(o, ["type", "features"], what)
    ok(o["type"] == "FeatureCollection" and len(o["features"]) == 1, f"{what}: one feature expected")
    g = o["features"][0]["geometry"]
    ok(g["type"] in ("Polygon", "MultiPolygon"), f"{what}: geometry {g['type']}")
    rings = g["coordinates"] if g["type"] == "Polygon" else [r for poly in g["coordinates"] for r in poly]
    pts = np.array([p for r in rings for p in r])
    ok(pts.ndim == 2 and pts.shape[1] == 2, f"{what}: coordinates are not [lon, lat] pairs")
    in_box(pts[:, 0], pts[:, 1], what)


# meta.json: the numbers quoted in the text
meta = load("meta.json")
keys(meta, ["people", "cells", "hospitals", "schools", "health60", "school60", "health_no_path", "muni_health60", "event", "bridge_share", "half_health", "segments", "n_rep"], "meta")
C, E = meta["cells"], meta["segments"]
for k in ("health60", "school60", "health_no_path", "bridge_share", "segments"):
    keys(meta[k], ["P", "Q"], f"meta.{k}")
for s in "PQ":
    keys(meta["muni_health60"][s], MUNIS, f"meta.muni_health60.{s}")
    for m in METHODS:
        ok(0 <= meta["half_health"][f"{s}_{m}"] <= 100, f"meta.half_health.{s}_{m}")
for k in KINDS:
    keys(meta["event"][k], ["Q", "random_mean", "p10", "p90"], f"meta.event.{k}")
keys(meta["event"], ["segments_cut", "share_of_P_%"], "meta.event")
ok(0 < meta["event"]["share_of_P_%"] < 100 and meta["event"]["segments_cut"] < E["P"], "meta.event: share or count out of range")
ok(meta["n_rep"] == 100, "meta.n_rep")

# places.json: village cells and facilities
places = load("places.json")
keys(places, ["cells", "facilities"], "places")
ok(len(places["cells"]) == C, f"places.cells: {len(places['cells'])} rows, meta says {C}")
ok(all(set(c) == {"lon", "lat", "pop", "muni"} and c["muni"] in MUNIS and c["pop"] >= 0 for c in places["cells"]), "places.cells: fields or values")
in_box([c["lon"] for c in places["cells"]], [c["lat"] for c in places["cells"]], "places.cells")
ok(abs(sum(c["pop"] for c in places["cells"]) - meta["people"]) < 0.5 * C * 0.05 + 1, "places.cells: population does not add up to meta.people")
fac = places["facilities"]
ok(all(set(f) == {"lon", "lat", "kind", "name"} and f["kind"] in KINDS for f in fac), "places.facilities: fields or kind")
ok(sum(f["kind"] == "health" for f in fac) == meta["hospitals"] and sum(f["kind"] == "school" for f in fac) == meta["schools"], "places.facilities: counts differ from meta")

# boundary.json, flood.json, bridges.json
polygon_fc(load("boundary.json"), "boundary")
polygon_fc(load("flood.json"), "flood")
br = load("bridges.json")
ok(isinstance(br, list) and all(set(b) == {"name", "lon", "lat"} for b in br), "bridges: fields")
in_box([b["lon"] for b in br], [b["lat"] for b in br], "bridges")

# network_P/Q.json: one line per segment, row i = segment i
for s in "PQ":
    net = load(f"network_{s}.json")
    keys(net, ["lines", "trail", "bridge", "restored"], f"network_{s}")
    n = len(net["lines"])
    ok(n == E[s], f"network_{s}: {n} lines, meta says {E[s]}")
    ok(all(len(net[k]) == n and set(net[k]) <= {0, 1} for k in ("trail", "bridge", "restored")), f"network_{s}: flags are not 0/1 of length {n}")
    ok(all(len(L) >= 4 and len(L) % 2 == 0 for L in net["lines"]), f"network_{s}: a line is not a flat list of at least two [lon, lat] points")
    flat = np.concatenate([np.asarray(L, float) for L in net["lines"]])
    in_box(flat[0::2], flat[1::2], f"network_{s}")
    ok(abs(100 * np.mean(net["bridge"]) - meta["bridge_share"][s]) < 0.06, f"network_{s}: bridge share differs from meta")

# sim_P/Q.json: example draw and 100-draw curves
for s in "PQ":
    sim = load(f"sim_{s}.json")
    keys(sim, ["steps", "E", "methods", "curves"], f"sim_{s}")
    ok(sim["steps"] == [round(2.5 * i, 1) for i in range(N_STEPS)], f"sim_{s}.steps: not 0, 2.5, ..., 100")
    ok(sim["E"] == E[s], f"sim_{s}.E")
    keys(sim["methods"], METHODS, f"sim_{s}.methods"); keys(sim["curves"], METHODS, f"sim_{s}.curves")
    for m in METHODS:
        mm = sim["methods"][m]
        ok(sorted(mm["rank"]) == list(range(E[s])), f"sim_{s}.methods.{m}.rank is not a permutation of 0..E-1")
        for k in KINDS:
            t = arr(mm[k], "u1", N_STEPS * C, f"sim_{s}.methods.{m}.{k}")
            ok(((t <= 250) | (t == 255)).all(), f"sim_{s}.methods.{m}.{k}: minutes above 250 that are not 255")
            cv = sim["curves"][m][k]
            keys(cv, ["mean", "p10", "p90"], f"sim_{s}.curves.{m}.{k}")
            mean, lo, hi = (np.array(cv[q]) for q in ("mean", "p10", "p90"))
            ok(len(mean) == len(lo) == len(hi) == N_STEPS, f"sim_{s}.curves.{m}.{k}: length")
            # the mean may lie above p90 near the end of the cut (a few draws keep a facility node, so the distribution is skewed), so only p10 <= p90 is required
            ok(((0 <= lo) & (lo <= hi + 1e-9) & (hi <= 100) & (0 <= mean) & (mean <= 100)).all(), f"sim_{s}.curves.{m}.{k}: p10 <= p90 and all within 0..100")
            ok((np.diff(mean) <= 0.01).all(), f"sim_{s}.curves.{m}.{k}: mean curve rises")
    ok(abs(sim["curves"]["random"]["health"]["mean"][0] - meta["health60"][s]) < 0.06, f"sim_{s}: uncut hospital value differs from meta")

# terrain.json and the two images
ter = load("terrain.json")
keys(ter, ["file", "file_light", "bounds", "zoom_source"], "terrain")
(s_, w_), (n_, e_) = ter["bounds"]
ok(s_ < n_ and w_ < e_, "terrain.bounds: not [[south, west], [north, east]]")
for f in (ter["file"], ter["file_light"]):
    p = DATA / f
    ok(p.exists() and p.read_bytes()[8:12] == b"WEBP", f"terrain: {f} is missing or not WebP")

# rivers.json
riv = load("rivers.json")
keys(riv, ["lines"], "rivers")
ok(all(len(L) >= 4 and len(L) % 2 == 0 for L in riv["lines"]), "rivers: a line is not a flat [lon, lat, ...] list")

# flood_gone.json
gone = load("flood_gone.json")
keys(gone, ["P"], "flood_gone")
ok(len(set(gone["P"])) == len(gone["P"]) and all(0 <= i < E["P"] for i in gone["P"]), "flood_gone.P: indices not unique or outside 0..E_P-1")

# route_graph.json
rg = load("route_graph.json")
keys(rg, ["n", "xy", "cell", "fac", "P", "Q"], "route_graph")
N = rg["n"]
xy = arr(rg["xy"], "<f4", 2 * N, "route_graph.xy")
used = np.zeros(N, bool)
for s in "PQ":
    a, b = arr(rg[s]["a"], "<i4", E[s], f"route_graph.{s}.a"), arr(rg[s]["b"], "<i4", E[s], f"route_graph.{s}.b")
    t = arr(rg[s]["t"], "<f8", E[s], f"route_graph.{s}.t")
    ok((a >= 0).all() and (a < N).all() and (b >= 0).all() and (b < N).all(), f"route_graph.{s}: node index out of range")
    ok(np.isfinite(t).all() and (t >= 0).all(), f"route_graph.{s}.t: minutes not finite and >= 0")
    used[a] = used[b] = True
in_box(xy[0::2][used], xy[1::2][used], "route_graph.xy (nodes used by segments)")
cn = arr(rg["cell"]["node"], "<i4", C, "route_graph.cell.node"); cl = arr(rg["cell"]["leg"], "<f8", C, "route_graph.cell.leg")
ok((cn >= 0).all() and (cn < N).all() and (cl >= 0).all(), "route_graph.cell: node out of range or negative walk")
for k in KINDS:
    f = rg["fac"][k]
    keys(f, ["node", "leg", "fi"], f"route_graph.fac.{k}")
    n = len(f["node"])
    ok(len(f["fi"]) == n and all(0 <= j < len(fac) and fac[j]["kind"] == k for j in f["fi"]), f"route_graph.fac.{k}.fi: not facilities of this kind")
    ok(all(0 <= x < N for x in f["node"]), f"route_graph.fac.{k}.node: out of range")
    arr(f["leg"], "<f8", n, f"route_graph.fac.{k}.leg")

# assume.json
asm = load("assume.json")
keys(asm, ["r_max_m", "classes", "v0", "P", "Q", "cand"], "assume")
ok(asm["classes"] == ["road", "track", "trail"] and asm["v0"] == [25.0, 12.0, 4.0], "assume: classes or speeds changed")
for s in "PQ":
    cls = arr(asm[s]["cls"], "u1", E[s], f"assume.{s}.cls"); sf = arr(asm[s]["sf"], "<f8", E[s], f"assume.{s}.sf")
    ok(cls.max() <= 2 and ((sf >= 1 - 1e-9) & (sf <= 10 + 1e-9)).all(), f"assume.{s}: class above 2 or slope factor outside 1..10")
off = arr(asm["cand"]["off"], "<i4", C + 1, "assume.cand.off")
ok(off[0] == 0 and (np.diff(off) >= 0).all(), "assume.cand.off: not a non-decreasing offset list starting at 0")
cnode = arr(asm["cand"]["node"], "<u2", int(off[-1]), "assume.cand.node"); cdist = arr(asm["cand"]["dist"], "<f4", int(off[-1]), "assume.cand.dist")
ok((cnode < N).all() and ((cdist >= 0) & (cdist <= asm["r_max_m"] + 1e-3)).all(), "assume.cand: node out of range or distance beyond r_max_m")

# names.json (schema v2): the nearest named place of every cell and facility
nm = load("names.json")
keys(nm, ["near_max_m", "places", "cells", "facilities"], "names")
ok(all(set(p) == {"en", "ne"} and p["en"] and p["ne"] for p in nm["places"]), "names.places: {en, ne} not filled")
NP_ = len(nm["places"])
for k, n in (("cells", C), ("facilities", len(fac))):
    ok(len(nm[k]["place"]) == n and len(nm[k]["m"]) == n, f"names.{k}: length")
    ok(all(-1 <= j < NP_ for j in nm[k]["place"]), f"names.{k}.place: index out of range")
    ok(all((j < 0) or (0 <= d <= nm["near_max_m"]) for j, d in zip(nm[k]["place"], nm[k]["m"])), f"names.{k}.m: a used place lies beyond near_max_m")
ok(len(nm["facilities"]["type"]) == len(fac), "names.facilities.type: length")
ok(all(nm["facilities"]["place"][i] >= 0 for i, f in enumerate(fac) if not f["name"]), "names: an unnamed facility has no place")

# caution.json (schema v2, bits 6-7 and the 2015 landslides since v4): flags of every segment and the HOT bridge assessment
cau = load("caution.json")
keys(cau, ["flags", "main_m", "river_m", "steep_deg", "hit_m", "P", "Q", "bridges"], "caution")
ok(cau["flags"] == ["flood2026", "damaged2026", "mainstem", "river100", "steep30", "bridge", "landslide2015", "flood2025"], "caution.flags: order changed")
keys(cau, ["river_dist_m"], "caution (schema v3)")
keys(cau, ["past", "landslides2015"], "caution (schema v4)")
keys(cau["past"], ["shift_m", "ls_m", "main_m", "dpm_hit_m", "dpm_min", "dpm_used"], "caution.past")
ok(len(cau["landslides2015"]) > 0 and all(len(r) >= 8 and len(r) % 2 == 0 for r in cau["landslides2015"]), "caution.landslides2015: rings of lon/lat pairs (at least 4 points)")
in_box([r[k] for r in cau["landslides2015"] for k in range(0, len(r), 2)], [r[k] for r in cau["landslides2015"] for k in range(1, len(r), 2)], "caution.landslides2015")
for s_ in "PQ":
    fb = arr(cau[s_], "u1", E[s_], f"caution.{s_}")
    ok(fb.max() < 256, f"caution.{s_}: unknown bits")
    ok(not (((fb >> 7) & 1) & (1 - ((fb >> 2) & 1))).any(), f"caution.{s_}: a 2025 flood site (bit 7) outside the main-river corridor (bit 2)")
    ok(0 < ((fb >> 6) & 1).sum() < E[s_] / 4 and 0 < ((fb >> 7) & 1).sum() < E[s_] / 20, f"caution.{s_}: implausible counts of past-event sites")
    net = load(f"network_{s_}.json")
    ok(((fb >> 5) & 1).tolist() == net["bridge"], f"caution.{s_}: bridge bit differs from network_{s_}.bridge")
    rm = arr(cau["river_dist_m"][s_], "<u2", E[s_], f"caution.river_dist_m.{s_}")
    ok(((rm <= 100).astype(int) == ((fb >> 3) & 1)).mean() > 0.99, f"caution.river_dist_m.{s_}: does not agree with the river100 bit")
ok(all(set(b) == {"lon", "lat", "name", "status"} and b["status"] in ("Washed out", "Damaged", "Intact") for b in cau["bridges"]), "caution.bridges: fields or status")
in_box([b["lon"] for b in cau["bridges"]], [b["lat"] for b in cau["bridges"]], "caution.bridges")

FILES = ["assume.json", "boundary.json", "bridges.json", "caution.json", "flood.json", "flood_gone.json", "meta.json", "names.json", "network_P.json", "network_Q.json", "places.json", "rivers.json",
         "route_graph.json", "sim_P.json", "sim_Q.json", "terrain.json", "terrain.webp", "terrain_light.webp"]
files = sorted(p.name for p in DATA.iterdir())
ok(files == FILES, f"the folder holds {files}, schema v{SCHEMA} lists {FILES}")
print(f"schema v{SCHEMA}: {n_ok} checks passed on {len(files)} files in {DATA}")
