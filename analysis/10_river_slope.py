# %% [markdown]
# # Week 6b (syllabus week 6): distance to rivers and the slope of the terrain
#
# Two attributes that the network of weeks 2-5 does not have yet:
#
# 1. **Distance to the nearest river** of every segment (from the OpenStreetMap river and canal lines that week 2 saved). It is the attribute that a "river-proximity-first" way of cutting needs, and it shows which segments run along or across a river.
# 2. **The slope of the terrain along every segment**, from a digital elevation model (DEM). Weeks 3-5b assume flat travel times (road 25, track 12, trail 4 km/h); in steep terrain that may be wrong. The question of the syllabus is whether to use the slope. Here the segment times are corrected with Tobler's hiking function and the whole analysis (levels, cuts, flood comparison) is repeated, and a decision rule that was written down **before** the numbers were looked at is applied.
#
# Two slope scenarios bracket the effect: `slope_trail` corrects only the trails (walking speed, the realistic case), `slope_all` corrects roads and tracks as well (an upper bound: vehicles slow down less than walkers). Bridges are not corrected (the DEM shows the gorge, not the deck). The assumed speeds of weeks 3-5b (trail 4 km/h) may already be an average over terrain, so the correction can double count; `slope_trail_norm` and `slope_all_norm` divide the factors by the class average, which keeps every class average speed and changes only which segments are slow (the level effect of speeds was tested in week 7).
#
# **Decision rule.** The slope becomes part of the main model if, under `slope_trail`, (a) hospital access within 60 minutes moves by more than 2 points before or after the flood, or (b) any of these conclusions of week 7 changes for hospitals within 60 minutes: C2 (most-used first needs less than half of the cut that random needs, clustered needs more), C3 (bridges first within 20% of random), C4 (the flood lies inside the 10-90% range of the same number of random cuts), C5 (Uttargaya and Gosaikunda lose most). Otherwise the main model stays flat and the slope is reported as a sensitivity.
#
# Needs the results of weeks 2-5b (`network_states_arrays.npz`, `network_states_segments.gpkg`, `pre_event_curves_long.csv`) and `data/raw/osm/rivers.json`. The DEM is downloaded once (AWS Terrain Tiles, zoom 12, about 56 PNG files, 5-8 MB, no account needed) into `data/raw/dem/`.

# %%
# [한국어 설명]  6b: 길 조각마다 (1) 가장 가까운 강까지의 거리, (2) 지형 경사를 붙입니다. 경사를 쓸지는 syllabus 6주차의 결정 항목입니다.
#   경사는 DEM(수치표고모델)으로 조각을 따라 30 m마다 고도를 재서 구하고, 걷기 속도는 Tobler의 하이킹 함수(v = 6·exp(-3.5·|경사+0.05|) km/h)로 보정합니다. 평지 속도는 그대로 두고
#   '평지 대비 시간 배수'만 조각마다 곱합니다. 두 가지 시나리오: slope_trail(샛길만, 현실적) / slope_all(도로·트랙도, 상한). 다리는 보정하지 않습니다.
#   결정 기준은 결과를 보기 전에 위에 적어 두었고, 맨 아래에서 자동으로 판정합니다.
import io
import json
import math
import sys
import time
from pathlib import Path

import geopandas as gpd
import matplotlib

if "ipykernel" not in sys.modules:
    matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import requests
import shapely
from PIL import Image
from pyproj import Transformer
from scipy.ndimage import map_coordinates
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import dijkstra
from shapely.geometry import LineString, Point

ROOT = Path(__file__).resolve().parents[1] if "__file__" in globals() else Path("breaking-point").resolve()
RAW, PROC = ROOT / "data/raw", ROOT / "data/processed"
IN_T, OUT_T, OUT_F, DEM_DIR = PROC / "week5_tables", PROC / "week6b_tables", ROOT / "docs/week6b", RAW / "dem/terrarium_z12"
N_CUT = int(pd.read_csv(IN_T / "event_vs_random.csv")["segments_cut"].iloc[0])   # segments the flood removed from P (241 in week 5)
for p in (OUT_T, OUT_F, DEM_DIR):
    p.mkdir(parents=True, exist_ok=True)
UTM = 32645
STATES = ["P", "Q"]
V0 = {"road": 25.0, "track": 12.0, "trail": 4.0}           # 3~5b주차에서 가정한 평지 속도(km/h)
STEPS = np.round(np.arange(0, 100.01, 2.5), 1)
N_REP, N_REP_EVENT, SEED, SEED_EVENT = 100, 200, 20261017, 20261022   # 5b·5주차와 같은 반복 횟수와 난수 시작값
MUNIS = ("Bidur", "Kalika", "Uttargaya", "Gosaikunda")
Z = {k: v for k, v in np.load(IN_T / "network_states_arrays.npz", allow_pickle=False).items()}
N_ALL = int(Z["N_ALL"]); cell_node, cell_leg, pop, muni = Z["cell_node"], Z["cell_leg"], Z["pop"], Z["muni"]
FB, FL = [Z["fb0"], Z["fb1"]], [Z["fl0"], Z["fl1"]]
SEG = {s: gpd.read_file(IN_T / "network_states_segments.gpkg", layer=s) for s in STATES}
# 조각의 속도 분류(road/track/trail): 시간 = 길이/속도로 만들었으므로 길이와 시간에서 거꾸로 구합니다(08번과 같은 방법).
CLS = {}
for s in STATES:
    v_eff = SEG[s].geometry.length.to_numpy() / 1000 / (np.maximum(Z[f"{s}_t"], 1e-9) / 60)
    names, ref = np.array(list(V0)), np.array(list(V0.values()))
    pick = np.abs(np.log(v_eff[:, None] / ref[None, :])).argmin(1)
    assert np.abs(v_eff / ref[pick] - 1).max() < 0.01, s
    CLS[s] = names[pick]

# %% [markdown]
# ## 1. Distance of every segment to the nearest river

# %%
# [한국어 설명]  1. 강까지의 거리: 2주차에 받은 OSM 강·운하 선(rivers.json)과 각 길 조각의 모양 사이의 최단 거리(m). 0이면 강과 만나거나 가로지릅니다(다리는 강을 건너므로 0이 정상).
#   다리가 아닌데 0인 조각은 여울·암거이거나 OSM 위치가 어긋난 곳입니다(어느 쪽인지는 이 자료로 구별할 수 없음). 시내(stream)는 이 자료에 없습니다.
riv = json.loads((RAW / "osm/rivers.json").read_text(encoding="utf-8"))
rivers = gpd.GeoDataFrame(geometry=[LineString([(p["lon"], p["lat"]) for p in el["geometry"]]) for el in riv["elements"] if el.get("geometry")], crs=4326).to_crs(UTM)
print(len(rivers), "river/canal lines, total", round(rivers.length.sum() / 1000), "km")
ATTR = {}
for s in STATES:
    g = SEG[s]
    _, d = rivers.sindex.nearest(g.geometry.values, return_all=False, return_distance=True)
    ATTR[s] = pd.DataFrame({"row": g["row"].to_numpy(), "cls": CLS[s], "bridge": g["bridge"].to_numpy(), "restored": g["restored"].to_numpy(), "length_m": g.geometry.length.to_numpy(), "river_dist_m": d})
rows = []
for s in STATES:
    a = ATTR[s].assign(label=lambda x: np.where(x.bridge, "bridge", x.cls))
    for lab, h in a.groupby("label"):
        rows.append(dict(state=s, segment_type=lab, segments=len(h), km=h.length_m.sum() / 1000, median_dist_m=h.river_dist_m.median(), touches_river_pct=100 * (h.river_dist_m < 1).mean(),
                         within_50m_pct=100 * (h.river_dist_m <= 50).mean(), within_100m_pct=100 * (h.river_dist_m <= 100).mean(), within_200m_pct=100 * (h.river_dist_m <= 200).mean()))
RS = pd.DataFrame(rows); RS.round(1).to_csv(OUT_T / "river_distance_summary.csv", index=False)
print(RS.round(1).to_string(index=False))
for s in STATES:
    a = ATTR[s]; fords = a[(a.river_dist_m < 1) & ~a.bridge]
    print(f"{s}: {len(fords)} segments ({fords.length_m.sum() / 1000:.1f} km) touch or cross a river without being a bridge (ford, culvert, or a position error in OpenStreetMap)")

# %% [markdown]
# ## 2. The DEM (AWS Terrain Tiles, zoom 12)

# %%
# [한국어 설명]  2. DEM 내려받기: AWS 공개 지형 타일(Terrarium PNG: 고도 = R·256 + G + B/256 − 32768 m), 줌 12(이 위도에서 픽셀 약 34 m), 연구 지역을 덮는 타일만. 한 번 받으면 data/raw/dem/에 두고 다시 받지 않습니다.
#   이 타일은 여러 원자료를 합친 전 세계 자료이고, 이 지역의 출처와 수직 오차는 확인하지 않았습니다. 30 m 규모의 고도 잡음이 클 수 있어 경사는 90 m 이동평균으로 다듬어 씁니다.
b = np.array([SEG[s].total_bounds for s in STATES])                 # [상태, (minx, miny, maxx, maxy)]
tr_in = Transformer.from_crs(UTM, 4326, always_xy=True)
lon0, lat0 = tr_in.transform(b[:, 0].min() - 500, b[:, 1].min() - 500); lon1, lat1 = tr_in.transform(b[:, 2].max() + 500, b[:, 3].max() + 500)
ZOOM = 12


def tile_xy(lon, lat, z=ZOOM):
    n = 2 ** z
    return int((lon + 180) / 360 * n), int((1 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2 * n)


tx0, ty1 = tile_xy(lon0, lat0); tx1, ty0 = tile_xy(lon1, lat1)
need = [(x, y) for y in range(ty0, ty1 + 1) for x in range(tx0, tx1 + 1)]
got = 0
for x, y in need:
    f = DEM_DIR / f"{x}_{y}.png"
    if f.exists():
        continue
    for attempt in range(3):
        try:
            r = requests.get(f"https://s3.amazonaws.com/elevation-tiles-prod/terrarium/{ZOOM}/{x}/{y}.png", timeout=60)
            r.raise_for_status(); f.write_bytes(r.content); got += 1; break
        except Exception as e:
            if attempt == 2:
                raise RuntimeError(f"DEM tile {ZOOM}/{x}/{y} could not be downloaded ({e!r}); check the internet connection and run this cell again.")
            time.sleep(2)
print(len(need), "tiles needed,", got, "downloaded now,", round(sum(f.stat().st_size for f in DEM_DIR.glob("*.png")) / 1e6, 1), "MB in", DEM_DIR.relative_to(ROOT))
MOSAIC = np.zeros(((ty1 - ty0 + 1) * 256, (tx1 - tx0 + 1) * 256))
for x, y in need:
    im = np.array(Image.open(DEM_DIR / f"{x}_{y}.png").convert("RGB")).astype(float)
    MOSAIC[(y - ty0) * 256:(y - ty0 + 1) * 256, (x - tx0) * 256:(x - tx0 + 1) * 256] = im[..., 0] * 256 + im[..., 1] + im[..., 2] / 256 - 32768


def elevation(lon, lat, shift_px=(0, 0)):
    """고도(m): 경도·위도 배열 -> 모자이크 픽셀 좌표 -> 쌍선형 보간. shift_px는 정렬 검증용으로 DEM을 일부러 미는 값입니다."""
    n = 2 ** ZOOM * 256
    px = (np.asarray(lon) + 180) / 360 * n - tx0 * 256 + shift_px[0]
    py = (1 - np.arcsinh(np.tan(np.radians(lat))) / np.pi) / 2 * n - ty0 * 256 + shift_px[1]
    return map_coordinates(MOSAIC, [py - 0.5, px - 0.5], order=1, mode="nearest")


# 위치 정렬 검증(알려진 지명의 고도를 기억에 의존하지 않고, 강으로 확인합니다): (1) 강 위의 점은 300 m 떨어진 임의의 점보다 낮아야 하고(계곡 바닥), DEM을 5픽셀(약 170 m) 밀면 그 비율이 떨어져야 합니다.
# (2) OSM 강은 흐르는 방향으로 그려져 있으므로 3 km 이상의 강은 처음 점보다 끝 점의 고도가 낮아야 합니다.
rng = np.random.default_rng(1); tr_fw = Transformer.from_crs(4326, UTM, always_xy=True); tr_bw = Transformer.from_crs(UTM, 4326, always_xy=True)


def valley_share(shift_px):
    lower = []
    for ln in rivers.geometry:
        if ln.length < 400:
            continue
        P = shapely.get_coordinates(shapely.line_interpolate_point(ln, np.arange(0, ln.length, 100))); ang = rng.uniform(0, 2 * np.pi, len(P)); Q = P + np.c_[np.cos(ang), np.sin(ang)] * 300
        lo, la = tr_bw.transform(P[:, 0], P[:, 1]); lo2, la2 = tr_bw.transform(Q[:, 0], Q[:, 1])
        lower.append(elevation(lo, la, shift_px) < elevation(lo2, la2, shift_px))
    return 100 * float(np.concatenate(lower).mean())


v0, v5 = valley_share((0, 0)), valley_share((5, 0))
down = []
for ln in rivers.geometry:
    if ln.length >= 3000:
        P = shapely.get_coordinates(shapely.line_interpolate_point(ln, np.arange(0, ln.length, 100))); lo, la = tr_bw.transform(P[:, 0], P[:, 1]); e = elevation(lo, la); down.append(e[0] > e[-1])
print(f"DEM alignment: a river point is lower than a point 300 m away in {v0:.0f}% of the cases ({v5:.0f}% if the DEM is shifted by 5 pixels, 50% would be chance); {100 * np.mean(down):.0f}% of the {len(down)} rivers longer than 3 km fall from their first to their last point")
assert v0 > v5 + 5 and np.mean(down) > 0.85, "the DEM does not line up with the river lines"

# %% [markdown]
# ## 3. Slope along every segment and the time factor

# %%
# [한국어 설명]  3. 조각별 경사와 시간 배수. 조각을 따라 30 m 간격으로 고도를 재고(90 m 이동평균), 구간마다 경사 s = 고도차/수평거리를 구합니다. Tobler: v(s) = 6·exp(−3.5·|s+0.05|) km/h.
#   그래프는 방향이 없으므로 오르막·내리막 시간의 평균 ½[1/v(s) + 1/v(−s)]를 쓰고, 평지(s=0) 시간 대비 배수로 나타냅니다. 이 배수를 평지 속도 기준 시간에 곱합니다. 경사는 ±1로, 배수는 10으로 상한을 둡니다(DEM 잡음 방지).
V_FLAT = 6 * math.exp(-3.5 * 0.05)                          # 평지에서 Tobler 속도(5.04 km/h) — 분모
K_CAP = 10.0


def tobler_factor(z, ds):
    s = np.clip(np.diff(z) / ds, -1, 1)
    v_up, v_dn = 6 * np.exp(-3.5 * np.abs(s + 0.05)), 6 * np.exp(-3.5 * np.abs(-s + 0.05))
    t = ds / 1000 * 0.5 * (1 / v_up + 1 / v_dn)
    return float(t.sum() / ((ds * len(s)) / 1000 / V_FLAT)), float(np.abs(s).mean()), float(np.abs(s).max())


tr_out = Transformer.from_crs(UTM, 4326, always_xy=True)
for s in STATES:
    geoms = SEG[s].geometry.values; L = shapely.length(geoms)
    n = np.maximum(2, np.ceil(L / 30).astype(int) + 1); idx = np.repeat(np.arange(len(L)), n); off = np.concatenate([[0], np.cumsum(n)[:-1]])
    k = np.arange(n.sum()) - np.repeat(off, n)
    xy = shapely.get_coordinates(shapely.line_interpolate_point(geoms[idx], L[idx] * k / (n[idx] - 1)))
    lon, lat = tr_out.transform(xy[:, 0], xy[:, 1]); zz = elevation(lon, lat)
    fac, mean_s, max_s, climb, z0, z1 = (np.ones(len(L)), np.zeros(len(L)), np.zeros(len(L)), np.zeros(len(L)), np.zeros(len(L)), np.zeros(len(L)))
    for i in range(len(L)):
        zi = zz[off[i]:off[i] + n[i]]; ds = L[i] / (n[i] - 1)
        if n[i] >= 5:                                        # 90 m 이동평균(양 끝은 가장자리 값으로 채움); 너무 짧은 조각은 그대로 둡니다
            zi = np.convolve(np.pad(zi, (1, 1), mode="edge"), np.ones(3) / 3, mode="valid")
        if L[i] > 0:
            fac[i], mean_s[i], max_s[i] = tobler_factor(zi, ds)
        climb[i] = np.clip(np.diff(zi), 0, None).sum(); z0[i], z1[i] = zi[0], zi[-1]
    capped = fac > K_CAP
    a = ATTR[s]; a["z_start_m"], a["z_end_m"], a["climb_m"], a["mean_abs_slope"], a["max_abs_slope"] = z0, z1, climb, mean_s, max_s
    a["time_factor"] = np.where(a.bridge, 1.0, np.minimum(fac, K_CAP)); a["factor_capped"] = capped & ~a.bridge.to_numpy()
    a.round(4).to_csv(OUT_T / f"segment_attributes_{s}.csv", index=False)
rows = []
for s in STATES:
    a = ATTR[s].assign(label=lambda x: np.where(x.bridge, "bridge", x.cls))
    for lab, h in a.groupby("label"):
        w = h.length_m
        rows.append(dict(state=s, segment_type=lab, segments=len(h), km=w.sum() / 1000, mean_abs_slope_pct=100 * np.average(h.mean_abs_slope, weights=w), p90_mean_slope_pct=100 * h.mean_abs_slope.quantile(0.9),
                         time_factor_median=h.time_factor.median(), time_factor_mean=np.average(h.time_factor, weights=w), time_factor_p90=h.time_factor.quantile(0.9), factor_over_1_5_pct=100 * (h.time_factor > 1.5).mean(), capped=int(h.factor_capped.sum())))
SS = pd.DataFrame(rows); SS.round(2).to_csv(OUT_T / "slope_summary.csv", index=False)
print(SS.round(2).to_string(index=False))

# %% [markdown]
# ## 4. The analysis again with slope-corrected times

# %%
# [한국어 설명]  4. 같은 분석을 경사 보정 시간으로 다시: 세 시나리오(flat / slope_trail / slope_all) × 상태 2개(P, Q). 끊기 방법 4가지(5b주차와 같은 난수·같은 순서, 많이 쓰는 길부터는 시나리오마다 다시 계산),
#   끊기 전 접근성, 지자체별 홍수 손실, 홍수 vs 무작위(241조각·200회). 계산은 08번과 같은 방식이고, 같은 두 점을 잇는 조각은 가장 빠른 것만 씁니다(3~6주차 코드는 합산했음; 08·09번 참고).
SCEN = ["flat", "slope_trail", "slope_all", "slope_trail_norm", "slope_all_norm"]


def times_for(s, scen):
    """flat: 3~5b주차 시간 / slope_*: 조각 시간에 경사 배수를 곱함(trail=샛길만, all=전부) / *_norm: 배수를 분류별 (길이 가중) 평균으로 나눠 분류별 평균 속도는 그대로 두고 어느 조각이 느린지만 바꿈."""
    f = ATTR[s].time_factor.to_numpy().copy(); a = ATTR[s]
    if scen == "flat":
        return np.maximum(Z[f"{s}_t"], 1e-9)
    if scen.endswith("_norm"):
        for c in V0:
            m = (CLS[s] == c) & ~a.bridge.to_numpy()
            f[m] = f[m] / np.average(f[m], weights=a.length_m.to_numpy()[m])
    use = (CLS[s] == "trail") if scen.startswith("slope_trail") else np.ones(len(f), bool)
    return np.maximum(Z[f"{s}_t"] * np.where(use, f, 1.0), 1e-9)


def matrix(s, t, keep, k):
    a, bb = Z[f"{s}_a"], Z[f"{s}_b"]; src = np.full(len(FB[k]), N_ALL)
    r = np.concatenate([a[keep], src]); c = np.concatenate([bb[keep], FB[k]]); w = np.concatenate([t[keep], np.maximum(FL[k], 1e-9)])
    lo, hi = np.minimum(r, c), np.maximum(r, c); key = lo.astype(np.int64) * (N_ALL + 1) + hi
    o = np.lexsort((w, key)); ks = key[o]; sel = o[np.r_[True, ks[1:] != ks[:-1]]]; r, c, w = lo[sel], hi[sel], w[sel]
    return csr_matrix((np.concatenate([w, w]), (np.concatenate([r, c]), np.concatenate([c, r]))), shape=(N_ALL + 1, N_ALL + 1))


def dist(s, t, keep):
    return np.vstack([dijkstra(matrix(s, t, keep, k), directed=False, indices=N_ALL) for k in range(2)])


def metrics(d):
    """[시설종류(병원, 학교), 범위(전체+지자체4), 지표(30·60·120분 안, 닿음)] — 비율(%)."""
    out = np.zeros((2, 5, 4)); places = [np.ones(len(pop), bool)] + [muni == m for m in MUNIS]
    for k in range(2):
        t = d[k][cell_node] + cell_leg
        for g, mask in enumerate(places):
            w, tt = pop[mask], t[mask]
            out[k, g] = [100 * w[tt <= 30].sum() / w.sum(), 100 * w[tt <= 60].sum() / w.sum(), 100 * w[tt <= 120].sum() / w.sum(), 100 * w[np.isfinite(tt)].sum() / w.sum()]
    return out


def importance(s, t):
    a, bb = Z[f"{s}_a"], Z[f"{s}_b"]
    dd, pred = dijkstra(matrix(s, t, np.ones(len(a), bool), 0), directed=False, indices=N_ALL, return_predecessors=True)
    sub = np.zeros(N_ALL + 1); np.add.at(sub, cell_node, np.where(np.isfinite(dd[cell_node]), pop, 0.0)); load = {}
    for nd in np.argsort(-np.where(np.isfinite(dd), dd, -1.0)):
        p = pred[nd]
        if not np.isfinite(dd[nd]) or p < 0:
            continue
        sub[p] += sub[nd]; load[(min(nd, p), max(nd, p))] = sub[nd]
    return np.array([load.get((min(x, y), max(x, y)), 0.0) for x, y in zip(a, bb)])


poly = gpd.read_file(RAW / "boundary/corridor_boundary.geojson").to_crs(UTM).geometry.union_all()
ORDERS = {}
for s in STATES:                                            # 속도·경사와 상관없는 순서는 5b주차와 같은 난수로 한 번만 뽑습니다
    E = len(Z[f"{s}_a"]); bridge, mid = Z[f"{s}_bridge"], Z[f"{s}_mid"]
    rng = np.random.default_rng(SEED); ORDERS[(s, "random")] = [rng.permutation(E) for _ in range(N_REP)]
    rng = np.random.default_rng(SEED); ob = []
    for _ in range(N_REP):
        p = rng.permutation(E); ob.append(np.concatenate([p[bridge[p]], p[~bridge[p]]]))
    ORDERS[(s, "bridges_first")] = ob
    rng = np.random.default_rng(SEED); inside = np.array([poly.contains(Point(x, y)) for x, y in mid]); pts = mid[inside]
    ORDERS[(s, "cluster")] = [np.argsort(np.hypot(mid[:, 0] - pts[c][0], mid[:, 1] - pts[c][1])) for c in (rng.integers(len(pts)) for _ in range(N_REP))]
METHODS = ["random", "bridges_first", "cluster", "important_first"]


def run(s, scen, method):
    t = times_for(s, scen); E = len(t)
    orders = [np.argsort(-(importance(s, t) + np.random.default_rng(SEED).random(E) * 1e-6))] if method == "important_first" else ORDERS[(s, method)]
    res = np.zeros((len(orders), len(STEPS), 2, 5, 4))
    for ri, order in enumerate(orders):
        rank = np.empty(E, int); rank[order] = np.arange(E)
        for si, f in enumerate(STEPS):
            res[ri, si] = metrics(dist(s, t, rank >= int(round(f / 100 * E))))
    return res.mean(0)


def event(scen):
    tP, tQ = times_for("P", scen), times_for("Q", scen); E = len(tP); rng = np.random.default_rng(SEED_EVENT); draws = []
    for _ in range(N_REP_EVENT):
        keep = np.ones(E, bool); keep[rng.choice(E, N_CUT, replace=False)] = False
        m = metrics(dist("P", tP, keep))[:, 0, :]; draws.append([m[0, 1], m[1, 1], m[0, 3], m[1, 3]])
    d = np.array(draws); mq = metrics(dist("Q", tQ, np.ones(len(tQ), bool)))[:, 0, :]
    q = [mq[0, 1], mq[1, 1], mq[0, 3], mq[1, 3]]
    return [dict(measure=nm, Q=q[j], random_mean=d[:, j].mean(), p10=np.percentile(d[:, j], 10), p90=np.percentile(d[:, j], 90), inside=bool(np.percentile(d[:, j], 10) <= q[j] <= np.percentile(d[:, j], 90)))
            for j, nm in enumerate(["health 60 min", "school 60 min", "health reached", "school reached"])]


def first_below(f, y, level):
    below = np.where(y <= level)[0]
    if len(below) == 0:
        return np.nan
    j = below[0]
    return float(f[0]) if j == 0 else float(f[j - 1] + (y[j - 1] - level) / (y[j - 1] - y[j]) * (f[j] - f[j - 1]))


# 시나리오 5개 × 상태 2개 × 방법 4개 = 40개 끊기 작업과 홍수 비교 5개를 여러 프로세스로 나눠 돌립니다(fork 방식: 배열을 복사하지 않고 공유; fork가 없으면 하나씩).
import os
from concurrent.futures import ProcessPoolExecutor
from multiprocessing import get_all_start_methods, get_context


def _cut_task(a):
    scen, s, m = a
    return a, run(s, scen, m)


def _event_task(scen):
    return scen, event(scen)


t0 = time.time(); tasks = [(scen, s, m) for scen in SCEN for s in STATES for m in METHODS]
N_WORKERS = min(4, os.cpu_count() or 1)
if "fork" in get_all_start_methods() and N_WORKERS > 1:
    with ProcessPoolExecutor(N_WORKERS, mp_context=get_context("fork")) as ex:
        CURVES = dict(ex.map(_cut_task, tasks, chunksize=1)); EVT = dict(ex.map(_event_task, SCEN))
else:
    CURVES = dict(_cut_task(a) for a in tasks); EVT = dict(_event_task(sc) for sc in SCEN)
print(f"{len(tasks)} cutting runs and {len(SCEN)} flood comparisons done in {time.time() - t0:.0f} s with {N_WORKERS} process(es)")
# 검증: 평지 시나리오는 5b주차의 곡선과 같아야 합니다(5b는 같은 두 점 사이 조각을 합산했으므로 0.06%p까지의 차이는 허용; 08·09번 참고)
ref = pd.read_csv(IN_T / "pre_event_curves_long.csv"); worst = 0.0
for (scen, s, m), cv in CURVES.items():
    if scen != "flat":
        continue
    for k, kind in enumerate(["health", "school"]):
        for i, met in ((1, "within_60"), (2, "within_120"), (3, "reachable")):      # 지표 축: 0=30분, 1=60분, 2=120분, 3=닿음
            r = ref[(ref.state == s) & (ref.method == m) & (ref.kind == kind) & (ref.place == "all") & (ref.metric == met)].sort_values("cut_percent")["mean"].to_numpy()
            worst = max(worst, np.abs(r - cv[:, k, 0, i]).max())
assert worst < 0.06, worst
print(f"flat scenario reproduces the week-5b curves (60-minute and reached shares; largest difference {worst:.3f} points)")

# %% [markdown]
# ## 5. Result and decision

# %%
# [한국어 설명]  5. 결과표와 판정. 병원 60분 기준으로 시나리오별 끊기 전 값, 홍수 전후 차이, 끊는 방법별 절반 지점, 결론 C2~C5를 표로 만들고, 맨 위에 적어 둔 결정 기준을 적용합니다.
rows = []
for scen in SCEN:
    for s in STATES:
        cv = {m: CURVES[(scen, s, m)] for m in METHODS}; y = {m: cv[m][:, 0, 0, 1] for m in METHODS}
        half = {m: first_below(STEPS, y[m], 0.5 * y[m][0]) for m in METHODS}
        rows.append(dict(scenario=scen, state=s, health_60=cv["random"][0, 0, 0, 1], school_60=cv["random"][0, 1, 0, 1], health_reached=cv["random"][0, 0, 0, 3], health_30=cv["random"][0, 0, 0, 0],
                         half_random=half["random"], half_bridges_first=half["bridges_first"], half_cluster=half["cluster"], half_important_first=half["important_first"],
                         C2=bool(half["important_first"] < 0.5 * half["random"] and half["cluster"] > half["random"]), C3=bool(0.8 <= half["bridges_first"] / half["random"] <= 1.2)))
EF = pd.DataFrame(rows)
loss = {}
for scen in SCEN:
    up = {s: CURVES[(scen, s, "random")][0, 0, 1:, 1] for s in STATES}                      # 병원 60분, 지자체 4곳, 끊기 전
    loss[scen] = dict(zip(MUNIS, up["P"] - up["Q"]))
EF["health_60_loss_P_to_Q"] = EF.scenario.map({sc: CURVES[(sc, "P", "random")][0, 0, 0, 1] - CURVES[(sc, "Q", "random")][0, 0, 0, 1] for sc in SCEN})
EF["C4_flood_inside_band"] = EF.scenario.map({sc: all(r["inside"] for r in EVT[sc]) for sc in SCEN})
EF["C4_health60_Q"] = EF.scenario.map({sc: EVT[sc][0]["Q"] for sc in SCEN}); EF["C4_health60_random_mean"] = EF.scenario.map({sc: EVT[sc][0]["random_mean"] for sc in SCEN})
EF["C5_upper_two_lose_most"] = EF.scenario.map({sc: set(sorted(loss[sc], key=loss[sc].get, reverse=True)[:2]) == {"Uttargaya", "Gosaikunda"} for sc in SCEN})
EF.round(2).to_csv(OUT_T / "slope_effect.csv", index=False)
pd.DataFrame([dict(scenario=sc, **{m: round(v, 2) for m, v in loss[sc].items()}) for sc in SCEN]).to_csv(OUT_T / "slope_municipality_loss.csv", index=False)
pd.DataFrame([dict(scenario=sc, **r) for sc in SCEN for r in EVT[sc]]).round(2).to_csv(OUT_T / "slope_event_vs_random.csv", index=False)
print(EF[["scenario", "state", "health_60", "health_30", "school_60", "health_reached", "half_random", "half_important_first", "half_cluster", "C2", "C3", "health_60_loss_P_to_Q", "C4_flood_inside_band", "C5_upper_two_lose_most"]].round(1).to_string(index=False))
print("\nloss P->Q by municipality (hospital, 60 min):"); print(pd.read_csv(OUT_T / "slope_municipality_loss.csv").to_string(index=False))

base = EF[EF.scenario == "flat"].set_index("state"); trail = EF[EF.scenario == "slope_trail"].set_index("state"); allc = EF[EF.scenario == "slope_all"].set_index("state")
norm = EF[EF.scenario == "slope_trail_norm"].set_index("state"); alln = EF[EF.scenario == "slope_all_norm"].set_index("state")
move = {s: float(trail.loc[s, "health_60"] - base.loc[s, "health_60"]) for s in STATES}
flips = [c for c in ("C2", "C3", "C4_flood_inside_band", "C5_upper_two_lose_most") if any(bool(trail.loc[s, c]) != bool(base.loc[s, c]) for s in STATES)]
use_slope = any(abs(v) > 2 for v in move.values()) or bool(flips)
msg = [f"slope_trail moves hospital access within 60 minutes by {move['P']:+.1f} points (before the flood) and {move['Q']:+.1f} points (after); the rule's limit is 2 points.",
       f"Conclusions that change under slope_trail: {flips if flips else 'none'}.",
       f"Upper bound slope_all: {allc.loc['P', 'health_60'] - base.loc['P', 'health_60']:+.1f} / {allc.loc['Q', 'health_60'] - base.loc['Q', 'health_60']:+.1f} points; conclusions that change: "
       f"{[c for c in ('C2', 'C3', 'C4_flood_inside_band', 'C5_upper_two_lose_most') if any(bool(allc.loc[s, c]) != bool(base.loc[s, c]) for s in STATES)] or 'none'}.",
       "Rescaled so that the class average speed is unchanged (only which segments are slow changes): slope_trail_norm moves hospital access within 60 minutes by "
       f"{norm.loc['P', 'health_60'] - base.loc['P', 'health_60']:+.1f} / {norm.loc['Q', 'health_60'] - base.loc['Q', 'health_60']:+.1f} points; slope_all_norm by {alln.loc['P', 'health_60'] - base.loc['P', 'health_60']:+.1f} / {alln.loc['Q', 'health_60'] - base.loc['Q', 'health_60']:+.1f}; "
       f"conclusions that change under slope_all_norm: {[c for c in ('C2', 'C3', 'C4_flood_inside_band', 'C5_upper_two_lose_most') if any(bool(alln.loc[s, c]) != bool(base.loc[s, c]) for s in STATES)] or 'none'}.",
       "DECISION by the rule: " + ("USE the slope in the main model." if use_slope else "KEEP the main model flat; report the slope as a sensitivity.")]
if (OUT_T.parent / "week7_tables/sensitivity_uncut.csv").exists():                                   # 7주차 표가 있으면 속도 시나리오의 범위와 견줍니다
    U = pd.read_csv(OUT_T.parent / "week7_tables/sensitivity_uncut.csv"); U = U[(U.place == "all") & (U.kind == "health") & (U.metric == "within_60") & ~U.scenario.str.startswith("attach")]
    for s in STATES:
        lo, hi = U[U.state == s].value.min(), U[U.state == s].value.max()
        msg.append(f"{s}: flat {base.loc[s, 'health_60']:.1f}%, slope_trail {trail.loc[s, 'health_60']:.1f}%, slope_all {allc.loc[s, 'health_60']:.1f}%; the twelve speed scenarios of week 7 span {lo:.1f}-{hi:.1f}%.")
(OUT_T / "slope_decision.txt").write_text("\n".join(msg) + "\n", encoding="utf-8")
print("\n" + "\n".join(msg))

# %%
# [한국어 설명]  그림 두 장. fig1: 홍수 이전 네트워크(P)의 강까지 거리(왼쪽)와 경사 시간 배수(오른쪽). fig2: 조각 종류별 시간 배수의 분포와 시나리오별 병원 60분 접근.
fig, axs = plt.subplots(1, 2, figsize=(14, 7))
g = SEG["P"].copy(); a = ATTR["P"]
g["river_class"] = pd.cut(a.river_dist_m, [-1, 1, 100, 500, 1e9], labels=["touches or crosses a river", "within 100 m", "100-500 m", "farther than 500 m"])
for lab, col, lw in (("farther than 500 m", "#D1D5DB", 0.4), ("100-500 m", "#9CA3AF", 0.5), ("within 100 m", "#E8833A", 0.8), ("touches or crosses a river", "#1D4ED8", 1.0)):
    g[g.river_class == lab].plot(ax=axs[0], color=col, lw=lw, label=lab)
rivers.plot(ax=axs[0], color="#60A5FA", lw=0.6, alpha=0.7); axs[0].legend(loc="lower right", fontsize=8); axs[0].set_title("Distance of each segment to the nearest river (before the flood, P)")
fa = np.minimum(a.time_factor.to_numpy(), 4); sel = ~a.bridge.to_numpy()
g[sel].assign(f=fa[sel]).plot(ax=axs[1], column="f", cmap="YlOrRd", lw=0.8, legend=True, legend_kwds={"label": "time factor (1 = flat; shown up to 4)", "shrink": 0.6})
axs[1].set_title("Travel-time factor from the slope (Tobler, both directions averaged)")
for ax in axs:
    ax.set_aspect("equal"); ax.set_xticks([]); ax.set_yticks([])
fig.tight_layout(rect=(0, 0, 1, 0.97)); fig.savefig(OUT_F / "fig1_river_distance_and_slope_factor.png", dpi=140); plt.close(fig)

fig, axs = plt.subplots(1, 2, figsize=(13, 4.8))
for lab, col in (("road", "#586A70"), ("track", "#E8833A"), ("trail", "#1D4ED8")):
    h = ATTR["P"][(ATTR["P"].cls == lab) & ~ATTR["P"].bridge]; axs[0].hist(np.minimum(h.time_factor, 4), bins=np.linspace(1, 4, 40), alpha=0.55, color=col, label=f"{lab} (n={len(h)})", weights=h.length_m / 1000)
axs[0].set_xlabel("time factor from the slope (1 = flat)"); axs[0].set_ylabel("km of network"); axs[0].legend(); axs[0].set_title("How much the slope would slow each kind of segment (P)")
w = 0.16
for j, scen in enumerate(SCEN):
    axs[1].bar(np.arange(2) + (j - 2) * w, [EF[(EF.scenario == scen) & (EF.state == s)].health_60.iloc[0] for s in STATES], w, label=scen, color=["#9CA3AF", "#0F4C81", "#D62828", "#7FA8D1", "#E8A0A0"][j])
axs[1].set_xticks(range(2)); axs[1].set_xticklabels(["before the flood (P)", "after the flood (Q)"]); axs[1].set_ylabel("people within 60 min of a hospital/clinic (%)"); axs[1].set_ylim(50, 100); axs[1].legend(fontsize=8); axs[1].grid(alpha=0.3, axis="y")
axs[1].set_title("Hospital access within 60 minutes, flat and with slope")
fig.tight_layout(); fig.savefig(OUT_F / "fig2_slope_effect.png", dpi=140); plt.close(fig)
print("saved tables to", OUT_T, "and figures to", OUT_F)
