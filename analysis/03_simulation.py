# =====================================================================================================================
# 03_simulation.py  (4주차)  길 조각을 하나씩 끊어 가며 병원·학교 접근성이 어떻게 변하는지 봅니다
# =====================================================================================================================
# Week 4: cut road/trail/bridge segments step by step and follow how access to health facilities and schools falls (gradually, or at a threshold?).
# Inputs : data/processed/network_study_area.gpkg (week 2), data/processed/access_baseline.gpkg (week 3: cells and facilities),
#          data/raw/boundary/corridor_municipalities.geojson (week 1)
# Outputs: data/processed/week4_tables/*.csv|json, docs/week4/fig*.png
# Run from the repository root:  python analysis/03_simulation.py      (about 5-10 minutes with N_REP = 100)
#
# [한국어 요약]
#   무엇을 하나요: 2주차 네트워크의 길 조각을 0%, 2.5%, 5%, ... 100%까지 끊고, 단계마다 3주차와 같은 접근성(30·60·120분 안에 가장 가까운 병원·학교에
#     닿는 사람의 비율 등)을 다시 계산합니다. 질문은 "접근성이 서서히 줄어드는가, 어느 지점에서 한꺼번에 무너지는가"입니다.
#   무엇을 먼저 끊을지 네 가지 방법을 비교합니다: 무작위 / 다리부터 / 한 곳에 몰아서(홍수·산사태처럼) / 많이 쓰는 길부터.
#   지도 3종(A, D, Dj)에서 모두 돌립니다. 입력은 앞 주차 결과 파일이고, 출력은 week4_tables 표와 docs/week4 그림입니다.
#   실행 시간: 반복 100번이면 이 서버에서 약 1분(예전 추정은 5~10분이었으나 실제로는 더 짧았습니다).
# %% [markdown]
# # Breaking Point — Week 4: how does access fall when segments are cut?
#
# The network of week 2 is cut **step by step**: 0%, 2.5%, 5%, ... 100% of its segments (an edge of the simplified network = one stretch of road/trail or one bridge) are removed,
# and after every step the access of week 3 is computed again: the share of people who reach the nearest health facility / school within 30, 60 and 120 minutes,
# the share who reach one at all, and the median time of those who do. The question of the project: does access fall **gradually**, or does it **collapse** at some point?
#
# **Four ways of choosing what is cut** (all on the same network):
# * `random`: segments in random order (repeated N_REP times; mean and 10-90% band are shown)
# * `bridges_first`: all bridges first (random order), then the other segments at random
# * `cluster`: a disc around a random point grows and removes the segments nearest to it, like a flood or landslide (N_REP random centres)
# * `important_first`: the segments most people depend on first (people whose fastest route to the nearest health facility uses the segment)
#
# **Three network variants** (see week 3): A = OSM as downloaded, D = A + the two bridges seen in satellite imagery (reference), Dj = D with small disconnected pieces
# within 250 m of the main piece joined (an assumption that was not checked). Travel times use **assumed** speeds (road 25, track 12, trail 4 km/h) and a straight walking
# leg of 4 km/h between a place and its nearest mapped node; people are a WorldPop 2025 estimate (modelled, not a census).
#
# The cut fraction counts **segments**, not kilometres. The two bridges that are only in D and Dj are cut like any other segment.

# %%
# [한국어 설명]  설정 셀: 필요한 도구를 불러오고, 폴더 경로와 시뮬레이션 설정값을 정합니다.
import json
import sys
import time                                       # 걸린 시간 재기
from pathlib import Path

import geopandas as gpd
import matplotlib

if "ipykernel" not in sys.modules:                 # 노트북이 아닌 일반 스크립트로 돌릴 때는 화면이 없으므로 그림을 파일로만 저장하는 모드로 바꿉니다 (노트북에서는 그림이 바로 보입니다)
    matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy.sparse import csr_matrix                              # 희소 행렬: 길 연결표를 효율적으로 담습니다
from scipy.sparse.csgraph import connected_components, dijkstra  # 연결 성분(섬 세기)과 최단 경로(Dijkstra)
from scipy.spatial import cKDTree                                # 가까운 점 찾기용 KD-트리
from shapely.geometry import Point

# 저장소 맨 위 폴더: 스크립트로 돌리면 이 파일 위치 기준, 노트북이면 노트북 옆의 breaking-point 폴더(2·3주차 노트북이 결과를 쓴 곳과 같은 곳)
ROOT = Path(__file__).resolve().parents[1] if "__file__" in globals() else Path("breaking-point").resolve()
RAW, PROC = ROOT / "data/raw", ROOT / "data/processed"
OUT_T, OUT_F = PROC / "week4_tables", ROOT / "docs/week4"         # 이번 주 표 폴더, 그림 폴더
for p in (OUT_T, OUT_F):
    p.mkdir(parents=True, exist_ok=True)
UTM = 32645                                               # 미터 단위 좌표계
SPEED_KMH = {"road": 25.0, "track": 12.0, "trail": 4.0}   # 가정한 평균 속도(km/h). 2~3주차와 같고 실제로 잰 값이 아닙니다
WALK_KMH = 4.0                                            # 마을·시설에서 가장 가까운 점까지 직선으로 걷는 속도(가정)
JOIN_M = 250                                              # 지도 Dj: 주 덩어리에서 이 거리(m) 안의 작은 조각은 이어졌다고 가정(확인하지 않은 가정)
N_REP = 100                                               # 무작위 방법의 반복 횟수 (빨리 시험하려면 20 정도로 줄이세요)
SEED = 20261017                                           # 난수 시작값: 같으면 누가 돌려도 같은 끊는 순서가 나옵니다
STEPS = np.round(np.arange(0, 100.01, 2.5), 1)            # 끊는 비율(%): 0, 2.5, 5, ..., 100 (41단계)
THRESH = [30, 60, 120]                                    # 시간 기준(분)
HEADLINE = 60                                             # 요약하는 대표 곡선: 60분 안에 닿는 사람의 비율
VARIANTS = ["A", "D", "Dj"]                               # 지도 3종
METHODS = ["random", "bridges_first", "cluster", "important_first"]   # 끊는 방법 4가지
print("working folder:", ROOT, "| replicates:", N_REP, "| steps:", len(STEPS))

# %% [markdown]
# ## 0. Check the inputs
#
# The files of weeks 1-3 must be in the working folder (run the week-3 notebook in the same folder first, or unpack `week4_inputs.zip`).

# %%
# [한국어 설명]  0. 입력 확인과 읽기: 1~3주차 결과 파일이 있는지 확인하고 네트워크·마을 칸·시설을 읽습니다.
NEED = ["data/raw/boundary/corridor_boundary.geojson", "data/raw/boundary/corridor_municipalities.geojson", "data/processed/network_study_area.gpkg", "data/processed/access_baseline.gpkg",
        "data/processed/week3_tables/baseline_access_summary.csv"]
missing = [n for n in NEED if not (ROOT / n).exists()]
if missing:                                       # 없으면 무엇이 없는지 알려 주고 멈춥니다
    raise RuntimeError("Missing input files from weeks 1-3: " + ", ".join(missing) + ". Run the week-3 notebook in this folder first, or unpack week4_inputs.zip here.")

edges = gpd.read_file(PROC / "network_study_area.gpkg", layer="edges")                       # 길 조각(선)
nodes = gpd.read_file(PROC / "network_study_area.gpkg", layer="nodes").set_index("osmid")    # 점(교차로·길 끝)
bridges = gpd.read_file(PROC / "network_study_area.gpkg", layer="inferred_bridges")          # 위성사진으로 확인해 더한 다리 2개
cells = gpd.read_file(PROC / "access_baseline.gpkg", layer="cells")                          # 마을 칸 (3주차)
fac = gpd.read_file(PROC / "access_baseline.gpkg", layer="facilities")                       # 병원·학교 (3주차)
node_ids = nodes.index.to_numpy()                                    # 점 번호(osmid) 배열
node_xy = np.column_stack([nodes.geometry.x, nodes.geometry.y])      # 점 좌표 배열
idx_of = {n: i for i, n in enumerate(node_ids)}                      # 점 번호 -> 0부터 시작하는 배열 위치 (행렬 계산은 위치 번호로 합니다)
NN = len(node_ids)                                                   # 점의 수
print(f"network: {NN:,} nodes, {len(edges):,} edge records | cells: {len(cells)} ({cells['pop'].sum():,.0f} people) | facilities: {fac.kind.value_counts().to_dict()}")


# %% [markdown]
# ## 1. Build the three network variants as arrays
#
# For every variant: one row per segment (two end nodes, travel time, bridge flag, mid point). Parallel segments between the same two nodes are reduced to the faster one,
# as in week 3. Facilities of one kind are tied to one virtual source node, so that one shortest-time search gives every cell its time to the nearest facility.

# %%
# [한국어 설명]  1. 지도 3종을 "배열"로 만듭니다. 길 조각마다 한 행: 양 끝 점, 지나는 시간, 다리 여부, 중점.
#   배열로 만들어 두면 "조각 일부를 끊고 다시 계산"을 수만 번 빠르게 되풀이할 수 있습니다.
def tmin(length_m, hw, grp):
    """길 조각을 지나는 시간(분) = 길이(km) ÷ 속도(km/h) × 60. 트랙(track)은 12 km/h, 나머지는 도로·오솔길(grp)별 속도."""
    v = SPEED_KMH["track"] if hw == "track" else SPEED_KMH[grp]
    return length_m / 1000 / v * 60


def snap(x, y):
    """좌표 (x, y)에서 가장 가까운 점의 (배열 위치, 거리 m). 모든 점과의 거리를 계산해 가장 작은 것을 고르는 단순한 방법입니다."""
    d = np.hypot(node_xy[:, 0] - x, node_xy[:, 1] - y)
    return int(d.argmin()), float(d.min())


def edge_rows(with_bridges):
    """지도 A(with_bridges=False) 또는 D(True)의 길 조각 목록을 만듭니다. 같은 두 점 사이에 조각이 여럿이면 가장 빠른 것 하나만 남깁니다(3주차와 같음)."""
    best = {}
    for r in edges.itertuples():
        if r.u == r.v:                                         # 제자리로 돌아오는 고리는 길이 아니므로 건너뜁니다
            continue
        key = tuple(sorted((idx_of[r.u], idx_of[r.v])))        # 양 끝 점 쌍(순서 무관)을 키로
        t = tmin(r.length_m, r.hw, r.grp)
        if key in best and best[key]["t"] <= t:                # 이미 더 빠른 조각이 있으면 버림
            continue
        best[key] = {"a": key[0], "b": key[1], "t": t, "bridge": bool(r.is_bridge), "mid": r.geometry.interpolate(0.5, normalized=True)}   # 중점: 조각 선의 한가운데 좌표
    if with_bridges:                                           # 지도 D: 위성사진으로 확인한 다리 2개를 선으로 더합니다
        for b in bridges.itertuples():
            (x0, y0), (x1, y1) = b.geometry.coords[0][:2], b.geometry.coords[-1][:2]
            (na, da), (nb, db) = snap(x0, y0), snap(x1, y1)
            assert da < 1 and db < 1, f"bridge end not on a node: {b.name}"   # 다리 끝이 점 위에 있어야 합니다(1 m 이내)
            key = tuple(sorted((na, nb)))
            t = tmin(b.length_m, "unclassified" if b.kind == "road" else "path", b.kind)
            if key not in best or best[key]["t"] > t:
                best[key] = {"a": key[0], "b": key[1], "t": t, "bridge": True, "mid": b.geometry.interpolate(0.5, normalized=True)}
    return list(best.values())


def with_joins(rows):
    """Variant Dj: join every small disconnected piece within JOIN_M of the main piece (nearest pair of nodes)."""
    # (설명) 먼저 섬(연결 성분)을 센 뒤, 주 덩어리가 아닌 작은 섬마다 주 덩어리의 가장 가까운 점과 250 m 이내이면 걷는 속도의 선으로 잇습니다.
    a = np.array([r["a"] for r in rows]); b = np.array([r["b"] for r in rows])
    m = csr_matrix((np.ones(len(a)), (a, b)), shape=(NN, NN))     # 연결 여부만 담은 희소 행렬(시간은 필요 없음)
    _, lab = connected_components(m, directed=False)             # 점마다 섬 번호
    main = np.bincount(lab).argmax()                             # 점이 가장 많은 섬 = 주 덩어리
    main_idx = np.where(lab == main)[0]
    tree = cKDTree(node_xy[main_idx])                            # 주 덩어리 점들의 KD-트리
    out, n_join, n_small = list(rows), 0, 0
    for c in np.unique(lab):
        if c == main:
            continue
        n_small += 1                                             # 작은 섬 하나
        members = np.where(lab == c)[0]
        d, j = tree.query(node_xy[members])                      # 이 섬의 각 점에서 주 덩어리까지 가장 가까운 거리
        k = int(d.argmin())                                      # 가장 가까운 쌍
        if d[k] <= JOIN_M:
            u, v = int(members[k]), int(main_idx[j[k]])
            mid = gpd.GeoSeries(gpd.points_from_xy([(node_xy[u][0] + node_xy[v][0]) / 2], [(node_xy[u][1] + node_xy[v][1]) / 2]), crs=UTM).iloc[0]   # 이은 선의 중점
            out.append({"a": min(u, v), "b": max(u, v), "t": float(d[k]) / 1000 / WALK_KMH * 60, "bridge": False, "mid": mid})   # 걷는 시간의 선
            n_join += 1
    print(f"Dj: joined {n_join} of {n_small} small pieces within {JOIN_M} m of the main piece")
    return out


rows_D = edge_rows(True)
NET = {"A": edge_rows(False), "D": rows_D, "Dj": with_joins(rows_D)}   # 지도 3종의 길 조각 목록


class Net:
    """Arrays of one variant + the virtual sources of the two facility kinds."""
    # (설명) 한 지도의 길 조각을 배열로 담고, 병원용·학교용 "가상 출발점"을 붙이는 도구입니다.

    def __init__(self, rows):
        self.a = np.array([r["a"] for r in rows]); self.b = np.array([r["b"] for r in rows])        # 조각 양 끝 점(배열 위치)
        self.t = np.array([max(r["t"], 1e-9) for r in rows])                                        # 지나는 시간(분). 0은 선이 사라질 수 있어 아주 작은 양수로
        self.bridge = np.array([r["bridge"] for r in rows])                                         # 다리 여부(참/거짓)
        self.mid = np.array([[r["mid"].x, r["mid"].y] for r in rows])                               # 조각의 중점 좌표
        self.E = len(rows)                                                                          # 조각 수
        self.vb, self.vt = [], []                           # 시설 종류별로: 시설이 붙은 점과, 시설에서 그 점까지 걷는 시간
        for kind in ("health", "school"):
            best = {}
            for r in fac[fac.kind == kind].itertuples():
                n = idx_of[r.node]
                best[n] = min(best.get(n, 1e18), max(r.snap_m / 1000 / WALK_KMH * 60, 1e-9))        # 한 점에 시설이 여럿 붙으면 걷는 시간이 가장 짧은 것만
            self.vb.append(np.array(list(best.keys()))); self.vt.append(np.array(list(best.values())))

    def matrix(self, keep, k):
        """Graph of the kept segments plus ONE virtual source (node NN) tied to the facilities of kind k (0 = health, 1 = school)."""
        # (설명) keep=참인 조각만으로 그래프를 만들고, 시설 종류 k를 걷는 시간만큼의 선으로 묶는 가상 출발점(번호 NN)을 더합니다.
        r = np.concatenate([self.a[keep], np.full(len(self.vb[k]), NN)]); c = np.concatenate([self.b[keep], self.vb[k]]); w = np.concatenate([self.t[keep], self.vt[k]])
        return csr_matrix((np.concatenate([w, w]), (np.concatenate([r, c]), np.concatenate([c, r]))), shape=(NN + 1, NN + 1))   # 양방향 선이므로 (r→c), (c→r) 모두 넣습니다

    def dist(self, keep):
        """Row 0: shortest time from the nearest health facility to every node; row 1: from the nearest school (only the kept segments are used)."""
        return np.vstack([dijkstra(self.matrix(keep, k), directed=False, indices=NN) for k in range(2)])   # 가상 출발점에서 모든 점까지 최단 시간: 병원 한 번, 학교 한 번


NETS = {v: Net(NET[v]) for v in VARIANTS}
print({v: (n.E, int(n.bridge.sum())) for v, n in NETS.items()}, "= (segments, bridges)")

# %% [markdown]
# ## 2. Access metrics for a given network state
#
# Same definition as week 3: for every cell the time to the nearest facility of each kind (including the two walking legs), then people-weighted shares.
# The check at the end of this section compares the **uncut** result with the week-3 table.

# %%
# [한국어 설명]  2. 접근성 지표 계산: 3주차와 같은 정의입니다. 칸마다 가장 가까운 시설까지의 시간(걷는 구간 포함)을 구하고, 사람 수로 가중해 비율을 계산합니다.
cell_node = np.array([idx_of[n] for n in cells.node])               # 칸이 붙은 점의 배열 위치
cell_leg = cells.snap_m.to_numpy() / 1000 / WALK_KMH * 60           # 칸에서 그 점까지 걷는 시간(분)
pop = cells["pop"].to_numpy()                                        # 칸의 인구
muni = cells.municipality.to_numpy()                                 # 칸이 속한 지자체
GEOS = {"all": np.ones(len(cells), bool), **{m: muni == m for m in ("Bidur", "Kalika", "Uttargaya", "Gosaikunda")}}   # 지표를 낼 범위: 전체 + 지자체 4곳
METRICS = [f"within_{t}" for t in THRESH] + ["reachable", "median_min"]   # 30·60·120분 안 비율, 닿는 비율, 중앙값
KINDS = ["health", "school"]


def wmedian(t, w):
    """사람 수 가중 중앙값: 시간순으로 세웠을 때 누적 인구가 절반을 넘는 칸의 시간. 닿지 못하는 칸(inf)은 제외합니다."""
    ok = np.isfinite(t)
    if not ok.any() or w[ok].sum() == 0:
        return np.nan
    o = np.argsort(t[ok]); cw = np.cumsum(w[ok][o]) / w.sum()
    return float(t[ok][o][np.searchsorted(cw, 0.5)]) if cw[-1] >= 0.5 else np.nan


def metrics(d):
    """d: (2, NN+2) distances -> array [kind, geo, metric] in percent (median in minutes)."""
    out = np.full((2, len(GEOS), len(METRICS)), np.nan)
    for k in range(2):
        t = d[k][cell_node] + cell_leg                                   # 칸의 시간 = 점까지 최단 시간 + 걷는 시간
        for g, (name, mask) in enumerate(GEOS.items()):
            w, tt = pop[mask], t[mask]                                   # 이 범위의 인구와 시간
            tot = w.sum()
            for i, th in enumerate(THRESH):
                out[k, g, i] = 100 * w[tt <= th].sum() / tot             # th분 안에 닿는 사람의 비율(%)
            out[k, g, 3] = 100 * w[np.isfinite(tt)].sum() / tot          # 시간과 상관없이 닿는 사람의 비율(%)
            out[k, g, 4] = wmedian(tt, w)                                # 중앙값(분)
    return out


# 3주차 표와 비교(아무것도 끊지 않은 상태): 같지 않으면 코드나 입력이 달라진 것이므로 멈춥니다. 이 확인이 "이 코드가 3주차와 같은 계산"이라는 증거입니다.
w3 = pd.read_csv(PROC / "week3_tables/baseline_access_summary.csv")
for v in VARIANTS:
    m0 = metrics(NETS[v].dist(np.ones(NETS[v].E, bool)))
    for k, kind in enumerate(KINDS):
        ref = w3[(w3.variant == v) & (w3.to == kind)].iloc[0]
        got = [m0[k, 0, 0], m0[k, 0, 1], m0[k, 0, 2], 100 - m0[k, 0, 3]]
        want = [ref["within_30_min_%"], ref["within_60_min_%"], ref["within_120_min_%"], ref["unreachable_%"]]
        assert np.allclose(got, want, atol=0.11), (v, kind, got, want)   # 반올림 차이(0.1) 안에서 같아야 합니다
print("uncut network reproduces the week-3 table for A, D and Dj (health and school)")


# %% [markdown]
# ## 3. The four ways of cutting
#
# Every method gives an **order** in which the segments are removed; a step with x% removes the first round(x/100 * number of segments) segments of that order.
# `important_first` ranks a segment by the number of people whose fastest route to the nearest health facility runs over it (computed once, on the uncut network of the variant).

# %%
# [한국어 설명]  3. 끊는 방법 4가지. 방법마다 "끊는 순서(조각 번호의 나열)"를 만들고, x% 단계에서는 그 순서의 앞쪽 x%를 뺀 네트워크로 계산합니다.
def importance(net):
    """People-weighted load of every segment on the shortest-path tree from the health facilities (uncut network)."""
    # (설명) '많이 쓰는 길부터'의 점수: 병원에서 모든 마을로 가는 최단 경로를 모으면 나무가 되고, 각 조각 아래(병원에서 먼 쪽)에 있는 사람 수가 그 조각의 점수입니다.
    dist, pred = dijkstra(net.matrix(np.ones(net.E, bool), 0), directed=False, indices=NN, return_predecessors=True)   # pred = 최단 경로에서 바로 앞 점
    sub = np.zeros(NN + 1)                                   # people whose route runs through a node (itself + everything below it in the tree)
    np.add.at(sub, cell_node, np.where(np.isfinite(dist[cell_node]), pop, 0.0))                  # 각 점에 붙은 칸의 인구(닿지 못하면 0)
    edge_load = {}
    for n in np.argsort(-np.where(np.isfinite(dist), dist, -1.0)):   # farthest first: children are added to their parent before the parent is used
        p = pred[n]
        if not np.isfinite(dist[n]) or p < 0:                # 닿지 못하는 점, 출발점은 건너뜀
            continue
        sub[p] += sub[n]                                     # 자식의 인구를 부모에게 더해 올림
        edge_load[(min(n, p), max(n, p))] = sub[n]           # 이 조각이 책임지는 인구
    return np.array([edge_load.get((min(x, y), max(x, y)), 0.0) for x, y in zip(net.a, net.b)])


def order_random(net, rng):
    """무작위: 조각 번호를 아무렇게나 섞은 순서."""
    return rng.permutation(net.E)


def order_bridges_first(net, rng):
    """다리부터: 섞은 순서에서 다리를 앞으로 빼고, 나머지는 뒤에 이어 붙입니다."""
    p = rng.permutation(net.E)
    return np.concatenate([p[net.bridge[p]], p[~net.bridge[p]]])


def make_cluster_order(net, in_poly_mid):
    """한 곳에 몰아서: 무작위 중심점을 하나 고르고, 그 중심에서 가까운 조각부터 끊는 순서를 만드는 함수를 돌려줍니다(원이 커지듯 — 홍수·산사태 모양)."""
    def f(rng):
        c = in_poly_mid[rng.integers(len(in_poly_mid))]                    # 연구 지역 안의 조각 중점 가운데 무작위로 하나를 중심으로
        return np.argsort(np.hypot(net.mid[:, 0] - c[0], net.mid[:, 1] - c[1]))   # 중심까지 거리순
    return f


poly = gpd.read_file(RAW / "boundary/corridor_boundary.geojson").to_crs(UTM).geometry.union_all()   # 연구 지역 경계


def run(variant, method):
    """지도 variant를 method 방법으로 0~100% 끊어 가며 지표를 계산합니다. 반환: [반복, 단계, 시설종류, 범위, 지표] 배열."""
    net = NETS[variant]
    rng = np.random.default_rng(SEED)                                      # 시작값이 같으므로 누가 돌려도 같은 순서
    if method == "important_first":
        load = importance(net)
        jitter = rng.random(net.E) * 1e-6                                  # 점수가 같은 조각의 순서를 가르는 아주 작은 난수
        orders, reps = [np.argsort(-(load + jitter))], 1                   # 점수가 큰 조각부터. 순서가 하나뿐이라 1번만 계산
    elif method == "cluster":
        inside = np.array([poly.contains(Point(x, y)) for x, y in net.mid])   # 중점이 연구 지역 안에 있는 조각
        f = make_cluster_order(net, net.mid[inside]); orders, reps = [f(rng) for _ in range(N_REP)], N_REP
    else:
        fn = order_random if method == "random" else order_bridges_first
        orders, reps = [fn(net, rng) for _ in range(N_REP)], N_REP
    res = np.zeros((reps, len(STEPS), 2, len(GEOS), len(METRICS)))         # 결과를 담을 빈 배열
    for ri, order in enumerate(orders):
        rank = np.empty(net.E, int); rank[order] = np.arange(net.E)        # rank[조각] = 그 조각이 끊기는 차례
        for si, f in enumerate(STEPS):
            keep = rank >= int(round(f / 100 * net.E))                     # f% 단계: 끊는 차례가 앞쪽 f%인 조각을 빼고 남긴 것
            res[ri, si] = metrics(net.dist(keep))                          # 남은 조각만으로 최단 시간을 다시 구해 지표 계산
    return res


# %% [markdown]
# ## 4. Run all variants and methods
#
# Each combination is run for the 41 steps (and N_REP orders for the random methods). The result is stored in memory and written to `curves_long.csv`.

# %%
# [한국어 설명]  4. 지도 3종 × 방법 4가지를 모두 돌립니다. 이 서버에서 약 1분이 걸립니다(최단 경로 계산 약 7만 번).
t0 = time.time()
RESULTS = {}                                          # (지도, 방법) -> 결과 배열
for v in VARIANTS:
    for m in METHODS:
        RESULTS[(v, m)] = run(v, m)
        print(f"{v:3s} {m:16s} done  ({time.time() - t0:5.0f} s)")

# %% [markdown]
# ## 5. Tables
#
# * `curves_long.csv`: one row per variant, method, kind (health/school), place (all people or one municipality), cut fraction and metric: mean over replicates and the 10th/90th percentile.
# * `collapse_summary.csv`: for the headline curve (share within 60 min, everybody): at what cut fraction it has fallen to 90%, 75% and 50% of its uncut value, and how
#   concentrated the fall is (largest loss within any 10-percentage-point span, as a share of the uncut value, compared with the 10% that a perfectly even decline would lose).

# %%
# [한국어 설명]  5. 결과 표 저장: 반복 100번의 평균·10%·90% 값을 한 줄씩 길게 펼친 표(curves_long.csv)와, 대표 곡선이 기준값의 90·75·50%로 줄어드는 때(collapse_summary.csv).
long = []
for (v, m), res in RESULTS.items():
    mean, p10, p90 = res.mean(0), np.percentile(res, 10, axis=0), np.percentile(res, 90, axis=0)   # 반복 축(0번)에 대해 평균, 10번째, 90번째 백분위
    for si, f in enumerate(STEPS):
        for k, kind in enumerate(KINDS):
            for g, geo in enumerate(GEOS):
                for i, met in enumerate(METRICS):
                    long.append((v, m, kind, geo, f, met, mean[si, k, g, i], p10[si, k, g, i], p90[si, k, g, i]))
long = pd.DataFrame(long, columns=["variant", "method", "kind", "place", "cut_percent", "metric", "mean", "p10", "p90"])
long.to_csv(OUT_T / "curves_long.csv", index=False, float_format="%.3f")


def first_below(f, y, level):
    """곡선 y(끊은 비율 f에 대한 값)가 처음으로 level 이하가 되는 끊은 비율을, 두 단계 사이 직선 보간으로 구합니다. 끝까지 안 내려가면 NaN."""
    below = np.where(y <= level)[0]
    if len(below) == 0:
        return np.nan
    j = below[0]
    if j == 0:
        return float(f[0])
    return float(f[j - 1] + (y[j - 1] - level) / (y[j - 1] - y[j]) * (f[j] - f[j - 1]))


rows = []
SPAN = int(round(10 / (STEPS[1] - STEPS[0])))                       # 끊은 비율 10%포인트에 해당하는 단계 수(= 4단계)
for (v, m), res in RESULTS.items():
    mean = res.mean(0)
    for k, kind in enumerate(KINDS):
        for g, geo in enumerate(GEOS):
            y = mean[:, k, g, THRESH.index(HEADLINE)]               # 60분 안 비율의 평균 곡선
            b0 = y[0]                                               # 끊기 전 값(기준값)
            drops = (y[:-SPAN] - y[SPAN:]) / b0 * 100 if b0 > 0 else np.zeros(len(y) - SPAN)   # 10%포인트 구간마다 기준값의 몇 %를 잃었는가
            j = int(drops.argmax())                                 # 가장 많이 잃은 구간의 시작
            rows.append({"variant": v, "method": m, "kind": kind, "place": geo, "baseline_%": round(b0, 1),
                         "cut_at_90%_of_baseline": first_below(STEPS, y, 0.9 * b0), "cut_at_75%_of_baseline": first_below(STEPS, y, 0.75 * b0), "cut_at_50%_of_baseline": first_below(STEPS, y, 0.5 * b0),
                         "largest_10pt_loss_%_of_baseline": round(float(drops[j]), 1), "largest_loss_between_cut_%": f"{STEPS[j]:g}-{STEPS[j + SPAN]:g}",
                         "sharpness_vs_even_decline": round(float(drops[j]) / 10, 2)})   # 같은 폭의 직선 감소(10%)에 비해 몇 배 가파른가
summary = pd.DataFrame(rows).round(1)
summary.to_csv(OUT_T / "collapse_summary.csv", index=False)
pd.DataFrame(rows).round(2).to_csv(OUT_T / "collapse_summary_2dp.csv", index=False)   # 같은 표를 소수 둘째 자리까지 (수업 자료용). 위 표는 첫째 자리까지만 담습니다
(OUT_T / "simulation_settings.json").write_text(json.dumps({"seed": SEED, "n_rep": N_REP, "steps_percent": STEPS.tolist(), "segments": {v: NETS[v].E for v in VARIANTS},
                                                           "bridges": {v: int(NETS[v].bridge.sum()) for v in VARIANTS}, "headline": f"share within {HEADLINE} min", "methods": METHODS}, indent=2))   # 설정값을 남겨 같은 결과를 다시 만들 수 있게
print(summary[(summary.place == "all") & (summary.variant == "D")].to_string(index=False))

# %% [markdown]
# ### Do bridges matter more than other segments?
#
# Cut **all** bridges of a variant at once and compare with cutting the **same number of randomly chosen segments** (N_REP draws). If the bridge row is clearly worse than the
# random band, bridges are more important than an average segment; if it lies inside the band, they are not.

# %%
# [한국어 설명]  다리 시험: 다리를 모두 한꺼번에 끊은 결과를 같은 수의 무작위 조각을 끊은 결과(100번)와 비교합니다.
#   다리 값이 무작위 범위(10~90%) 안에 있으면 "다리가 평균적인 조각보다 특별히 중요하지 않다"고, 범위보다 아래면 "더 중요하다"고 읽습니다.
rng = np.random.default_rng(SEED + 1)                  # 이 시험 전용 난수 흐름(시작값 + 1)
brows = []
for v in VARIANTS:
    net = NETS[v]
    nb = int(net.bridge.sum())                           # 다리 개수
    m_b = metrics(net.dist(~net.bridge))                 # 다리만 끊은 결과 (다리가 아닌 조각만 남김)
    m_r = np.array([metrics(net.dist(np.isin(np.arange(net.E), rng.permutation(net.E)[nb:]))) for _ in range(N_REP)])   # 무작위로 nb개를 끊은 결과 100번 (섞은 순서의 nb번째 이후만 남김)
    m0 = metrics(net.dist(np.ones(net.E, bool)))         # 아무것도 안 끊은 결과
    for k, kind in enumerate(KINDS):
        for i, met in enumerate(METRICS[:4]):            # 30·60·120분 안 비율, 닿는 비율
            brows.append({"variant": v, "kind": kind, "metric": met, "n_bridges": nb, "uncut": round(m0[k, 0, i], 1), "all_bridges_cut": round(m_b[k, 0, i], 1),
                          "same_number_random_mean": round(m_r[:, k, 0, i].mean(), 1), "random_p10": round(np.percentile(m_r[:, k, 0, i], 10), 1), "random_p90": round(np.percentile(m_r[:, k, 0, i], 90), 1)})
bridge_test = pd.DataFrame(brows)
bridge_test.to_csv(OUT_T / "bridge_test.csv", index=False)
print(bridge_test[bridge_test.metric == f"within_{HEADLINE}"].to_string(index=False))

# %% [markdown]
# ## 6. Figures
#
# 1. `fig1_methods_D.png`: share of people within 60 min of the nearest health facility / school as a function of the share of segments cut, for the four ways of cutting (reference network D).
# 2. `fig2_municipalities_D.png`: the same curve for health facilities by municipality (random cuts, D).
# 3. `fig3_variants.png`: random cuts on A, D and Dj.

# %%
# [한국어 설명]  6. 그림 3장: (1) 네 가지 방법의 곡선, (2) 지자체별 곡선, (3) 지도 A·D·Dj 비교. 띠는 반복 100번의 10~90% 범위입니다.
COL = {"random": "#2a9d8f", "bridges_first": "#7b4bc6", "cluster": "#f4a261", "important_first": "#c0392b"}   # 방법별 색


def curve(v, m, k, g, met):
    """지도 v, 방법 m, 시설 k, 범위 g, 지표 met의 곡선: (평균, 10번째, 90번째 백분위) — 끊은 비율 41단계마다."""
    res = RESULTS[(v, m)][:, :, k, g, METRICS.index(met)]
    return res.mean(0), np.percentile(res, 10, axis=0), np.percentile(res, 90, axis=0)


fig, axs = plt.subplots(1, 2, figsize=(12.5, 4.8), sharey=True)                    # 왼쪽 병원, 오른쪽 학교
for k, (ax, kind) in enumerate(zip(axs, KINDS)):
    for m in METHODS:
        y, lo, hi = curve("D", m, k, 0, f"within_{HEADLINE}")
        ax.plot(STEPS, y, color=COL[m], lw=2.2, label=m)
        if m != "important_first":                                                  # '많이 쓰는 길부터'는 순서가 하나라 띠가 없습니다
            ax.fill_between(STEPS, lo, hi, color=COL[m], alpha=0.18)
    ax.set_title(f"nearest {kind}: people within {HEADLINE} min (network D)"); ax.set_xlabel("segments cut (%)"); ax.grid(alpha=0.3); ax.set_ylim(0, 100)
axs[0].set_ylabel("share of people (%)"); axs[0].legend(loc="upper right")
fig.tight_layout(); fig.savefig(OUT_F / "fig1_methods_D.png", dpi=140); plt.close(fig)

fig, ax = plt.subplots(figsize=(7.5, 4.8))
for name, c in zip(["all", "Bidur", "Kalika", "Uttargaya", "Gosaikunda"], ["#12343b", "#2a9d8f", "#7b4bc6", "#f4a261", "#c0392b"]):
    y, lo, hi = curve("D", "random", 0, list(GEOS).index(name), f"within_{HEADLINE}")
    ax.plot(STEPS, y, color=c, lw=2.2, label=name); ax.fill_between(STEPS, lo, hi, color=c, alpha=0.15)
ax.set_title(f"health facility within {HEADLINE} min, by municipality (random cuts, D)"); ax.set_xlabel("segments cut (%)"); ax.set_ylabel("share of people (%)"); ax.grid(alpha=0.3); ax.legend()
fig.tight_layout(); fig.savefig(OUT_F / "fig2_municipalities_D.png", dpi=140); plt.close(fig)

fig, axs = plt.subplots(1, 2, figsize=(12.5, 4.8), sharey=True)
for k, (ax, kind) in enumerate(zip(axs, KINDS)):
    for v, c, ls in (("A", "#c0392b", "--"), ("D", "#1e8c80", "-"), ("Dj", "#f4a261", ":")):   # 지도마다 색과 선 모양을 다르게
        y, lo, hi = curve(v, "random", k, 0, f"within_{HEADLINE}")
        ax.plot(STEPS, y, color=c, ls=ls, lw=2.4, label=f"{v}"); ax.fill_between(STEPS, lo, hi, color=c, alpha=0.12)
    ax.set_title(f"nearest {kind}: random cuts on A, D, Dj"); ax.set_xlabel("segments cut (%)"); ax.grid(alpha=0.3); ax.set_ylim(0, 100)
axs[0].set_ylabel(f"people within {HEADLINE} min (%)"); axs[0].legend()
fig.tight_layout(); fig.savefig(OUT_F / "fig3_variants.png", dpi=140); plt.close(fig)
print(f"done in {time.time() - t0:.0f} s")

# %% [markdown]
# ## 7. Results
#
# The figures are shown below (they are also saved in `docs/week4/`); the tables are in `data/processed/week4_tables/`.

# %%
# [한국어 설명]  7. 결과 보기: 노트북이면 그림 3장과 병원 요약표를 화면에 보여 주고, 아니면 표만 글자로 출력합니다.
try:
    from IPython.display import Image, display
    for f in ("fig1_methods_D.png", "fig2_municipalities_D.png", "fig3_variants.png"):
        display(Image(filename=str(OUT_F / f)))
    display(summary[(summary.place == "all") & (summary.kind == "health")])
except ImportError:
    print(summary[(summary.place == "all") & (summary.kind == "health")].to_string(index=False))
