# %% [markdown]
# # Week 9: the 2015 earthquake landslides and the July 2025 glacial-lake flood on the map
#
# The "where to watch out" chapter described these two past events in words only. Two datasets, downloaded on 2026-12-03 with the user's approval:
# * **2015 landslides**: Thapa, Pradhan, Chamlagain, Jiang, Regmi (2025), Zenodo 10.5281/zenodo.17596537 (CC BY 4.0): 890 landslide polygons mapped by hand on
#   high-resolution imagery before (14 April 2015) and after (10 June 2015) the Gorkha earthquake, Rasuwa district only (Bidur, in Nuwakot, is not covered).
#   `landslides_shapefiles.zip`, 0.94 MB, md5 87f8ba21... (as published).
# * **July 2025 flood**: Earth Observatory of Singapore, EOS-RS Damage Proxy Map, Rasuwa District floods, 9 July 2025, v0.9 (HDX, CC BY): Sentinel-1 radar change
#   before (10 Oct 2024 to 27 Jun 2025) and after (9 Jul 2025), 30 m pixels coloured yellow to red where the ground surface changed. A proxy, preliminary, and less
#   reliable on vegetated or mountainous ground (the producer's note). 29.8 MB zip.
#
# Rules, fixed before running:
# 1. Position of the landslides. The shapefile is in a Nepal transverse Mercator projection on the Everest 1830 datum without a datum shift; three standard readings
#    differ by 150-230 m. The reading is chosen by the data: landslides lie on steep ground, so the offset (25 m grid, +-500 m) that puts the polygons on the steepest
#    terrain is taken, if it is the same (+-25 m) in six independent subsets (west/east, south/north, small/large) and gains more than 2 degrees of mean slope.
#    It was also checked by eye on satellite imagery of the six largest landslides in the study area (`docs/week9/past_events/`).
# 2. A road piece is a 2015 landslide site if it lies within 50 m of a landslide polygon.
# 3. The radar map is used only if its coloured pixels are at least twice as dense within 300 m of the main river (the path of the 2025 flood) as elsewhere in the
#    study area (a flood signal rather than scattered noise); then a road piece within 300 m of the main river is a 2025 flood site if at least 2 coloured pixels lie
#    within 30 m of it.
# 4. Replay on the pre-flood network P: cut every road piece of one event, recompute hospital access, and compare with the same number of random cuts (200 draws).
#
# Output: `data/processed/week9_tables/past_events_flags.npz` (flags of every segment of P and Q, read by `analysis/11_web_v2_data.py` for `caution.json`),
# `landslides_2015_aligned.gpkg`, `past_events_*.csv`. Run after 04 and 10, before 11.

# %%
import json
import math
import re
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
import rasterio
import shapely
from PIL import Image
from pyproj import Transformer
from scipy.ndimage import map_coordinates, uniform_filter
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import dijkstra
from scipy.spatial import cKDTree

ROOT = Path(__file__).resolve().parents[1] if "__file__" in globals() else Path("breaking-point").resolve()
RAW, PROC = ROOT / "data/raw", ROOT / "data/processed"
OUT = PROC / "week9_tables"; OUT.mkdir(parents=True, exist_ok=True)
UTM = 32645
LS_SHP = RAW / "landslides_2015_zenodo/unz/landslides_shapefiles/Landslides.shp"
DPM_TIF = RAW / "glof_2025_eos_dpm/unz/EOS-RS_20250709_DPM_S1_Nepal_Rasuwa_District_Floods_v0.9.tif"
SHIFT = (250, 275)                       # metres east, north added to the default reading (rule 1; checked below)
LS_M, MAIN_M, DPM_HIT_M, DPM_MIN, DPM_RATIO = 50, 300, 30, 2, 2.0
N_RAND, SEED = 200, 20261203
to_utm = Transformer.from_crs(4326, UTM, always_xy=True); to_ll = Transformer.from_crs(UTM, 4326, always_xy=True)
area = gpd.read_file(RAW / "boundary/corridor_boundary.geojson").to_crs(UTM).geometry.union_all()

# %% [markdown]
# ## 1. Landslides of 2015: position check (rule 1)

# %%
ls = gpd.read_file(LS_SHP)
Z = 12; tiles = sorted((RAW / "dem/terrarium_z12").glob("*.png"))
xs = [int(t.stem.split("_")[0]) for t in tiles]; ys = [int(t.stem.split("_")[1]) for t in tiles]
tx0, ty0 = min(xs), min(ys)
DEM = np.zeros(((max(ys) - ty0 + 1) * 256, (max(xs) - tx0 + 1) * 256))
for t, x, y in zip(tiles, xs, ys):
    im = np.array(Image.open(t).convert("RGB")).astype(float)
    DEM[(y - ty0) * 256:(y - ty0 + 1) * 256, (x - tx0) * 256:(x - tx0 + 1) * 256] = im[..., 0] * 256 + im[..., 1] + im[..., 2] / 256 - 32768
npx = 2 ** Z * 256
pxm = 40075016.686 * math.cos(math.radians(28.1)) / npx
gy, gx = np.gradient(uniform_filter(DEM, 3), pxm); SLOPE = np.degrees(np.arctan(np.hypot(gx, gy)))


def slope_at(X, Y):
    lon, lat = to_ll.transform(X, Y)
    px = (np.asarray(lon) + 180) / 360 * npx - tx0 * 256; py = (1 - np.arcsinh(np.tan(np.radians(lat))) / np.pi) / 2 * npx - ty0 * 256
    return map_coordinates(SLOPE, [py - 0.5, px - 0.5], order=1, mode="nearest")


# sample points inside every polygon (30 m grid), in the default reading (pyproj: no datum shift known for this datum)
pts, pid = [], []
for i, geom in enumerate(ls.geometry):
    minx, miny, maxx, maxy = geom.bounds
    X, Y = np.meshgrid(np.arange(minx, maxx, 30), np.arange(miny, maxy, 30)); P = shapely.points(X.ravel(), Y.ravel()); P = P[shapely.contains(geom, P)]
    if len(P) == 0:
        P = np.array([geom.representative_point()])
    pts.append(shapely.get_coordinates(P)); pid.append(np.full(len(P), i))
pts, pid = np.vstack(pts), np.concatenate(pid)
BX, BY = to_utm.transform(*Transformer.from_crs(ls.crs, 4326, always_xy=True).transform(pts[:, 0], pts[:, 1]))
BX, BY = np.asarray(BX), np.asarray(BY)
cxy = np.array([[g.centroid.x, g.centroid.y] for g in ls.geometry]); area_ls = ls.to_crs(UTM).area.to_numpy()
SUBSETS = {"all": np.ones(len(ls), bool), "west": cxy[:, 0] < np.median(cxy[:, 0]), "east": cxy[:, 0] >= np.median(cxy[:, 0]),
           "south": cxy[:, 1] < np.median(cxy[:, 1]), "north": cxy[:, 1] >= np.median(cxy[:, 1]), "small": area_ls < 2000, "large": area_ls >= 2000}
rows = []
for name, sel in SUBSETS.items():
    m = sel[pid]
    grid = [(float(slope_at(BX[m] + dx, BY[m] + dy).mean()), dx, dy) for dx in range(-500, 501, 25) for dy in range(-500, 501, 25)]
    best = max(grid)
    rows.append({"subset": name, "polygons": int(sel.sum()), "best_dx": best[1], "best_dy": best[2], "slope_best": round(best[0], 2),
                 "slope_default": round(float(slope_at(BX[m], BY[m]).mean()), 2), "slope_adopted": round(float(slope_at(BX[m] + SHIFT[0], BY[m] + SHIFT[1]).mean()), 2)})
align = pd.DataFrame(rows); print(align.to_string(index=False)); align.to_csv(OUT / "past_events_landslide_alignment.csv", index=False)
ok_same = ((align.best_dx - SHIFT[0]).abs().le(25) & (align.best_dy - SHIFT[1]).abs().le(25)).all()
gain = float(align.loc[0, "slope_adopted"] - align.loc[0, "slope_default"])
print(f"RULE 1: best offset the same in all subsets: {ok_same}; mean slope gain {gain:.1f} deg -> {'shift adopted' if ok_same and gain > 2 else 'NOT adopted'}")
assert ok_same and gain > 2, "rule 1 not met: the landslides cannot be placed reliably"

lsu = ls.to_crs(UTM)                                     # default reading, then the shift
lsu["geometry"] = lsu.geometry.translate(SHIFT[0], SHIFT[1])
lsu = lsu[lsu.intersects(area.buffer(2000))].reset_index(drop=True)
lsu[["geometry"]].assign(area_m2=lsu.area.round()).to_file(OUT / "landslides_2015_aligned.gpkg", layer="landslides", driver="GPKG")
print(f"landslides within 2 km of the study area: {len(lsu)} ({lsu.area.sum() / 1e6:.2f} km2)")

# %% [markdown]
# ## 2. The July 2025 radar damage map (rule 3)

# %%
MAIN_RE = re.compile(r"Trishuli|Trisuli|त्रिशुली|भोटे कोशी|Bhote|吉隆藏布|东林藏布", re.I)   # the same main river as analysis/11 (bit 2 of caution.json)
rv_all = [w for w in json.load(open(RAW / "osm/rivers.json"))["elements"] if w.get("geometry") and len(w["geometry"]) > 1]
main = gpd.GeoSeries([shapely.LineString([(p["lon"], p["lat"]) for p in w["geometry"]]) for w in rv_all
                      if (w.get("tags") or {}).get("waterway") == "river" and MAIN_RE.search((w.get("tags") or {}).get("name", ""))], crs=4326).to_crs(UTM).union_all()
main_buf = main.buffer(MAIN_M)
with rasterio.open(DPM_TIF) as r:
    A = r.read(4); Rr = r.read(1); G = r.read(2)
    rr, cc = np.where(A > 0)
    lon, lat = rasterio.transform.xy(r.transform, rr, cc)
    footprint = shapely.box(*r.bounds)
PX, PY = to_utm.transform(np.asarray(lon), np.asarray(lat)); PX, PY = np.asarray(PX), np.asarray(PY)
level = (255 - G[rr, cc].astype(int)) + (255 - Rr[rr, cc].astype(int))    # 0 yellow (least change) ... 255 red ... 386 dark red (most change)
inA = shapely.contains_xy(area, PX, PY); inM = shapely.contains_xy(main_buf, PX, PY)
a_main = main_buf.intersection(area).area; a_rest = area.area - a_main
d_main, d_rest = (inA & inM).sum() / a_main * 1e6, (inA & ~inM).sum() / a_rest * 1e6
ratio = d_main / d_rest
print(f"radar pixels in the study area: {inA.sum()} (within 300 m of the main river {(inA & inM).sum()}); density {d_main:.1f} vs {d_rest:.1f} per km2 -> ratio {ratio:.1f}")
use_dpm = ratio >= DPM_RATIO
print(f"RULE 3: {'radar map used' if use_dpm else 'radar map NOT used (no flood signal)'}")
np.savez_compressed(OUT / "past_events_dpm_pixels.npz", x=PX[inA | inM], y=PY[inA | inM], level=level[inA | inM])

# %% [markdown]
# ## 3. Flags of every road piece (rules 2 and 3)

# %%
ls_union = lsu.geometry.union_all()
ptree = cKDTree(np.column_stack([PX, PY]))
FL = {}
for s in ("P", "Q"):
    g = gpd.read_file(PROC / "week5_tables/network_states_segments.gpkg", layer=s)
    assert (g.row.to_numpy() == np.arange(len(g))).all()
    f_ls = (g.distance(ls_union) <= LS_M).to_numpy()
    if use_dpm:
        near_main = g.intersects(main_buf).to_numpy()
        cnt = np.zeros(len(g), int)
        for i, geom in enumerate(g.geometry):
            if not near_main[i]:
                continue
            cand = ptree.query_ball_point([geom.centroid.x, geom.centroid.y], geom.length / 2 + DPM_HIT_M)
            if cand:
                cnt[i] = int((shapely.distance(geom, shapely.points(PX[cand], PY[cand])) <= DPM_HIT_M).sum())
        f_dpm = near_main & (cnt >= DPM_MIN)
    else:
        f_dpm = np.zeros(len(g), bool)
    FL[s] = {"ls2015": f_ls, "dpm2025": f_dpm}
    km = g.geometry.length.to_numpy() / 1000
    print(f"{s}: 2015 landslide sites {f_ls.sum()} pieces / {km[f_ls].sum():.1f} km; 2025 flood sites {f_dpm.sum()} / {km[f_dpm].sum():.1f} km "
          f"(of {len(g)} / {km.sum():.0f} km); both {int((f_ls & f_dpm).sum())}")
np.savez_compressed(OUT / "past_events_flags.npz", **{f"{s}_{k}": v for s in FL for k, v in FL[s].items()},
                    settings=json.dumps({"shift_m": SHIFT, "ls_m": LS_M, "main_m": MAIN_M, "dpm_hit_m": DPM_HIT_M, "dpm_min": DPM_MIN, "dpm_used": bool(use_dpm)}))
# where along the valley: share of the 2025 flood sites per municipality (the flood came from the north)
muni = gpd.read_file(RAW / "boundary/corridor_municipalities.geojson").to_crs(UTM)
gP = gpd.read_file(PROC / "week5_tables/network_states_segments.gpkg", layer="P")
mj = gpd.sjoin(gpd.GeoDataFrame(geometry=gP.geometry.centroid, crs=UTM), muni[["municipality", "geometry"]], how="left", predicate="within")["municipality"]
mj = mj[~mj.index.duplicated()].reindex(range(len(gP)))
print("2025 flood sites by municipality:", mj[FL["P"]["dpm2025"]].value_counts().to_dict(), "| 2015 landslide sites:", mj[FL["P"]["ls2015"]].value_counts().to_dict())

# %% [markdown]
# ## 4. Replay on the pre-flood network (rule 4)

# %%
Zs = {k: v for k, v in np.load(PROC / "week5_tables/network_states_arrays.npz", allow_pickle=False).items()}
N = int(Zs["N_ALL"]); pop = Zs["pop"].astype(float); cnode, cleg, cmuni = Zs["cell_node"], Zs["cell_leg"], Zs["muni"]


def times(keep, st="P", k=0):
    a, b, t = Zs[f"{st}_a"][keep], Zs[f"{st}_b"][keep], Zs[f"{st}_t"][keep]
    fn, fl = Zs[f"fb{k}"], Zs[f"fl{k}"]
    r = np.concatenate([a, np.full(len(fn), N)]); c = np.concatenate([b, fn]); w = np.concatenate([t, np.maximum(fl, 1e-9)])
    lo, hi = np.minimum(r, c), np.maximum(r, c); key = lo.astype(np.int64) * (N + 1) + hi
    o = np.lexsort((w, key)); ks = key[o]; sel = o[np.r_[True, ks[1:] != ks[:-1]]]
    r, c, w = lo[sel], hi[sel], w[sel]
    G = csr_matrix((np.concatenate([w, w]), (np.concatenate([r, c]), np.concatenate([c, r]))), shape=(N + 1, N + 1))
    return dijkstra(G, directed=False, indices=N)[cnode] + cleg


E = len(Zs["P_a"]); t0 = times(np.ones(E, bool))
W = pop.sum(); base60 = 100 * pop[t0 <= 60].sum() / W
rng = np.random.default_rng(SEED)
rows = []
for name, cut in (("2015 landslide sites", FL["P"]["ls2015"]), ("2025 flood sites (radar)", FL["P"]["dpm2025"]), ("both", FL["P"]["ls2015"] | FL["P"]["dpm2025"])):
    n = int(cut.sum())
    if n == 0:
        continue
    t1 = times(~cut)
    rnd = []
    for _ in range(N_RAND):
        keep = np.ones(E, bool); keep[rng.choice(E, n, replace=False)] = False
        rnd.append(100 * pop[times(keep) <= 60].sum() / W)
    rnd = np.array(rnd); v = 100 * pop[t1 <= 60].sum() / W
    per = {m: round(100 * pop[(cmuni == m) & (t1 <= 60)].sum() / pop[cmuni == m].sum(), 1) for m in ("Bidur", "Kalika", "Uttargaya", "Gosaikunda")}
    rows.append({"cut": name, "pieces": n, "share_of_P_%": round(100 * n / E, 2), "within_60_%": round(v, 1), "loss_points": round(base60 - v, 1),
                 "no_path_%": round(100 * pop[~np.isfinite(t1)].sum() / W, 1), "pushed_beyond_60": int(round(pop[(t0 <= 60) & (t1 > 60)].sum())),
                 "random_mean_%": round(rnd.mean(), 1), "random_p10_%": round(np.percentile(rnd, 10), 1), "random_p90_%": round(np.percentile(rnd, 90), 1),
                 "below_random_p10": bool(v < np.percentile(rnd, 10)), **{f"{m}_%": x for m, x in per.items()}})
rep = pd.DataFrame(rows); rep.to_csv(OUT / "past_events_replay.csv", index=False)
print(f"pre-flood map, uncut: {base60:.1f}% within 60 min")
print(rep.to_string(index=False))

# %% [markdown]
# ## 5. Do the same places break again? Overlap with the pieces the August 2026 flood took away

# %%
gone = np.zeros(E, bool); gone[json.load(open(ROOT / "web_v2/data/flood_gone.json"))["P"]] = True
for name, f in (("2015 landslide sites", FL["P"]["ls2015"]), ("2025 flood sites (radar)", FL["P"]["dpm2025"])):
    print(f"{name}: {int((f & gone).sum())} of {int(f.sum())} lost again in 2026 ({100 * (f & gone).sum() / f.sum():.0f}%; all pieces: {100 * gone.mean():.1f}%)")
