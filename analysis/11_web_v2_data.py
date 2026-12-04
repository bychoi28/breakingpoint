# %% [markdown]
# # Week 8 (prototype): extra data for the second web design (`web_v2/`)
#
# Writes the extra files that the second version of the page needs and the first version does not:
# 1. `terrain.webp` + `terrain.json`: a shaded-relief image of the valley made from the DEM that week 6b downloaded (no new download). It replaces the busy OpenStreetMap basemap.
# 2. `rivers.json`: the OpenStreetMap river lines (already in `data/raw/osm/`), drawn under the road network.
# 3. `flood_gone.json`: the indices of the pre-flood (P) segments that are not in the post-flood (Q) network, for the before/after comparison.
# 4. `route_graph.json`: the network as numbers (end nodes and minutes of every segment, node positions, where the village cells and the facilities attach) so that the page can find, in the browser, the route from a clicked village to the nearest facility.
# 5. `assume.json`: speed class and slope factor of every segment and the candidate nodes of every cell, for the reader's own assumptions (week 7 and 6b definitions).
#
# Needs `data/raw/dem/terrarium_z12/` (script 10), `data/raw/osm/rivers.json`, `network_states_arrays.npz` (week 5).

# %%
# [한국어 설명]  web_v2(어두운 지형 디자인)가 쓰는 자료를 만듭니다. 새로 내려받는 것은 없습니다.
#   1) terrain.webp: 6b주차에 받은 DEM으로 음영기복도(hillshade)를 만들어, 글자가 어지러운 OpenStreetMap 바탕지도 대신 깝니다.
#   2) rivers.json: 이미 받아 둔 OSM 강 선. 길 아래에 얇게 그립니다.
#   3) flood_gone.json: 홍수 이전(P) 조각 중 홍수 이후(Q) 네트워크에 없는 것의 번호. 전·후 비교 화면에서 빨갛게 보여 줍니다(양 끝 점 번호가 같은 조각을 같은 조각으로 봅니다).
#   4) route_graph.json: 마을을 눌렀을 때 브라우저가 가장 가까운 시설까지 최단 경로를 찾는 데 필요한 숫자(조각의 양 끝 점·시간, 점의 위치, 마을 칸과 시설이 붙은 점).
import json
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter

ROOT = Path(__file__).resolve().parents[1] if "__file__" in globals() else Path("breaking-point").resolve()
RAW, PROC = ROOT / "data/raw", ROOT / "data/processed"
OUT = ROOT / "web_v2/data"
OUT.mkdir(parents=True, exist_ok=True)
Z, TILE = 12, 256


def r5(x):
    return round(float(x), 5)


# %% [markdown]
# ## 1. Shaded relief from the DEM tiles

# %%
# [한국어 설명]  1. DEM 타일(Terrarium PNG)을 이어 붙여 고도 배열을 만들고, 음영기복도로 바꿉니다.
#   고도(m) = R·256 + G + B/256 − 32768. 타일은 웹 메르카토르 격자라 그대로 이어 붙인 그림이 지도(Leaflet)와 정확히 겹칩니다.
#   가장자리: DEM이 연구 지역보다 조금만 넓어서, 그림 가장자리 90픽셀(약 3 km)은 투명하게 번지게(알파) 해 어두운 배경으로 녹아들게 합니다.
#   라이트 테마용으로 같은 음영에 밝은 종이색 팔레트를 입힌 terrain_light.webp도 만듭니다.
#   음영: 해가 북서쪽(방위 315°) 위 40°에 있다고 보고 면의 기울기와 방향으로 밝기를 계산합니다. 어두운 지도라서 평지는 중간 밝기(0.55), 해를 마주 보는 비탈은 밝게 둡니다.
#   색: 고도에 따라 어두운 청록(골짜기) → 회청색(바위) → 흰색(눈)으로 입힌 뒤 음영 밝기를 곱합니다.
tiles = sorted(p for p in (RAW / "dem/terrarium_z12").glob("*.png"))
xs = sorted({int(p.stem.split("_")[0]) for p in tiles})
ys = sorted({int(p.stem.split("_")[1]) for p in tiles})
x0, x1, y0, y1 = xs[0], xs[-1], ys[0], ys[-1]
assert len(tiles) == (x1 - x0 + 1) * (y1 - y0 + 1), "the DEM tiles do not form a full rectangle"
dem = np.zeros(((y1 - y0 + 1) * TILE, (x1 - x0 + 1) * TILE))
for x in xs:
    for y in ys:
        a = np.array(Image.open(RAW / f"dem/terrarium_z12/{x}_{y}.png").convert("RGB")).astype(float)
        dem[(y - y0) * TILE:(y - y0 + 1) * TILE, (x - x0) * TILE:(x - x0 + 1) * TILE] = a[..., 0] * 256 + a[..., 1] + a[..., 2] / 256 - 32768
print("DEM", dem.shape, "elevation", round(dem.min()), "to", round(dem.max()), "m")


def tile_lonlat(x, y, z=Z):
    """Upper-left corner of tile (x, y) as (lon, lat)."""
    n = 2 ** z
    return x / n * 360 - 180, np.degrees(np.arctan(np.sinh(np.pi * (1 - 2 * y / n))))


west, north = tile_lonlat(x0, y0)
east, south = tile_lonlat(x1 + 1, y1 + 1)
lat_rows = np.degrees(np.arctan(np.sinh(np.pi * (1 - 2 * (y0 + (np.arange(dem.shape[0]) + 0.5) / TILE) / 2 ** Z))))   # latitude of every pixel row
pix_m = 156543.03392 / 2 ** Z * np.cos(np.radians(lat_rows))[:, None]                                                  # ground size of a pixel (m), smaller toward the pole

d = gaussian_filter(dem, 1.0)                                  # light smoothing removes the stair steps of the source data
gy, gx = np.gradient(d)
gx, gy = gx / pix_m, gy / pix_m                                # meters of rise per meter of run (image y points south)
slope = np.arctan(np.hypot(gx, gy))
aspect = np.arctan2(-gx, gy)                                   # direction the slope faces, 0 = north
az, alt = np.radians(315), np.radians(40)
shade = np.clip(np.sin(alt) * np.cos(slope) + np.cos(alt) * np.sin(slope) * np.cos(az - aspect), 0, 1)
shade = 0.15 + 0.85 * shade / np.percentile(shade, 99.5)       # keep valleys dark but readable
shade = np.clip(shade, 0, 1.15)

stops = np.array([[0, 14, 31, 37], [1200, 20, 42, 49], [2500, 33, 58, 66], [3800, 62, 86, 96], [5000, 92, 114, 124], [6200, 140, 160, 170], [7200, 186, 200, 207]], float)
rgb = np.stack([np.interp(d, stops[:, 0], stops[:, c]) for c in (1, 2, 3)], axis=-1)
rgb = np.clip(rgb * (0.45 + 0.75 * shade[..., None]), 0, 255).astype(np.uint8)
# the DEM covers only a little more than the study area, so the picture fades into the dark page background at its edges (alpha channel) instead of ending in a hard rectangle
FEATHER = 90                                                   # pixels (about 3 km) over which the picture fades out
edge = np.minimum.reduce([np.arange(dem.shape[1])[None, :] + 0.0 * dem, dem.shape[1] - 1 - np.arange(dem.shape[1])[None, :] + 0.0 * dem,
                          np.arange(dem.shape[0])[:, None] + 0.0 * dem, dem.shape[0] - 1 - np.arange(dem.shape[0])[:, None] + 0.0 * dem])
t = np.clip(edge / FEATHER, 0, 1)
alpha = (255 * t * t * (3 - 2 * t)).astype(np.uint8)           # smoothstep
img = Image.fromarray(np.dstack([rgb, alpha]), "RGBA")
img.save(OUT / "terrain.webp", quality=88, alpha_quality=90, method=6)
# the light theme gets the same relief in pale paper tones (valleys a little darker than ridges, low contrast so that the colored data stays in front)
stops_l = np.array([[0, 206, 220, 214], [1200, 212, 224, 217], [2500, 223, 229, 224], [3800, 235, 238, 234], [5000, 243, 244, 242], [6200, 250, 250, 249], [7200, 255, 255, 255]], float)
rgb_l = np.stack([np.interp(d, stops_l[:, 0], stops_l[:, c]) for c in (1, 2, 3)], axis=-1)
rgb_l = np.clip(rgb_l * (0.60 + 0.52 * shade[..., None]), 0, 255).astype(np.uint8)
Image.fromarray(np.dstack([rgb_l, alpha]), "RGBA").save(OUT / "terrain_light.webp", quality=88, alpha_quality=90, method=6)
json.dump({"file": "terrain.webp", "file_light": "terrain_light.webp", "bounds": [[r5(south), r5(west)], [r5(north), r5(east)]], "zoom_source": Z}, open(OUT / "terrain.json", "w"))
print("terrain.webp", round((OUT / "terrain.webp").stat().st_size / 1e6, 2), "MB; bounds", [r5(south), r5(west)], [r5(north), r5(east)])

# %% [markdown]
# ## 2. Rivers

# %%
# [한국어 설명]  2. 이미 받아 둔 OSM 강 선을 경도·위도 한 줄 목록으로 저장합니다(좌표 소수 넷째 자리, 약 10 m: 장식용이라 충분).
rv = json.load(open(RAW / "osm/rivers.json"))["elements"]
lines = [[c for p in w["geometry"] for c in (round(p["lon"], 4), round(p["lat"], 4))] for w in rv if w.get("geometry") and len(w["geometry"]) > 1]
json.dump({"lines": lines}, open(OUT / "rivers.json", "w"), separators=(",", ":"))
print("rivers", len(lines), "lines,", round((OUT / "rivers.json").stat().st_size / 1e3), "KB")

# %% [markdown]
# ## 3. Pre-flood segments that are not in the post-flood network

# %%
# [한국어 설명]  3. 홍수 이전(P)의 조각 중 홍수 이후(Q)에 없는 것: 양 끝 점 번호(작은 쪽, 큰 쪽)가 Q에 없는 조각. 웹페이지는 이 번호로 "사라진 길"을 빨갛게 그립니다.
#   이 수(319조각, 같은 두 점을 잇는 병렬 조각 16개 포함)는 5주차의 '홍수가 끊은 조각 241'과 같지 않습니다. 5주차는 Q를 OSM에서 파괴 기록을 빼서 만든 방식으로 세었고, 여기는 두 지도의 조각 차이를 그대로 센 것이라서 그림 설명에 수를 쓰지 않습니다.
A = {k: v for k, v in np.load(PROC / "week5_tables/network_states_arrays.npz").items()}   # 게으르게 읽는 npz를 한 번에 읽어 둠


def pairs(s):
    return {(min(x, y), max(x, y)) for x, y in zip(A[f"{s}_a"], A[f"{s}_b"])}


q = pairs("Q")
gone = [i for i, (x, y) in enumerate(zip(A["P_a"], A["P_b"])) if (min(x, y), max(x, y)) not in q]
json.dump({"P": gone}, open(OUT / "flood_gone.json", "w"), separators=(",", ":"))
print("P segments missing from Q:", len(gone), "of", len(A["P_a"]))

# %% [markdown]
# ## 4. The network as numbers, for the route of a clicked village

# %%
# [한국어 설명]  4. 마을을 눌렀을 때 그 마을에서 가장 가까운 시설까지의 길을 브라우저가 직접 찾도록, 네트워크를 숫자로 내보냅니다.
#   - 조각마다 양 끝 점 번호(a, b)와 지나는 시간(분)  - 점의 위치(경도·위도)  - 마을 칸이 붙은 점과 칸에서 점까지 걷는 시간  - 시설(병원·학교)이 붙은 점, 걷는 시간, 점에 붙은 시설 중 가장 가까운 시설의 번호.
#   점 위치: 3주차 점 층(nodes)의 좌표. 5주차에 더한 새 점(번호 ≥ 점 층 길이)은 조각 선의 끝점에서 얻습니다. 선의 첫 점은 b, 마지막 점은 a입니다(아래에서 확인).
#   시간은 64비트 실수 그대로 저장해, 브라우저의 최단 경로가 시뮬레이션 파일의 값(올림한 분)과 같은 결과를 내도록 합니다.
import base64

import geopandas as gpd
import pandas as pd

nodes = gpd.read_file(PROC / "network_study_area.gpkg", layer="nodes").set_index("osmid")
fac = gpd.read_file(PROC / "access_baseline.gpkg", layer="facilities")
NN, N_ALL = len(nodes), int(A["N_ALL"])
nl = nodes.to_crs(4326)
xy = np.zeros((N_ALL, 2))
xy[:NN, 0], xy[:NN, 1] = nl.geometry.x.to_numpy(), nl.geometry.y.to_numpy()
lines = {s: json.load(open(OUT / f"network_{s}.json"))["lines"] for s in ("P", "Q")}

first_is_b = tie = 0                                           # check the end point rule on all segments whose two nodes are in the node layer
extra = {}
for s in ("P", "Q"):
    for i, (a, b) in enumerate(zip(A[f"{s}_a"], A[f"{s}_b"])):
        L = lines[s][i]
        f, l = np.array(L[:2]), np.array(L[-2:])
        if a < NN and b < NN:
            d_fb = np.hypot(*(f - xy[b])) + np.hypot(*(l - xy[a]))
            d_fa = np.hypot(*(f - xy[a])) + np.hypot(*(l - xy[b]))
            first_is_b += d_fb < d_fa
            tie += abs(d_fb - d_fa) < 1e-9
            assert min(d_fa, d_fb) < 3e-4, "a segment does not end at its nodes"
        for n, pt in ((b, f), (a, l)):
            if n >= NN:
                extra.setdefault(int(n), []).append(pt)
for n, pts in extra.items():
    xy[n] = np.mean(pts, axis=0)
print("end point rule: first = b for", first_is_b, "segments;", tie, "ties; new nodes placed from segment ends:", len(extra))


def b64(arr, dtype):
    return base64.b64encode(np.ascontiguousarray(arr, dtype=dtype).tobytes()).decode()


places = json.load(open(OUT / "places.json"))["facilities"]
route = {"n": N_ALL, "xy": b64(xy, "<f4"), "cell": {"node": b64(A["cell_node"], "<i4"), "leg": b64(A["cell_leg"], "<f8")}, "fac": {}}
for s in ("P", "Q"):
    route[s] = {"a": b64(A[f"{s}_a"], "<i4"), "b": b64(A[f"{s}_b"], "<i4"), "t": b64(A[f"{s}_t"], "<f8")}
for k, kind in enumerate(("health", "school")):
    fb, fl, fi = A[f"fb{k}"], A[f"fl{k}"], []
    for n, leg in zip(fb, fl):
        rows = fac[(fac.kind == kind) & (fac.node == nodes.index[n])]
        j = rows.snap_m.idxmin()                                # the facility of this kind at this node with the shortest walk
        assert np.isclose(rows.snap_m.min() / 1000 / 4 * 60, leg), "walking time of a facility does not match"
        fi.append(int(fac.index.get_loc(j)))
        assert places[fi[-1]]["kind"] == kind
    route["fac"][kind] = {"node": [int(x) for x in fb], "leg": b64(fl, "<f8"), "fi": fi}
json.dump(route, open(OUT / "route_graph.json", "w"), separators=(",", ":"))
print("route_graph.json", round((OUT / "route_graph.json").stat().st_size / 1e3), "KB;", N_ALL, "nodes;", {k: len(v["node"]) for k, v in route["fac"].items()}, "facility attach nodes")

# %% [markdown]
# ## 5. What the reader can change in the simulator: speed class and slope factor of every segment, candidate nodes of every cell

# %%
# [한국어 설명]  5. 시뮬레이터의 '가정 바꾸기'에 필요한 자료(7주차 08번·6b주차 10번과 같은 정의):
#   - 조각마다 속도 분류(0 도로 25, 1 비포장 12, 2 오솔길 4 km/h): 길이/시간에서 거꾸로 구한 유효 속도로 정합니다(08번과 같고, 오차가 정확히 0인지 확인).
#   - 조각마다 경사 시간 배수(10번의 segment_attributes_*.csv, 다리는 1).
#   - 마을 칸마다 반경 2 km 안의 원래 점(점 층 6,615개)과 직선 거리(m): 붙이는 반경 R을 바꾸면 칸은 원래 점과 반경 R 안의 점 중 가장 빨리 닿는 점으로 걷습니다(08번 attach).
V0 = {"road": 25.0, "track": 12.0, "trail": 4.0}
assume = {"r_max_m": 2000, "classes": list(V0), "v0": list(V0.values())}
for s in ("P", "Q"):
    g = gpd.read_file(PROC / "week5_tables/network_states_segments.gpkg", layer=s)
    assert (g.row.to_numpy() == np.arange(len(g))).all()
    v_eff = g.geometry.length.to_numpy() / 1000 / (np.maximum(A[f"{s}_t"], 1e-9) / 60)
    ref = np.array(list(V0.values())); pick = np.abs(np.log(v_eff[:, None] / ref[None, :])).argmin(1)
    assert np.abs(v_eff / ref[pick] - 1).max() < 0.01, s
    sa = pd.read_csv(PROC / f"week6b_tables/segment_attributes_{s}.csv")
    assert (sa.row.to_numpy() == np.arange(len(g))).all() and (sa.cls.to_numpy() == np.array(list(V0))[pick]).all()
    assume[s] = {"cls": b64(pick, "u1"), "sf": b64(sa.time_factor.to_numpy(), "<f8")}
    print(s, "classes:", dict(zip(*np.unique(np.array(list(V0))[pick], return_counts=True))), "| slope factor median", round(float(np.median(sa.time_factor)), 3))
cells_utm = gpd.read_file(PROC / "access_baseline.gpkg", layer="cells")
cxy = np.column_stack([cells_utm.geometry.x, cells_utm.geometry.y]); nxy = np.column_stack([nodes.geometry.x, nodes.geometry.y])
off, cn, cd = [0], [], []
for i in range(len(cxy)):
    dd = np.hypot(nxy[:, 0] - cxy[i, 0], nxy[:, 1] - cxy[i, 1]); idx = np.where(dd <= assume["r_max_m"])[0]
    cn.extend(idx.tolist()); cd.extend(dd[idx].tolist()); off.append(len(cn))
assume["cand"] = {"off": b64(off, "<i4"), "node": b64(cn, "<u2"), "dist": b64(cd, "<f4")}   # 32-bit distances: below 0.001 m of error within 2 km
json.dump(assume, open(OUT / "assume.json", "w"), separators=(",", ":"))
print("assume.json", round((OUT / "assume.json").stat().st_size / 1e3), "KB;", len(cn), "cell-node pairs within", assume["r_max_m"], "m")

# %% [markdown]
# ## 6. Names for unnamed facilities and for village cells (week 8, 2026-11-20)

# %%
# [한국어 설명]  6. 이름 채우기: 병원·학교 139곳 중 11곳은 OSM에 이름이 없고, 마을 칸(1 km)에는 이름이 없습니다.
#   3주차에 받아 둔 OSM 마을 이름 자료(populated_places.parquet, 영어·네팔어 이름)에서 연구 지역(+3 km)의 이름 있는 장소 119곳을 골라,
#   시설과 칸마다 가장 가까운 장소(1.5 km 안)를 붙입니다. 페이지는 "병원 (Betrawati 부근)", "Betrawati 부근 마을"처럼 씁니다. 원래 이름은 그대로 둡니다.
import re

import shapely

UTM = 32645
NEAR_M = 1500                                                     # a place farther than this is not used as a name
pp = pd.read_parquet(RAW / "week3/populated_places.parquet")
pg = gpd.GeoDataFrame(pp.drop(columns=["geom", "bbox"]), geometry=shapely.from_wkb(pp.geom.to_numpy()), crs=4326).to_crs(UTM)
pg["geometry"] = pg.representative_point()
area = gpd.read_file(RAW / "boundary/corridor_boundary.geojson").to_crs(UTM).geometry.union_all().buffer(3000)
pg = pg[pg.within(area)].copy()
latin = pg.name_latin.fillna(pg.name_en).fillna(pg.name)
deva = pg.name_ne.fillna(pg.name.where(pg.name.str.contains("[ऀ-ॿ]", na=False)))
keep = latin.notna() & ~latin.fillna("").str.contains(r"\?") & ~latin.fillna("").str.contains("[ऀ-ॿ]")
pg, latin, deva = pg[keep], latin[keep], deva[keep]
plc = [{"en": str(a), "ne": (str(b) if isinstance(b, str) else str(a))} for a, b in zip(latin, deva)]
pxy = np.column_stack([pg.geometry.x, pg.geometry.y])


def nearest(points):
    """index of the nearest named place within NEAR_M (or -1) and its distance in m, for every point (UTM)"""
    d = np.hypot(points[:, None, 0] - pxy[None, :, 0], points[:, None, 1] - pxy[None, :, 1])
    j = d.argmin(1); dm = d[np.arange(len(points)), j]
    return np.where(dm <= NEAR_M, j, -1), np.round(dm).astype(int)


cells_utm = gpd.read_file(PROC / "access_baseline.gpkg", layer="cells")
fac_all = gpd.read_file(PROC / "access_baseline.gpkg", layer="facilities")
ci, cd_ = nearest(np.column_stack([cells_utm.geometry.x, cells_utm.geometry.y]))
fi, fd = nearest(np.column_stack([fac_all.geometry.x, fac_all.geometry.y]))
ftype = [str(t).split(",")[0] if isinstance(t, str) else k for t, k in zip(fac_all.tags, fac_all.kind)]   # hospital / clinic / school ...
json.dump({"near_max_m": NEAR_M, "places": plc, "cells": {"place": ci.tolist(), "m": cd_.tolist()},
           "facilities": {"type": ftype, "place": fi.tolist(), "m": fd.tolist()}},
          open(OUT / "names.json", "w"), ensure_ascii=False, separators=(",", ":"))
unnamed = fac_all.name.isna()
print("names.json:", len(plc), "named places; cells with a place within", NEAR_M, "m:", int((ci >= 0).sum()), "of", len(ci),
      "| unnamed facilities:", int(unnamed.sum()), "of which with a place:", int((fi[unnamed.to_numpy()] >= 0).sum()))

# %% [markdown]
# ## 7. Where to watch out: what happened or could happen on every segment (week 8, 2026-11-20)

# %%
# [한국어 설명]  7. 조각마다 위험 표시(비트): 과거에 실제로 일어난 일과, 같은 일이 다시 일어날 만한 곳.
#   bit0 2026년 8월 홍수 범위(HOT, 관측)와 닿음 · bit1 HOT가 부서짐·손상으로 기록한 길/다리에서 20 m 안
#   bit2 본류(Bhote Koshi–Trishuli, 상류 吉隆藏布·东林藏布 포함)에서 300 m 안: 2025년 7월 빙하호 홍수와 2026년 8월 토석류가 지나간 길
#   bit3 강(OSM 강 선)에서 100 m 안(6b주차 거리) · bit4 가파른 비탈: 조각을 따라 주변 약 100 m의 지형 경사 중앙값이 30° 이상(산사태가 잘 나는 경사; DEM z12, 대용 지표)
#   bit5 다리. 그리고 HOT 다리 피해 평가 58곳(이름·상태)을 지도 표시용으로 저장합니다. 새로 내려받는 것은 없습니다.
from pyproj import Transformer
from scipy.ndimage import maximum_filter

FLAGS = ["flood2026", "damaged2026", "mainstem", "river100", "steep30", "bridge", "landslide2015", "flood2025"]   # bits 6-7 since 2026-12-03 (analysis/17_past_events.py)
MAIN_M, RIVER_M, STEEP_DEG, HIT_M = 300, 100, 30.0, 20
MAIN_RE = re.compile(r"Trishuli|Trisuli|त्रिशुली|भोटे कोशी|Bhote|吉隆藏布|东林藏布", re.I)
fx = gpd.read_file(RAW / "week5/hot_flood_npl_flood_extent.geojson").to_crs(UTM).geometry.union_all()
dmg = gpd.read_file(RAW / "week5/hot_flood_npl_destroyed_features_osm.geojson").to_crs(UTM)
dmg = dmg[dmg.intersects(area.buffer(2000))]
dmg_buf = dmg.geometry.buffer(HIT_M).union_all()
rv_all = [w for w in json.load(open(RAW / "osm/rivers.json"))["elements"] if w.get("geometry") and len(w["geometry"]) > 1]
main_lines = [shapely.LineString([(p["lon"], p["lat"]) for p in w["geometry"]]) for w in rv_all
              if (w.get("tags") or {}).get("waterway") == "river" and MAIN_RE.search((w.get("tags") or {}).get("name", ""))]
main = gpd.GeoSeries(main_lines, crs=4326).to_crs(UTM).union_all()
main_buf = main.buffer(MAIN_M)
slope_deg = maximum_filter(np.degrees(slope), size=3)             # steepest slope within about 100 m (3 x 3 pixels of ~34 m)
to_ll = Transformer.from_crs(UTM, 4326, always_xy=True)
n2 = 2 ** Z * TILE


def steep_of(geom):
    pts = [geom.interpolate(t) for t in np.linspace(0, geom.length, max(2, int(geom.length // 30) + 1))]
    lon, lat = to_ll.transform([p.x for p in pts], [p.y for p in pts])
    px = (np.asarray(lon) + 180) / 360 * n2 - x0 * TILE
    py = (1 - np.arcsinh(np.tan(np.radians(lat))) / np.pi) / 2 * n2 - y0 * TILE
    ix = np.clip(px.astype(int), 0, slope_deg.shape[1] - 1); iy = np.clip(py.astype(int), 0, slope_deg.shape[0] - 1)
    return float(np.median(slope_deg[iy, ix]))


caution = {"flags": FLAGS, "main_m": MAIN_M, "river_m": RIVER_M, "steep_deg": STEEP_DEG, "hit_m": HIT_M}
# (9주차, 12-03) 2015년 지진 산사태 자리와 2025년 7월 빙하호 홍수 자리(레이더 피해 추정): analysis/17_past_events.py가 만든 조각별 표시와 산사태 윤곽
PAST = np.load(PROC / "week9_tables/past_events_flags.npz")
caution["past"] = json.loads(str(PAST["settings"]))
_ls = gpd.read_file(PROC / "week9_tables/landslides_2015_aligned.gpkg", layer="landslides").to_crs(4326)
caution["landslides2015"] = [[r5(v) for xy in shapely.get_coordinates(gg.exterior.simplify(0.0001)) for v in xy] for gg in _ls.geometry]   # outlines, about 10 m simplified
for s in ("P", "Q"):
    g = gpd.read_file(PROC / "week5_tables/network_states_segments.gpkg", layer=s)
    sa = pd.read_csv(PROC / f"week6b_tables/segment_attributes_{s}.csv")
    assert (g.row.to_numpy() == np.arange(len(g))).all() and len(sa) == len(g)
    st = np.array([steep_of(geom) for geom in g.geometry])
    bits = (g.intersects(fx).to_numpy().astype(np.uint8) << 0) | (g.intersects(dmg_buf).to_numpy().astype(np.uint8) << 1) | \
           (g.intersects(main_buf).to_numpy().astype(np.uint8) << 2) | ((sa.river_dist_m.to_numpy() <= RIVER_M).astype(np.uint8) << 3) | \
           ((st >= STEEP_DEG).astype(np.uint8) << 4) | (g.bridge.to_numpy().astype(np.uint8) << 5) | \
           (PAST[f"{s}_ls2015"].astype(np.uint8) << 6) | (PAST[f"{s}_dpm2025"].astype(np.uint8) << 7)   # 2015 landslide site, 2025 flood site (radar), from 17
    caution[s] = b64(bits, "u1")
    caution.setdefault("river_dist_m", {})[s] = b64(np.minimum(np.round(sa.river_dist_m.to_numpy()), 65535), "<u2")   # (9주차) 조각마다 강까지 거리(m): "강에 가까운 길부터" 끊기용
    km = g.geometry.length.to_numpy() / 1000
    print(s, {f: f"{int(((bits >> i) & 1).sum())} seg / {km[((bits >> i) & 1) == 1].sum():.0f} km" for i, f in enumerate(FLAGS)}, "| total", f"{km.sum():.0f} km",
          "| hillside slope median", round(float(np.median(st)), 1), "deg")
hb = gpd.read_file(RAW / "week5/hot_flood_npl_bridge_damage.geojson")
hb = hb[hb.to_crs(UTM).within(area.buffer(2000))]
caution["bridges"] = [{"lon": r5(p.x), "lat": r5(p.y), "name": str(n) if isinstance(n, str) else "", "status": str(t)} for p, n, t in zip(hb.geometry, hb.name, hb.status)]
json.dump(caution, open(OUT / "caution.json", "w"), ensure_ascii=False, separators=(",", ":"))
print("caution.json:", round((OUT / "caution.json").stat().st_size / 1e3), "KB;", len(caution["bridges"]), "assessed bridges", dict(hb.status.value_counts()))
