# %% [markdown]
# # Week 6: data files for the static web page (`web/`)
#
# Writes small JSON files that `web/index.html` loads: study-area boundary, places (people cells and facilities), the pre-event (P) and post-event (Q) networks as lines, the flood extent,
# and for every network state and cutting method **one example draw** (the order in which the segments are cut, and for every step the travel time of every cell to the nearest hospital and school)
# together with the mean curve and 10-90% band of all draws (from `pre_event_curves_long.csv`, i.e. the numbers of the week-5b report).
#
# Needs the outputs of `04_actual_event.py` and `06_simulation_pre_event.py`. The example draw is the first draw of the same random number stream as in `06_simulation_pre_event.py`.

# %%
# [한국어 설명]  웹페이지(web/)가 읽는 자료 파일(JSON)을 미리 계산해 만듭니다. 웹페이지는 계산을 하지 않고 이 파일만 읽어 보여 줍니다.
#   만드는 것: 연구 지역 경계, 마을 칸·시설 위치, 홍수 이전(P)·이후(Q) 네트워크의 선, 홍수 범위, 2주차에 더한 다리 2개,
#             그리고 상태·끊는 방법마다 "끊는 순서 한 번의 예시"(각 단계에서 모든 마을 칸이 병원·학교까지 걸리는 시간)와 100번 평균 곡선.
#   먼저 04_actual_event.py와 06_simulation_pre_event.py를 실행해야 합니다.
import base64                                 # 바이트 배열을 글자(문자열)로 바꿔 JSON에 넣을 때 씁니다
import json
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
from scipy.sparse import csr_matrix           # 희소 행렬: 길 연결표를 효율적으로 담습니다
from scipy.sparse.csgraph import dijkstra     # 최단 경로(Dijkstra 알고리즘)
from shapely.geometry import Point, mapping

ROOT = Path(__file__).resolve().parents[1] if "__file__" in globals() else Path("breaking-point").resolve()   # 저장소 맨 위 폴더
RAW, PROC = ROOT / "data/raw", ROOT / "data/processed"
T5 = PROC / "week5_tables"                                # 5주차 결과 표 폴더
OUT = ROOT / "web_v2/data"                                # 웹페이지가 읽을 파일을 저장할 폴더
OUT.mkdir(parents=True, exist_ok=True)                    # 없으면 만듭니다
UTM = 32645                                               # 미터 단위 좌표계
SEED = 20261017                                           # 4주차·5b와 같은 난수 시작값 (예시로 보여 주는 끊는 순서가 5b의 첫 번째 반복과 같아집니다)
STEPS = np.round(np.arange(0, 100.01, 2.5), 1)            # 끊는 비율 0~100% (2.5% 간격 41단계)
STATES = ["P", "Q"]                                       # 홍수 이전, 홍수 이후
METHODS = ["random", "bridges_first", "cluster", "important_first", "river_first"]   # 끊는 방법 5가지 (강에 가까운 길부터: 9주차)
SIMPLIFY_M = 8                                            # 지도에 그릴 선을 단순화하는 허용 오차(미터). 클수록 파일이 작아지고 모양은 거칠어집니다


def r5(x):
    """좌표를 소수점 다섯째 자리(약 1 m)까지 반올림해 파일 크기를 줄입니다."""
    return round(float(x), 5)


Z = np.load(T5 / "network_states_arrays.npz", allow_pickle=False)   # 04번이 저장한 네트워크 배열
N_ALL = int(Z["N_ALL"])                                   # 점의 총 수 (가상 출발점 번호로도 씁니다)
cell_node, cell_leg, pop, muni = Z["cell_node"], Z["cell_leg"], Z["pop"], Z["muni"]   # 마을 칸: 붙은 점, 걷는 시간(분), 인구, 지자체
FB, FL = [Z["fb0"], Z["fb1"]], [Z["fl0"], Z["fl1"]]       # 시설(병원, 학교): 붙은 점, 걷는 시간
poly = gpd.read_file(RAW / "boundary/corridor_boundary.geojson").to_crs(UTM).geometry.union_all()   # 연구 지역 경계
cells = gpd.read_file(PROC / "access_baseline.gpkg", layer="cells")             # 마을 칸 (3주차 결과)
fac = gpd.read_file(PROC / "access_baseline.gpkg", layer="facilities")          # 병원·학교 (3주차 결과)
assert len(cells) == len(cell_node)                       # 칸 수가 배열과 같은지 확인 (다른 단계의 결과가 섞이지 않았는지)


def round_coords(o):
    """GeoJSON 좌표(겹겹이 중첩된 목록)를 모두 소수점 다섯째 자리로 반올림합니다. 환경마다 달라질 수 있는 아주 작은 오차(1e-14도)가 파일에 남지 않게 하고, 파일도 작아집니다."""
    if isinstance(o[0], (list, tuple)):
        return [round_coords(x) for x in o]
    return [r5(v) for v in o]


def feature_collection(geom):
    """다각형(Polygon·MultiPolygon) 하나를 반올림한 좌표의 GeoJSON FeatureCollection(사전)으로 바꿉니다."""
    m = mapping(geom)
    assert m["type"] in ("Polygon", "MultiPolygon"), m["type"]
    return {"type": "FeatureCollection", "features": [{"type": "Feature", "properties": {}, "geometry": {"type": m["type"], "coordinates": round_coords(m["coordinates"])}}]}


def to_ll(geoms):
    """미터 좌표계(UTM)의 도형들을 지도 웹페이지가 쓰는 경도·위도 좌표계(EPSG:4326)로 바꿉니다."""
    return gpd.GeoSeries(geoms, crs=UTM).to_crs(4326)


# %% [markdown]
# ## 1. Places, boundary, flood extent, the two bridges

# %%
# [한국어 설명]  1. 위치 자료: 마을 칸·시설, 연구 지역 경계, 홍수 범위, 2주차에 더한 다리 2개를 JSON으로 저장합니다.
ll = to_ll(cells.geometry)                                                     # 칸의 중심점을 경도·위도로
json.dump({"cells": [{"lon": r5(g.x), "lat": r5(g.y), "pop": round(float(p), 1), "muni": m} for g, p, m in zip(ll, cells["pop"], cells.municipality)],
           "facilities": [{"lon": r5(g.x), "lat": r5(g.y), "kind": k, "name": (n if isinstance(n, str) else "")} for g, k, n in zip(to_ll(fac.geometry), fac.kind, fac.name)]},
          open(OUT / "places.json", "w"), ensure_ascii=False, separators=(",", ":"))   # 칸: 위치·인구·지자체 / 시설: 위치·종류·이름(이름 없으면 빈 글자). 공백 없이 촘촘하게 저장
bnd = to_ll([poly.simplify(15)]).iloc[0]                                       # 경계를 15 m 허용 오차로 단순화해 경도·위도로
json.dump(feature_collection(bnd), open(OUT / "boundary.json", "w"), separators=(",", ":"))
# 홍수 범위: 연구 지역에서 3 km 안쪽만 잘라(파일을 작게) 20 m로 단순화합니다
flood = gpd.read_file(RAW / "week5/hot_flood_npl_flood_extent.geojson").to_crs(UTM).geometry.union_all().intersection(poly.buffer(3000)).simplify(20)
json.dump(feature_collection(to_ll([flood]).iloc[0]), open(OUT / "flood.json", "w"), separators=(",", ":"))
inferred = gpd.read_file(PROC / "network_study_area.gpkg", layer="inferred_bridges")   # 2주차에 위성사진으로 확인해 더한 다리 2개
json.dump([{"name": str(r.name), "lon": r5(g.centroid.x), "lat": r5(g.centroid.y)} for r, g in zip(inferred.itertuples(), to_ll(inferred.geometry))], open(OUT / "bridges.json", "w"), ensure_ascii=False, separators=(",", ":"))

# %% [markdown]
# ## 2. Network lines of P and Q (row i of the arrays = line i)

# %%
# [한국어 설명]  2. 네트워크의 선 모양: P와 Q의 길 조각을 지도에 그릴 좌표로 저장합니다. 배열의 i번째 조각 = 파일의 i번째 선입니다(웹페이지가 번호로 맞춥니다).
for s in STATES:
    g = gpd.read_file(T5 / "network_states_segments.gpkg", layer=s)             # 04번이 저장한 조각 모양 (상태별 층)
    assert len(g) == len(Z[f"{s}_a"]) and (g.row.to_numpy() == np.arange(len(g))).all()   # 조각 수와 순서가 배열과 같은지 확인
    lines = []
    for geom in to_ll(g.geometry.simplify(SIMPLIFY_M)):                         # 단순화한 뒤 경도·위도로
        parts = list(geom.geoms) if geom.geom_type == "MultiLineString" else [geom]   # 여러 토막이면 풀어서
        lines.append([c for part in parts for xy in part.coords for c in (r5(xy[0]), r5(xy[1]))])   # [경도, 위도, 경도, 위도, ...] 한 줄짜리 목록으로
    json.dump({"lines": lines, "trail": [int(k == "trail") for k in g.kind], "bridge": [int(b) for b in g.bridge], "restored": [int(b) for b in g.restored]},
              open(OUT / f"network_{s}.json", "w"), separators=(",", ":"))      # 선 좌표 + 조각마다 오솔길·다리·되살린 길 표시(0/1)

# %% [markdown]
# ## 3. One example draw per state and method: the cutting order and, for every step, the travel time of every cell

# %%
# [한국어 설명]  3. 시뮬레이션 예시 한 번: 끊는 순서와, 각 단계에서 모든 칸이 병원·학교까지 걸리는 시간.
#   Net, importance, 끊는 순서 만들기는 06_simulation_pre_event.py와 같은 방식입니다(거기에 자세한 설명이 있습니다).
class Net:
    """한 상태(P 또는 Q)의 네트워크: 선 배열과 최단 시간 계산 함수."""

    def __init__(self, s):
        self.a, self.b, self.t = Z[f"{s}_a"], Z[f"{s}_b"], np.maximum(Z[f"{s}_t"], 1e-9)   # 조각 양 끝의 점, 지나는 시간(분)
        self.bridge, self.mid, self.E = Z[f"{s}_bridge"], Z[f"{s}_mid"], len(self.a)       # 다리 여부, 중점, 조각 수

    def matrix(self, keep, k):
        """남긴 조각(keep)만으로 그래프를 만들고 시설 종류 k를 0분짜리 선으로 묶는 가상 출발점(N_ALL)을 더합니다."""
        src = np.full(len(FB[k]), N_ALL)
        r = np.concatenate([self.a[keep], src]); c = np.concatenate([self.b[keep], FB[k]]); w = np.concatenate([self.t[keep], np.maximum(FL[k], 1e-9)])
        return csr_matrix((np.concatenate([w, w]), (np.concatenate([r, c]), np.concatenate([c, r]))), shape=(N_ALL + 1, N_ALL + 1))   # 양방향 선

    def times(self, keep, k):
        """모든 마을 칸의 시간(분) = 가상 출발점에서 칸이 붙은 점까지 최단 시간 + 칸에서 점까지 걷는 시간."""
        return dijkstra(self.matrix(keep, k), directed=False, indices=N_ALL)[cell_node] + cell_leg

    def importance(self):
        """'많이 쓰는 길부터' 방법의 점수: 각 조각 아래(병원에서 먼 쪽)에 있는 사람 수."""
        dist, pred = dijkstra(self.matrix(np.ones(self.E, bool), 0), directed=False, indices=N_ALL, return_predecessors=True)   # 병원에서의 최단 경로 나무
        sub = np.zeros(N_ALL + 1)                                              # 점과 그 아래(먼 쪽)의 인구 합
        np.add.at(sub, cell_node, np.where(np.isfinite(dist[cell_node]), pop, 0.0))   # 각 점에 붙은 칸의 인구(닿지 못하면 0)
        load = {}
        for n in np.argsort(-np.where(np.isfinite(dist), dist, -1.0)):         # 병원에서 먼 점부터
            p = pred[n]                                                        # 최단 경로에서 바로 앞 점
            if not np.isfinite(dist[n]) or p < 0:
                continue
            sub[p] += sub[n]                                                   # 자식의 인구를 부모에게 더해 올림
            load[(min(n, p), max(n, p))] = sub[n]                              # 이 조각이 책임지는 인구
        return np.array([load.get((min(x, y), max(x, y)), 0.0) for x, y in zip(self.a, self.b)])


def first_order(net, method):
    """방법별 끊는 순서 한 개(5b의 첫 번째 반복과 같은 난수 흐름)."""
    rng = np.random.default_rng(SEED)
    if method == "important_first":
        return np.argsort(-(net.importance() + rng.random(net.E) * 1e-6))     # 점수가 큰 조각부터
    if method == "cluster":
        inside = np.array([poly.contains(Point(x, y)) for x, y in net.mid]); pts = net.mid[inside]   # 연구 지역 안 조각의 중점
        c = rng.integers(len(pts))                                             # 무작위 중심 하나
        return np.argsort(np.hypot(net.mid[:, 0] - pts[c][0], net.mid[:, 1] - pts[c][1]))   # 중심에서 가까운 조각부터
    p = rng.permutation(net.E)                                                 # 무작위로 섞은 순서
    return p if method == "random" else np.concatenate([p[net.bridge[p]], p[~net.bridge[p]]])   # "다리부터"는 다리를 앞으로


def pack_minutes(t):
    """시간(분)을 1바이트 정수로 줄여 파일 크기를 아낍니다: 올림한 분(최대 250), 닿지 못하면 255."""
    return np.where(np.isfinite(t), np.minimum(np.ceil(t), 250), 255).astype(np.uint8)       # 올림(ceil)을 쓰는 이유: 웹페이지의 "60분 이하" 판정이 정확하도록


curves = pd.read_csv(T5 / "pre_event_curves_long.csv")                         # 06번이 저장한 100번 반복의 평균·10%·90% 곡선
for s in STATES:
    net = Net(s)
    out = {"steps": STEPS.tolist(), "E": int(net.E), "methods": {}, "curves": {}}
    for m in METHODS:
        # (9주차) 지도의 예시 = 100번 중 중앙값 곡선에 가장 가까운 순서(06이 저장); 그 파일이 없으면 예전처럼 첫 번째 순서
        rep_f = T5 / "representative_orders.npz"
        order = np.load(rep_f)[f"{s}_{m}"] if rep_f.exists() else first_order(net, m)
        rank = np.empty(net.E, int); rank[order] = np.arange(net.E)            # rank[조각] = 끊기는 차례
        blocks = {"health": [], "school": []}
        for f in STEPS:
            keep = rank >= int(round(f / 100 * net.E))                         # f% 단계에서 남는 조각
            for k, kind in enumerate(("health", "school")):
                blocks[kind].append(pack_minutes(net.times(keep, k)))          # 이 단계의 모든 칸의 시간
        # 끊는 순서(rank)와 단계별 시간 묶음(바이트→글자)을 저장
        out["methods"][m] = {"rank": rank.tolist(), **{kind: base64.b64encode(np.concatenate(v).tobytes()).decode() for kind, v in blocks.items()}}
        out["curves"][m] = {}
        for kind in ("health", "school"):
            d = curves[(curves.state == s) & (curves.method == m) & (curves.kind == kind) & (curves.place == "all") & (curves.metric == "within_60")].sort_values("cut_percent")
            assert len(d) == len(STEPS)                                        # 41단계가 모두 있어야 함
            out["curves"][m][kind] = {"mean": [round(x, 2) for x in d["mean"]], "p10": [round(x, 2) for x in d.p10], "p90": [round(x, 2) for x in d.p90]}
        w = pop / pop.sum()                                                    # 칸별 인구 비율
        t0 = unpack = None                                                     # (쓰이지 않는 변수. 동작에는 영향 없음)
        print(s, m, "example draw done; uncut health within 60 min = %.1f%%" % (100 * w[(net.times(np.ones(net.E, bool), 0) <= 60)].sum()))   # 끊기 전 병원 60분 안 비율을 확인용으로 출력
    json.dump(out, open(OUT / f"sim_{s}.json", "w"), separators=(",", ":"))

# %% [markdown]
# ## 4. Numbers shown in the text of the page

# %%
# [한국어 설명]  4. 웹페이지 본문에 들어갈 숫자: 총 인구, 시설 수, 상태별 60분 접근 비율, 방법별 "절반이 되는 때".
sumr = pd.read_csv(T5 / "pre_event_collapse_summary.csv")
half = {f"{s}_{m}": float(sumr[(sumr.state == s) & (sumr.method == m) & (sumr.kind == "health") & (sumr.place == "all")]["cut_at_50%_of_baseline"].iloc[0]) for s in STATES for m in METHODS}   # 병원 접근이 절반이 되는 끊은 비율
states = pd.read_csv(T5 / "network_states.csv").set_index("state")
acc = pd.read_csv(T5 / "access_by_state.csv")                                   # 상태·시설·지자체별 접근 비율 (5주차)
MUNIS = ["Bidur", "Kalika", "Uttargaya", "Gosaikunda"]                         # 지자체 4곳
muni60 = {s: {m: round(float(acc[(acc.state == s) & (acc.kind == "health") & (acc.place == m) & (acc.metric == "within_60")].value.iloc[0]), 1) for m in MUNIS} for s in STATES}   # 병원 60분 안 비율(지자체별)
evr = pd.read_csv(T5 / "event_vs_random.csv").set_index("metric")               # 홍수와 같은 수의 무작위 끊김 비교 (5주차)
event = {k: {"Q": float(evr.loc[f"{k} within 60 min", "post_event_Q"]), "random_mean": float(evr.loc[f"{k} within 60 min", "same_number_random_mean"]),
             "p10": float(evr.loc[f"{k} within 60 min", "random_p10"]), "p90": float(evr.loc[f"{k} within 60 min", "random_p90"])} for k in ("health", "school")}
event["segments_cut"] = int(evr["segments_cut"].iloc[0]); event["share_of_P_%"] = float(evr["share_of_P_segments_%"].iloc[0])   # 홍수가 끊은 조각 수와 P에서의 비율
meta = {"people": int(pop.sum()), "cells": int(len(cells)), "hospitals": int((fac.kind == "health").sum()), "schools": int((fac.kind == "school").sum()),
        "health60": {s: float(states.loc[s, "health_60min_%"]) for s in STATES}, "school60": {s: float(states.loc[s, "school_60min_%"]) for s in STATES},
        "health_no_path": {s: float(states.loc[s, "health_no_path_%"]) for s in STATES},          # 어느 병원에도 닿지 못하는 사람 비율
        "muni_health60": muni60, "event": event,
        "bridge_share": {s: round(float(100 * Z[f"{s}_bridge"].mean()), 1) for s in STATES},       # 길 조각 중 다리의 비율(%)
        "half_health": half, "segments": {s: int(states.loc[s, "segments"]) for s in STATES}, "n_rep": 100}
json.dump(meta, open(OUT / "meta.json", "w"), ensure_ascii=False, indent=1)
print(meta)
print({p.name: round(p.stat().st_size / 1e3) for p in sorted(OUT.glob("*.json"))}, "kB")   # 만든 파일 크기(kB) 확인
