# %% [markdown]
# # Breaking Point — Week 3: facilities, settlements and baseline access
#
# Starting from the road/trail/bridge network of week 2, this notebook adds **health facilities, schools and settlements (population)** and computes, for the
# **intact** network, how long it takes each settlement to reach the nearest hospital/clinic and the nearest school. Nothing is cut or removed yet.
#
# Three network variants are compared: **A** = OSM as downloaded, **D** = A + the two bridges seen in satellite imagery (the reference), **Dj** = D with small
# disconnected pieces within 250 m of the main piece joined (a sensitivity case, an assumption that was not checked for rivers).
#
# Inputs (data/raw/boundary and data/processed/network_study_area.gpkg come from weeks 1-2; the facility and population files are downloaded in section 0):
# * HOT export of OpenStreetMap (HDX): health facilities, education facilities, populated places (snapshot of 2026-10-07)
# * WorldPop R2025A, 1 km, constrained population counts for 2025 (a modelled estimate, not a census)
#
# Travel times use **assumed** speeds (road 25, track 12, trail 4 km/h) and a straight walking leg (4 km/h) from a place to its nearest mapped node.

# %%
# [한국어 설명]  3주차: 병원·학교·마을(인구)을 2주차 네트워크 위에 올리고, 아무것도 끊지 않은 상태에서 각 마을이 가장 가까운 병원·학교까지
#   몇 분 걸리는지(기준선)를 계산합니다. 입력은 1주차 경계와 2주차 네트워크, 그리고 이 스크립트가 내려받는 병원·학교·인구 자료입니다.
#   지도 3종을 비교합니다: A(OSM 그대로), D(A + 위성사진으로 확인한 다리 2개), Dj(D + 가까이 떨어진 작은 조각을 이은 가정).
#   이동 시간은 가정한 속도(도로 25, 트랙 12, 오솔길 4 km/h)와, 마을·시설에서 가장 가까운 점까지의 직선 도보(4 km/h)로 계산합니다.
import json
import sys
from pathlib import Path

import geopandas as gpd
import matplotlib

if "ipykernel" not in sys.modules:                 # 노트북이 아닌 일반 스크립트로 돌릴 때는 화면이 없으므로 그림을 파일로만 저장하는 모드로 바꿉니다 (노트북에서는 그림이 바로 보입니다)
    matplotlib.use("Agg")
import matplotlib.pyplot as plt
import networkx as nx                              # 그래프(점과 선) 계산 도구
import numpy as np
import pandas as pd
import rasterio                                    # 격자 지도(.tif)를 읽는 도구
from rasterio.mask import mask                     # 격자 지도를 도형(연구 지역)으로 잘라내는 함수
from scipy.spatial import cKDTree                  # 가장 가까운 점을 빠르게 찾는 자료구조(KD-트리)
from shapely.geometry import Point

# 저장소 맨 위 폴더: 스크립트로 돌리면 이 파일 위치 기준, 노트북이면 노트북 옆의 breaking-point 폴더(2주차 노트북이 결과를 쓴 곳과 같은 곳)
ROOT = Path(__file__).resolve().parents[1] if "__file__" in globals() else Path("breaking-point").resolve()
RAW, PROC = ROOT / "data/raw", ROOT / "data/processed"            # 원자료 폴더, 가공 결과 폴더
OUT_T, OUT_F = PROC / "week3_tables", ROOT / "docs/week3"         # 이번 주 결과 표 폴더, 그림 폴더
for p in (OUT_T, OUT_F, RAW / "week3"):
    p.mkdir(parents=True, exist_ok=True)                          # 폴더가 없으면 만들고, 있으면 그대로 둡니다
UTM = 32645                                                       # 미터 단위 좌표계(EPSG:32645): 거리·넓이 계산용
SPEED_KMH = {"road": 25.0, "track": 12.0, "trail": 4.0}   # 가정한 평균 속도(km/h). 2주차와 같고, 실제로 잰 값이 아닙니다
WALK_KMH = 4.0                                            # 마을·시설에서 지도의 가장 가까운 점까지 직선으로 걷는 속도(가정)
HEALTH_CLUSTER_M, SCHOOL_CLUSTER_M = 100, 60              # 이 거리보다 가까운 항목은 한 시설로 봅니다(같은 곳이 점과 건물 윤곽으로 두 번 올라온 경우)
THRESH_MIN = [30, 60, 120]                                # 보고하는 시간 기준(분)
print("working folder:", ROOT)

# %% [markdown]
# ## 0. Check the inputs and download the facility / population files
#
# The files from weeks 1-2 must already be in the working folder (run the week-2 notebook in the same folder first, or unpack `week3_inputs.zip`).
# The four facility/population files are downloaded if they are missing. The HOT layers are refreshed by their publisher from time to time, so a fresh
# download can differ slightly from the snapshot used in the report; the cell prints whether each file matches the report's snapshot.

# %%
# [한국어 설명]  0. 입력 확인과 내려받기: 1·2주차 결과 파일이 있는지 확인하고, 병원·학교·마을·인구 자료 4개를 (없으면) 내려받습니다.
#   내려받은 파일의 해시(sha256, 파일의 지문)를 보고서 때 파일과 비교해, 같은 파일인지 알려 줍니다(자료가 갱신되면 숫자가 조금 달라질 수 있기 때문).
import hashlib                                     # 파일 지문(sha256) 계산

import requests                                    # 인터넷에서 파일 내려받기

NEED = ["data/raw/boundary/corridor_boundary.geojson", "data/raw/boundary/corridor_municipalities.geojson", "data/processed/network_study_area.gpkg"]   # 앞 주차에서 만들어졌어야 하는 파일
missing = [n for n in NEED if not (ROOT / n).exists()]
if missing:                                        # 하나라도 없으면 이유를 알려 주고 멈춥니다
    raise RuntimeError("Missing input files from weeks 1-2: " + ", ".join(missing) + ". Run the week-2 notebook in this folder first, or unpack week3_inputs.zip here.")

HOT = "https://production-raw-data-api.s3.amazonaws.com/ISO3/NPL/_layers/osm/"   # HOT가 OSM에서 뽑아 공개하는 자료 주소
DATA = {   # 파일 이름 -> (내려받을 주소, 3주차 보고서 때 파일의 sha256 앞 16자리)
    "health_facilities.parquet": (HOT + "health_facilities.parquet", "814cca1fba279aa2"),
    "education_facilities.parquet": (HOT + "education_facilities.parquet", "d75c3fa5c85621e3"),
    "populated_places.parquet": (HOT + "populated_places.parquet", "7714161320044017"),
    "npl_pop_2025_cn_1km.tif": ("https://data.worldpop.org/GIS/Population/Global_2015_2030/R2025A/2025/NPL/v1/1km_ua/constrained/npl_pop_2025_CN_1km_R2025A_UA_v1.tif", "019f30cdefba1b0a"),
}
for name, (url, sha16) in DATA.items():
    dest = RAW / "week3" / name
    if not dest.exists():                          # 이미 있으면 다시 받지 않습니다
        print("downloading", name, "...")
        with requests.get(url, stream=True, timeout=300) as r:     # stream=True: 큰 파일을 한 번에 메모리에 올리지 않고 조각조각 받습니다
            r.raise_for_status()                   # 주소가 틀리거나 서버 오류면 여기서 오류를 냅니다
            with open(dest, "wb") as f:
                for chunk in r.iter_content(1 << 20):   # 1 MB(2의 20제곱 바이트)씩 받아 씁니다
                    f.write(chunk)
    h = hashlib.sha256(dest.read_bytes()).hexdigest()       # 파일 내용으로 지문 계산
    note = "" if sha16 is None else ("  (same file as in the report)" if h.startswith(sha16) else "  (DIFFERENT from the report's snapshot: numbers may differ slightly)")
    print(f"{name:32s} {dest.stat().st_size / 1e6:7.1f} MB  sha256 {h[:16]}{note}")

# %% [markdown]
# ## 1. Study area and network
#
# Loads the week-1 boundary and the week-2 network (edges, nodes, and the two bridges seen in satellite imagery). Variant A is the OSM network as downloaded;
# variant D adds the two bridges; variant Dj also joins small disconnected pieces within 250 m of the main piece (an assumption, not checked for rivers).

# %%
# [한국어 설명]  1. 연구 지역과 네트워크 읽기, 그리고 지도 3종(A, D, Dj)의 그래프 만들기.
#   그래프의 선 하나에는 "지나는 데 걸리는 시간(tmin, 분)"을 붙입니다. 최단 경로는 이 시간을 기준으로 찾습니다.
boundary = gpd.read_file(RAW / "boundary/corridor_boundary.geojson").to_crs(UTM)       # 1주차 연구 지역 경계(미터 좌표계로)
muni = gpd.read_file(RAW / "boundary/corridor_municipalities.geojson").to_crs(UTM)     # 4개 지자체
poly = boundary.geometry.union_all()                                                    # 경계를 하나의 도형으로
edges = gpd.read_file(PROC / "network_study_area.gpkg", layer="edges")                  # 2주차 길 조각(선)
nodes = gpd.read_file(PROC / "network_study_area.gpkg", layer="nodes").set_index("osmid")   # 2주차 점(교차로·길 끝), osmid로 찾을 수 있게
bridges = gpd.read_file(PROC / "network_study_area.gpkg", layer="inferred_bridges")     # 2주차에 위성사진으로 확인해 더한 다리 2개
node_xy = np.column_stack([nodes.geometry.x, nodes.geometry.y])    # 점들의 좌표 배열 (n행 2열)
node_ids = nodes.index.to_numpy()                                   # 점 번호(osmid) 배열
tree = cKDTree(node_xy)                                             # 점 좌표로 만든 KD-트리: "이 좌표에서 가장 가까운 점"을 빠르게 찾습니다


def snap(x, y):
    """좌표 (x, y)에서 지도의 가장 가까운 점(교차로·길 끝)을 찾아 (점 번호, 거리 m)를 돌려줍니다. 마을·시설을 네트워크에 '붙이는' 데 씁니다."""
    d, i = tree.query([x, y])
    return node_ids[i], float(d)


def tmin(length_m, hw, grp):
    """길 조각 하나를 지나는 시간(분) = 길이(km) ÷ 속도(km/h) × 60. 비포장 트랙(track)은 따로 12 km/h, 나머지는 도로/오솔길 구분(grp)으로 속도를 고릅니다."""
    v = SPEED_KMH["track"] if hw == "track" else SPEED_KMH[grp]
    return length_m / 1000 / v * 60


def build_graph(extra_bridges=None):
    """2주차 길 조각으로 networkx 그래프를 만듭니다(방향 없음). extra_bridges를 주면 그 다리들도 선으로 더합니다."""
    G = nx.Graph()
    for r in edges.itertuples():
        t = tmin(r.length_m, r.hw, r.grp)
        if G.has_edge(r.u, r.v) and G[r.u][r.v]["tmin"] <= t:       # 같은 두 점 사이에 이미 더 빠른 선이 있으면 이 조각은 버립니다
            continue
        G.add_edge(r.u, r.v, tmin=t, length=r.length_m, grp=r.grp)  # 선: 시간, 길이, 종류(road/trail)를 함께 저장
    if extra_bridges is not None:
        for b in extra_bridges.itertuples():
            (x0, y0), (x1, y1) = b.geometry.coords[0][:2], b.geometry.coords[-1][:2]   # 다리의 양 끝 좌표
            (na, da), (nb, db) = snap(x0, y0), snap(x1, y1)          # 각 끝에서 가장 가까운 점
            assert da < 1 and db < 1, f"bridge end not on a node: {b.name} {da:.1f} {db:.1f} m"   # 다리 끝이 점 위에 있어야 합니다(1 m 이내)
            G.add_edge(na, nb, tmin=tmin(b.length_m, "unclassified" if b.kind == "road" else "path", b.kind), length=b.length_m, grp=b.kind)   # 다리를 선으로 더함
    return G


JOIN_M = 250      # 민감도 지도 Dj: 주 덩어리에서 이 거리(m) 안에 있는 작은 조각은 '이어지지 않은 OSM 끝'이라고 가정하고 잇습니다(강을 건너는지는 확인하지 않음)


def join_fragments(G, max_m=JOIN_M):
    """Dj 만들기: 주 덩어리에서 max_m 안에 있는 작은 덩어리(섬)를 가장 가까운 두 점끼리 걸어서 잇습니다."""
    H = G.copy()
    comps = sorted(nx.connected_components(H), key=len, reverse=True)   # 서로 이어진 점 덩어리를 큰 것부터
    idx = {n: i for i, n in enumerate(node_ids)}                       # 점 번호 -> 배열 위치
    main = list(comps[0])                                              # 가장 큰 덩어리(주 덩어리)의 점들
    mt = cKDTree(node_xy[[idx[n] for n in main]])                      # 주 덩어리 점들만으로 만든 KD-트리
    n_join = 0
    for c in comps[1:]:                                                # 나머지 작은 덩어리마다
        c = list(c)
        d, j = mt.query(node_xy[[idx[n] for n in c]])                  # 이 덩어리의 각 점에서 주 덩어리의 가장 가까운 점까지 거리
        k = int(d.argmin())                                            # 그중 가장 가까운 쌍
        if d[k] <= max_m:                                              # 250 m 이내면 이어 줍니다
            H.add_edge(c[k], main[j[k]], tmin=float(d[k]) / 1000 / WALK_KMH * 60, length=float(d[k]), grp="joined")   # 걷는 속도로 계산한 시간의 선
            n_join += 1
    print(f"Dj: joined {n_join} of {len(comps) - 1} small pieces within {max_m} m of the main piece")
    return H


GRAPHS = {"A": build_graph(), "D": build_graph(bridges)}   # A: 다리 없이 / D: 다리 2개를 더해서
GRAPHS["Dj"] = join_fragments(GRAPHS["D"])                 # Dj: D에서 작은 조각을 이은 것
print({k: (g.number_of_nodes(), g.number_of_edges(), nx.number_connected_components(g)) for k, g in GRAPHS.items()})   # 지도별 (점 수, 선 수, 섬 수)

# %% [markdown]
# ## 2. Facilities
#
# Health: hospitals and clinics only (pharmacies and dentists are left out). Schools: school, college, kindergarten or building=school.
# The same place can appear twice (a point and a building outline), so features closer than 100 m (health) or 60 m (schools) are merged into one facility.
# Each facility is joined to its nearest mapped node of the network.

# %%
# [한국어 설명]  2. 시설: 병원·의원(약국·치과 제외)과 학교를 골라, 가까운 것끼리 하나로 합치고, 각각 가장 가까운 점에 붙입니다.


def load_in_polygon(name):
    """HOT 자료(.parquet)를 읽어 연구 지역 안에 있는 항목만 돌려줍니다. 항목의 중심점(pt)이 경계 안이면 안으로 칩니다."""
    g = gpd.read_parquet(RAW / f"week3/{name}.parquet").to_crs(UTM)
    g["pt"] = g.geometry.centroid                  # 점이든 건물 윤곽이든 중심점 하나로
    return g[g.pt.within(poly)].copy()


def cluster(g, radius):
    """radius(m)보다 가까운 항목끼리 이어지는 대로 한 묶음으로 만들어(단일 연결 군집), 묶음마다 한 행(구성원 중심점)을 돌려줍니다."""
    xy = np.column_stack([g.pt.x, g.pt.y])
    lab = np.arange(len(g))                        # 처음엔 항목마다 자기 번호. 가까운 쌍을 만나면 번호를 같게 맞춥니다
    for a, b in cKDTree(xy).query_pairs(radius):   # radius 안에 있는 모든 쌍
        lab[lab == lab[b]] = lab[a]                # b가 속한 묶음 전체를 a의 번호로 합칩니다
    rows = []
    for l in np.unique(lab):                       # 묶음마다
        m = g.iloc[np.where(lab == l)[0]]
        names = [n for n in m.name.dropna()]       # 이름이 있는 구성원의 이름 (없으면 None)
        rows.append({"name": names[0] if names else None, "n_features": len(m), "x": m.pt.x.mean(), "y": m.pt.y.mean(),
                     "tags": ",".join(sorted(set(m.amenity.dropna().astype(str)) | set(m.healthcare.dropna().astype(str)))) if "healthcare" in m else ",".join(sorted(set(m.amenity.dropna().astype(str)))),
                     "osm_ids": ",".join(map(str, m.id))})     # 구성원 OSM 번호를 남겨 둡니다(추적용)
    return pd.DataFrame(rows)


h = load_in_polygon("health_facilities")
h = h[h.amenity.isin(["hospital", "clinic"]) | h.healthcare.isin(["hospital", "clinic"])]          # 결정: 병원과 의원만 (약국, 치과 제외)
health = cluster(h, HEALTH_CLUSTER_M)              # 100 m 안은 한 시설로
s = load_in_polygon("education_facilities")
s = s[s.amenity.isin(["school", "college", "kindergarten"]) | (s.building == "school")]   # 학교·대학·유치원, 또는 건물 종류가 학교
school = cluster(s, SCHOOL_CLUSTER_M)              # 60 m 안은 한 시설로
for df, label in ((health, "health"), (school, "school")):
    df["kind"] = label
    sn = [snap(x, y) for x, y in zip(df.x, df.y)]  # 시설마다 가장 가까운 점과 그 거리
    df["node"], df["snap_m"] = [a for a, _ in sn], [b for _, b in sn]
    print(f"{label}: {len(df)} facilities (from {df.n_features.sum()} OSM features); nodes snap at median {df.snap_m.median():.0f} m, max {df.snap_m.max():.0f} m")
fac = pd.concat([health, school], ignore_index=True)    # 병원과 학교를 한 표로
fac_gdf = gpd.GeoDataFrame(fac, geometry=[Point(x, y) for x, y in zip(fac.x, fac.y)], crs=UTM)   # 지도 표로 바꿔 둡니다(나중에 그림·저장용)

# %% [markdown]
# ## 3. Settlements = WorldPop 1 km cells
#
# OpenStreetMap has few place names inside the study area and almost no population values, so the people are taken from the WorldPop grid (a **modelled estimate**, not a census).
# Every cell with people inside the study polygon is a 'settlement'; it is labelled with the nearest named OSM place (a label only) and joined to its nearest mapped node.

# %%
# [한국어 설명]  3. 마을 = WorldPop 1 km 격자 칸. OSM에는 연구 지역 안의 마을 이름이 적고 인구 값이 거의 없어서, 사람 수는 WorldPop(모델 추정값)을 씁니다.
#   인구가 0보다 큰 칸마다 하나의 '마을'로 보고, 가까운 OSM 지명을 이름표로만 붙이고, 가장 가까운 점에 붙입니다.
with rasterio.open(RAW / "week3/npl_pop_2025_cn_1km.tif") as r:
    poly_ll = boundary.to_crs(r.crs).geometry.union_all()                          # 격자 지도의 좌표계로 맞춘 연구 지역 경계
    arr, tf = mask(r, [poly_ll], crop=True, nodata=-1.0, all_touched=False)        # 경계로 격자를 잘라냄(밖은 -1). 칸의 중심이 경계 안인 칸만
    nodata_ok = arr[0] >= 0                                                        # 자료 없음(-1)이 아닌 칸
    rows, cols = np.where(nodata_ok & (arr[0] > 0))                                # 인구가 0보다 큰 칸의 행·열 번호
    xs, ys = rasterio.transform.xy(tf, rows, cols)                                 # 그 칸들의 중심 좌표
    cells = gpd.GeoDataFrame({"pop": arr[0][rows, cols]}, geometry=[Point(x, y) for x, y in zip(xs, ys)], crs=r.crs).to_crs(UTM)   # 칸 = (인구, 중심점)
cells = cells[cells.geometry.within(poly)].reset_index(drop=True)                  # 경계 안에 있는 칸만
cells["municipality"] = gpd.sjoin(cells, muni[["municipality", "geometry"]], how="left", predicate="within")["municipality"].values   # 칸이 속한 지자체
pl = gpd.read_parquet(RAW / "week3/populated_places.parquet").to_crs(UTM)         # OSM 지명 점
pl = pl[pl.name.notna() & pl.place.isin(["hamlet", "village", "town", "city", "isolated_dwelling"])].copy()   # 이름이 있는 마을·도시만
pl_xy = np.column_stack([pl.geometry.centroid.x, pl.geometry.centroid.y])
d_pl, i_pl = cKDTree(pl_xy).query(np.column_stack([cells.geometry.x, cells.geometry.y]))   # 칸마다 가장 가까운 지명
cells["nearest_place"], cells["place_dist_m"] = pl.name.values[i_pl], d_pl.round()  # 이름표(분석에는 쓰지 않음)와 그 거리
sn = [snap(p.x, p.y) for p in cells.geometry]                                       # 칸 중심에서 가장 가까운 점
cells["node"], cells["snap_m"] = [a for a, _ in sn], [b for _, b in sn]             # 붙은 점 번호와 직선 걷기 거리(m)
print(f"cells: {len(cells)} with population {cells['pop'].sum():.0f}; leg to nearest mapped node: median {cells.snap_m.median():.0f} m, "
      f">1 km: {(cells.snap_m > 1000).sum()} cells ({cells.loc[cells.snap_m > 1000, 'pop'].sum() / cells['pop'].sum():.1%} of people)")

# %% [markdown]
# ## 4. Baseline access (intact network)
#
# All facilities of one kind are connected to one virtual source, and a single shortest-time search gives every cell its time to the nearest facility.
# The walking legs (cell to node, facility to node) are added. Results are people-weighted: share within 30/60/120 min, median, and share with no path.

# %%
# [한국어 설명]  4. 기준선 접근성(끊기 전): 같은 종류의 시설을 모두 하나의 가상 출발점에 0분짜리(걷는 시간만 있는) 선으로 묶고,
#   최단 시간 탐색(Dijkstra)을 한 번만 하면 모든 칸의 "가장 가까운 시설까지 시간"이 나옵니다.
#   칸→점, 시설→점의 걷는 시간을 더하고, 사람 수로 가중해 30·60·120분 안 비율, 중앙값, 닿지 못하는 비율을 계산합니다.


def access_times(G, kind):
    """그래프 G에서 시설 종류(kind)별로 모든 마을 칸이 가장 가까운 시설까지 걸리는 시간(분)을 돌려줍니다. 닿지 못하면 inf(무한대)."""
    f = fac[fac.kind == kind]
    H = G.copy()
    for _, r in f.iterrows():                                           # 가상 출발점("SRC"): 각 시설이 자기 걷는 시간만큼의 선으로 연결됩니다
        H.add_edge("SRC", r.node, tmin=r.snap_m / 1000 / WALK_KMH * 60)
    dist = nx.single_source_dijkstra_path_length(H, "SRC", weight="tmin")   # "SRC"에서 모든 점까지의 최단 시간(분)
    t = np.array([dist.get(n, np.inf) + sm / 1000 / WALK_KMH * 60 for n, sm in zip(cells.node, cells.snap_m)])   # 칸의 시간 = 점까지 최단 시간(닿지 못하면 inf) + 칸에서 점까지 걷는 시간
    return t


for v, G in GRAPHS.items():                                            # 지도 3종 × 시설 2종마다 시간 열을 만듭니다 (예: t_health_D)
    for kind in ("health", "school"):
        cells[f"t_{kind}_{v}"] = access_times(G, kind)


def wstat(t, w):
    """시간 배열 t와 인구 w로 접근성 지표를 계산합니다: 30·60·120분 안 비율(%), 중앙값(분), 닿지 못하는 비율(%)."""
    ok = np.isfinite(t)                                                 # 닿을 수 있는 칸(inf가 아닌 칸)
    o = np.argsort(t[ok])                                               # 시간순 정렬 위치
    cw = np.cumsum(w[ok][o]) / w.sum()                                  # 가까운 칸부터 쌓은 누적 인구 비율
    med = t[ok][o][np.searchsorted(cw, 0.5)] if cw[-1] >= 0.5 else np.inf   # 누적이 처음 50%를 넘는 칸의 시간 = 중앙값 (절반이 못 닿으면 inf)
    out = {f"within_{m}_min_%": round(100 * w[ok & (t <= m)].sum() / w.sum(), 1) for m in THRESH_MIN}   # m분 이하인 칸의 인구 / 전체 인구
    out.update({"median_min": round(float(med), 1), "unreachable_%": round(100 * w[~ok].sum() / w.sum(), 1)})
    return out


rows = []
for v in GRAPHS:                                                        # 지도 × 시설 종류마다 전체 인구 기준 요약표 한 줄
    for kind in ("health", "school"):
        rows.append({"variant": v, "to": kind, **wstat(cells[f"t_{kind}_{v}"].to_numpy(), cells["pop"].to_numpy())})
summary = pd.DataFrame(rows)
print(summary.to_string(index=False))
by_muni = []
for name, g in cells.groupby("municipality"):                           # 지자체별로도 같은 계산 (전체 평균은 인구가 많은 Bidur가 좌우하므로)
    for v in GRAPHS:
        for kind in ("health", "school"):
            by_muni.append({"municipality": name, "pop": round(g["pop"].sum()), "variant": v, "to": kind,
                            **wstat(g[f"t_{kind}_{v}"].to_numpy(), g["pop"].to_numpy())})
by_muni = pd.DataFrame(by_muni)

# %% [markdown]
# ## 5. Save tables and layers

# %%
# [한국어 설명]  5. 결과 저장: 표(csv)와 지도 층(gpkg). 4·5주차 스크립트가 이 파일들을 입력으로 씁니다.
summary.to_csv(OUT_T / "baseline_access_summary.csv", index=False)                  # 전체 요약
by_muni.to_csv(OUT_T / "baseline_access_by_municipality.csv", index=False)         # 지자체별
fac.drop(columns=["x", "y"]).to_csv(OUT_T / "facilities.csv", index=False)         # 시설 목록
cells.drop(columns="geometry").to_csv(OUT_T / "settlement_cells.csv", index=False)  # 마을 칸 목록(좌표 도형 열은 빼고)
(OUT_T / "week3_summary.json").write_text(json.dumps({"cells": len(cells), "population": float(cells["pop"].sum()), "health_facilities": int((fac.kind == "health").sum()),
                                                       "schools": int((fac.kind == "school").sum()), "cells_leg_over_1km": int((cells.snap_m > 1000).sum())}, indent=2))   # 핵심 개수 요약
cells.to_file(PROC / "access_baseline.gpkg", layer="cells", driver="GPKG")          # 마을 칸 층
fac_gdf.to_file(PROC / "access_baseline.gpkg", layer="facilities", driver="GPKG")   # 시설 층

# %% [markdown]
# ## 6. Figures

# %%
# [한국어 설명]  6. 그림 3장: (1) 입력 자료 지도, (2) 가장 가까운 시설까지 걸리는 시간 지도, (3) 시간별 누적 접근 비율 곡선.
fig, ax = plt.subplots(figsize=(8, 9))
boundary.boundary.plot(ax=ax, color="#2a9d8f", lw=1.5)                                              # 연구 지역 경계
edges[edges.grp == "trail"].plot(ax=ax, color="#c3cdcf", lw=0.4)                                    # 오솔길(연한 회색)
edges[edges.grp == "road"].plot(ax=ax, color="#7f8c8d", lw=0.9)                                     # 도로(진한 회색)
cells.plot(ax=ax, markersize=cells["pop"] / 12, color="#e9a23b", alpha=0.6, edgecolor="none")      # 마을 칸: 점 크기 = 인구
fac_gdf[fac_gdf.kind == "health"].plot(ax=ax, marker="P", color="#c0392b", markersize=70, edgecolor="white", zorder=5, label="health facility")   # 병원: 빨간 십자
fac_gdf[fac_gdf.kind == "school"].plot(ax=ax, marker="s", color="#2c5aa0", markersize=22, edgecolor="white", zorder=4, label="school")           # 학교: 파란 네모
bridges.plot(ax=ax, color="#6a4c93", lw=3)                                                          # 위성사진으로 확인한 다리(보라)
ax.legend(loc="lower right"); ax.set_axis_off(); ax.set_title("Inputs: settlement cells (size = people), facilities, network")
fig.savefig(OUT_F / "fig1_inputs.png", dpi=130, bbox_inches="tight"); plt.close(fig)

fig, axs = plt.subplots(1, 2, figsize=(14, 8), constrained_layout=True)                              # 왼쪽 병원, 오른쪽 학교
for ax, kind in zip(axs, ("health", "school")):
    t = cells[f"t_{kind}_D"].to_numpy()                                                              # 지도 D의 시간(분)
    tc = np.where(np.isfinite(t), t, np.nan)                                                         # 닿지 못하는 칸(inf)은 색칠에서 뺍니다
    boundary.boundary.plot(ax=ax, color="#2a9d8f", lw=1.2)
    edges[edges.grp == "road"].plot(ax=ax, color="#d5dbdc", lw=0.6)
    sc = ax.scatter(cells.geometry.x, cells.geometry.y, c=np.clip(tc, 0, 480) / 60, s=cells["pop"] / 10 + 8, cmap="viridis_r", vmin=0, vmax=8)   # 색 = 시간(시간 단위, 8시간에서 자름)
    un = ~np.isfinite(t)
    if un.any():                                                                                     # 닿지 못하는 칸은 빨간 ×로 표시
        ax.scatter(cells.geometry.x[un], cells.geometry.y[un], marker="x", color="red", s=40, label="no path")
        ax.legend()
    ax.set_axis_off(); ax.set_title(f"Hours to nearest {kind} (network D, capped at 8 h)", fontsize=10)
    fig.colorbar(sc, ax=ax, shrink=0.6, label="hours")
fig.savefig(OUT_F / "fig2_access_time.png", dpi=130, bbox_inches="tight"); plt.close(fig)

fig, ax = plt.subplots(figsize=(7, 4.5))
for kind, c in (("health", "#c0392b"), ("school", "#2c5aa0")):
    for v, ls in (("A", "--"), ("D", "-"), ("Dj", ":")):                                             # 지도마다 선 모양을 다르게
        t, w = cells[f"t_{kind}_{v}"].to_numpy(), cells["pop"].to_numpy()
        xs_ = np.linspace(0, 480, 400)                                                               # 0~480분(8시간)을 400개 점으로
        ax.plot(xs_ / 60, [100 * w[t <= x].sum() / w.sum() for x in xs_], color=c, ls=ls, label=f"{kind} ({v})")   # x분 안에 닿는 사람의 비율
ax.set_xlabel("travel time to nearest facility (hours)"); ax.set_ylabel("% of people within reach"); ax.legend(); ax.grid(alpha=0.3)
fig.savefig(OUT_F / "fig3_access_cdf.png", dpi=130, bbox_inches="tight"); plt.close(fig)
print("done")

# %% [markdown]
# ## 7. Results
#
# The three figures are shown below (they are also saved in `docs/week3/`). The summary table is in `data/processed/week3_tables/baseline_access_summary.csv`.

# %%
# [한국어 설명]  7. 결과 보기: 노트북에서는 그림 3장과 요약표를 화면에 보여 주고, 노트북이 아니면(IPython이 없으면) 표만 글자로 출력합니다.
try:
    from IPython.display import Image, display
    for f in ("fig1_inputs.png", "fig2_access_time.png", "fig3_access_cdf.png"):
        display(Image(filename=str(OUT_F / f)))
    display(summary)
except ImportError:
    print(summary.to_string(index=False))
