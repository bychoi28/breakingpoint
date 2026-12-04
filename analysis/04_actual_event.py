# =====================================================================================================================
# 04_actual_event.py  (5주차)  실제로 일어난 2026년 8월 홍수의 피해 기록을 우리 네트워크와 맞춰 봅니다
# =====================================================================================================================
# Week 5: the actual event. The Bhote Koshi / Trishuli flood of 27 August 2026 (HOT / HDX layers) compared with the network, the satellite-checked bridges and the simulation.
# Inputs : data/processed/network_study_area.gpkg (week 2), data/processed/access_baseline.gpkg and week3_tables (week 3), data/raw/boundary/*.geojson (week 1),
#          data/raw/week5/{hot_flood_npl_destroyed_features_osm,hot_flood_npl_bridge_damage,hot_flood_npl_flood_extent}.geojson (HDX dataset hot_flood_npl)
# Outputs: data/processed/week5_tables/*.csv|json, docs/week5/fig*.png
# Run from the repository root:  python analysis/04_actual_event.py      (about 1 minute)
#
# [한국어 요약]
#   네 가지 질문에 답합니다.
#     1) 2주차에 위성사진으로 확인해 더한 두 다리(Betrawati, Syafru)는 홍수 자료의 "파괴됨" 기록과 겹치는가?
#     2) 현장 평가의 다리들은 우리 네트워크의 어느 길 조각에 해당하는가?
#     3) 홍수 이전의 네트워크(P)와 이후의 네트워크(Q)는 어떤 모습인가? (우리가 쓴 OSM은 홍수 6주 뒤의 모습이라 파괴된 길이 이미 빠져 있을 수 있음)
#     4) P에서 Q로 가며 접근성을 얼마나 잃었고, 같은 수의 무작위 끊김보다 심한가?
#   네트워크 4상태: A(OSM 그대로), D(A + 다리 2개), P(홍수 이전 = A에 파괴 기록을 되살림), Q(홍수 이후 = A에서 떠내려간 다리를 뺌).
#   주의: 실제로 길을 잃은 사람 수나 관측한 이동 시간은 없습니다. 이것은 모델에 실제 피해 기록을 넣어 본 것이며 검증이 아닙니다.
#   입력: 1~3주차 결과 파일 + HDX 홍수 자료 3개(없으면 내려받음). 출력: week5_tables 표, docs/week5 그림, 그리고 5b·웹용 배열 파일.
# %% [markdown]
# # Breaking Point — Week 5: the actual flood of 27 August 2026
#
# HOT published layers for the 2026 Bhote Koshi / Trishuli flood on HDX (dataset `hot_flood_npl`): the observed flood extent, a **bridge damage assessment** (58 road bridges,
# reported from the ground by volunteers: washed out / damaged / intact) and a layer with every OpenStreetMap feature that has been recorded as **destroyed or damaged**
# (3,831 features, among them 331 roads and bridges near our study area).
#
# This notebook asks four questions:
# 1. **Do the two bridges that we added in week 2 (seen in satellite imagery, missing in OSM) appear in these layers?** If a bridge is missing from OSM *because it was destroyed*,
#    our reference network D is not a "pre-event" network.
# 2. **Where are the assessed bridges relative to our network?** (how many are in it, what is their condition)
# 3. **What does the network look like before the event?** The OpenStreetMap snapshot of 2026-10-07 was taken six weeks *after* the flood, so destroyed roads and bridges may already be
#    gone from it. We restore the destroyed roads and bridges (where they can be tied to the network) to get a **pre-event network P**, and remove the washed-out bridges that are still in OSM
#    to get a **post-event network Q**.
# 4. **How much access is lost between P and Q, and is that more than the same number of random cuts?** (compare with week 4)
#
# What this is **not**: there are no observed travel times or counts of people who lost access, so nothing here is validated against reality. The access numbers are the model's, with the
# assumed speeds of weeks 3-4. The flood layers are volunteer work in progress and change from day to day; the files used here are a snapshot of the date printed in section 0.

# %%
# [한국어 설명]  설정 셀: 도구를 불러오고, 폴더 경로와 매칭·복원에 쓰는 기준값(거리 등)을 정합니다.
import hashlib                                     # 내려받은 파일의 지문(sha256) 계산
import json
import os
import sys
from pathlib import Path

import geopandas as gpd
import matplotlib

if "ipykernel" not in sys.modules:                 # 노트북이 아닌 일반 스크립트로 돌릴 때는 화면이 없으므로 그림을 파일로만 저장하는 모드로 바꿉니다 (노트북에서는 그림이 바로 보입니다)
    matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import requests                                    # 홍수 자료 내려받기
from scipy.sparse import csr_matrix                # 희소 행렬(대부분이 0인 큰 표)
from scipy.sparse.csgraph import connected_components, dijkstra   # 섬 세기, 최단 경로
from scipy.spatial import cKDTree                  # 가까운 점 찾기용 KD-트리
from shapely.geometry import MultiLineString, Point
from shapely.ops import linemerge, substring, unary_union   # 선 이어 붙이기, 선의 일부 자르기, 도형 합치기

# 저장소 맨 위 폴더: 스크립트로 돌리면 이 파일 위치 기준, 노트북이면 노트북 옆의 breaking-point 폴더(앞 주차 노트북이 결과를 쓴 곳과 같은 곳)
ROOT = Path(__file__).resolve().parents[1] if "__file__" in globals() else Path("breaking-point").resolve()
RAW, PROC = ROOT / "data/raw", ROOT / "data/processed"
OUT_T, OUT_F = PROC / "week5_tables", ROOT / "docs/week5"        # 이번 주 표 폴더, 그림 폴더
for p in (OUT_T, OUT_F, RAW / "week5"):
    p.mkdir(parents=True, exist_ok=True)
UTM = 32645                                               # 미터 단위 좌표계
SPEED_KMH = {"road": 25.0, "track": 12.0, "trail": 4.0}   # 가정한 평균 속도(km/h). 2~4주차와 같고 실제로 잰 값이 아닙니다
WALK_KMH = 4.0                                            # 마을·시설에서 가장 가까운 점까지 직선으로 걷는 속도(가정)
SNAP_M = 30                                               # 파괴된 길의 끝이 네트워크의 점·길과 이 거리(m)보다 가까우면 거기에 이어 붙입니다
MATCH_BRIDGE_M = 100                                      # 현장 평가의 다리를 이 거리(m) 안의 네트워크 '다리 조각'에 맞춥니다 ...
MATCH_ROAD_M = 30                                         # ... 없으면 이 거리(m) 안의 '도로 조각'(길이 500 m 이하)에 맞춥니다
OVERLAP_M, OVERLAP_FRAC = 5, 0.8                          # 파괴된 길이 기존 네트워크에서 5 m 안에 80% 이상 겹치면 "이미 있는 길"이라 다시 더하지 않습니다
N_REP = 200                                               # '같은 수의 무작위 끊김'과 비교할 때 무작위로 뽑는 횟수
SEED = 20261022                                           # 난수 시작값(같으면 같은 결과)
THRESH = [30, 60, 120]                                    # 시간 기준(분)
# Week 9 (default): the network of weeks 2-3 is built from the OSM state of 2026-08-25 (13_pre_flood_snapshot.py), i.e. it IS the pre-flood network.
# Then P = D and Q = P minus the segments of ways that HOT recorded as destroyed (matched by OSM way id, else by geometry) and minus the washed-out bridges, as below.
# (한국어: 9주차 스위치. BP_PREFLOOD=osm 이면 네트워크가 홍수 전날 OSM으로 만든 것이므로 되살리기 없이 P = D, Q = P − 파괴 기록(길 번호, 없으면 겹침) − 떠내려간 다리.)
PREFLOOD_OSM = os.environ.get("BP_PREFLOOD", "osm") == "osm"   # default since week 9; BP_PREFLOOD=restore gives the week-5 construction (network of 2026-10-07 + restored ways)
HIT_OVERLAP_M, HIT_OVERLAP_FRAC = 10, 0.5                 # (9주차) 길 번호가 안 맞을 때: 조각의 50% 이상이 파괴 기록에서 10 m 안이면 파괴된 조각으로 봅니다
HEADLINE = 60                                             # 대표 지표: 60분 안에 닿는 사람의 비율
print("working folder:", ROOT)

# %% [markdown]
# ## 0. Check the inputs and download the flood layers
#
# The files of weeks 1-3 must be in the working folder. The three flood layers are downloaded from HDX if missing; HOT rebuilds them from OpenStreetMap and field reports, so a new download
# can differ from the snapshot used for the report (the cell prints whether each file is the same as that snapshot).

# %%
# [한국어 설명]  0. 입력 확인과 내려받기: 1~3주차 결과가 있는지 보고, 홍수 자료 3개(파괴된 지형지물, 다리 피해 평가, 홍수 범위)를 없으면 내려받습니다.
#   자원봉사자가 계속 고치는 자료라 날마다 바뀌므로, 보고서 때 파일과 같은지(지문 비교)를 출력해 알려 줍니다.
NEED = ["data/raw/boundary/corridor_boundary.geojson", "data/processed/network_study_area.gpkg", "data/processed/access_baseline.gpkg", "data/processed/week3_tables/baseline_access_summary.csv"]
missing = [n for n in NEED if not (ROOT / n).exists()]
if missing:
    raise RuntimeError("Missing input files from weeks 1-3: " + ", ".join(missing) + ". Run the week-3 notebook in this folder first, or unpack week5_inputs.zip here.")

S3 = "https://production-raw-data-api.s3.amazonaws.com/ISO3/"      # HOT 자료가 올라 있는 저장소 주소
DATA = {   # 파일 이름 -> (내려받을 주소, 2026-10-22에 받은 보고서 때 파일의 sha256 앞 16자리)
    "hot_flood_npl_destroyed_features_osm.geojson": (S3 + "NPL_FLOOD/destroyed_features/hot_flood_npl_destroyed_features_osm.geojson", "0133c7210fa51d61"),
    "hot_flood_npl_bridge_damage.geojson": (S3 + "NPL/combined/hot_flood_npl_bridge_damage.geojson", "a1331735bd0016f4"),
    "hot_flood_npl_flood_extent.geojson": (S3 + "NPL/combined/hot_flood_npl_flood_extent.geojson", "e939c0c1502d7cfb"),
}
for name, (url, sha16) in DATA.items():
    dest = RAW / "week5" / name
    if not dest.exists():                                          # 이미 있으면 다시 받지 않습니다
        print("downloading", name, "...")
        with requests.get(url, timeout=300) as r:
            r.raise_for_status()                                   # 주소 오류·서버 오류면 여기서 멈춥니다
            dest.write_bytes(r.content)
    h = hashlib.sha256(dest.read_bytes()).hexdigest()              # 파일 지문
    print(f"{name:48s} {dest.stat().st_size / 1e6:6.2f} MB  sha256 {h[:16]}  " + ("(same file as in the report)" if h.startswith(sha16) else "(DIFFERENT from the report's snapshot: numbers may differ)"))

# %% [markdown]
# ## 1. Load the network (weeks 2-3) and the flood layers
#
# The network is the saved week-2 network (study polygon + 1 km). Segments are the edges of the simplified network, as in weeks 3-4.

# %%
# [한국어 설명]  1. 자료 읽기: 연구 지역 경계, 2주차 네트워크, 3주차 마을 칸·시설, 그리고 홍수 자료 3개.
poly = gpd.read_file(RAW / "boundary/corridor_boundary.geojson").to_crs(UTM).geometry.union_all()   # 연구 지역 경계(하나의 도형)
poly1k = poly.buffer(1000)                                         # 경계에서 1 km 바깥까지 넓힌 영역(네트워크 저장 범위와 같음)
edges = gpd.read_file(PROC / "network_study_area.gpkg", layer="edges")                  # 길 조각(선)
nodes = gpd.read_file(PROC / "network_study_area.gpkg", layer="nodes").set_index("osmid")   # 점(교차로·길 끝)
inferred = gpd.read_file(PROC / "network_study_area.gpkg", layer="inferred_bridges")    # 2주차에 더한 다리 2개
cells = gpd.read_file(PROC / "access_baseline.gpkg", layer="cells")                     # 마을 칸 (3주차)
fac = gpd.read_file(PROC / "access_baseline.gpkg", layer="facilities")                  # 병원·학교 (3주차)
node_ids = nodes.index.to_numpy()                                  # 점 번호 배열
node_xy = np.column_stack([nodes.geometry.x, nodes.geometry.y])    # 점 좌표 배열
idx_of = {n: i for i, n in enumerate(node_ids)}                    # 점 번호 -> 배열 위치
NN = len(node_ids)                                                 # 점의 수
node_tree = cKDTree(node_xy)                                       # 점 좌표 KD-트리: 가장 가까운 점을 빠르게 찾습니다

destroyed = gpd.read_file(RAW / "week5/hot_flood_npl_destroyed_features_osm.geojson").to_crs(UTM)   # OSM에서 "파괴·손상"으로 기록된 지형지물
assess = gpd.read_file(RAW / "week5/hot_flood_npl_bridge_damage.geojson").to_crs(UTM)               # 현장 다리 피해 평가(떠내려감·손상·멀쩡함)
flood = gpd.read_file(RAW / "week5/hot_flood_npl_flood_extent.geojson").to_crs(UTM).geometry.union_all()   # 관측 홍수 범위
print(f"flood extent: {flood.area / 1e6:.1f} km2, of which {flood.intersection(poly).area / 1e6:.1f} km2 inside the study polygon")
print(f"assessment: {len(assess)} bridges {assess.status.value_counts().to_dict()}; inside the study polygon: {int(assess.geometry.within(poly).sum())}")
print(f"destroyed/damaged OSM features: {len(destroyed):,} ({destroyed.status.value_counts().to_dict()}); in the polygon: {int(destroyed.geometry.intersects(poly).sum()):,}")

# %% [markdown]
# ## 2. Question 1 — the two bridges added in week 2
#
# For each of the two bridges (Betrawati road bridge, Syafru footbridge) the table lists the nearest **destroyed** OSM road/bridge feature, how many such features lie within 300 m,
# and the nearest bridge of the field assessment with its condition. A bridge that is missing from OSM *and* sits exactly where a destroyed bridge/road is recorded was probably not "never mapped":
# it was destroyed (and then removed or re-tagged in OSM) while the satellite tile we looked at in week 2 had an older date.

# %%
# [한국어 설명]  2. 질문 1: 2주차에 더한 다리 2개 옆에 "파괴됨" 기록이 있는지 거리로 확인합니다(가장 가까운 파괴 기록, 300 m 안의 개수, 다리 선 위의 파괴된 다리, 현장 평가).
dr = destroyed[destroyed.feature_type.isin(["road", "bridge"])]      # 파괴 기록 중 도로·다리만
rows = []
for r in inferred.itertuples():
    mid = r.geometry.interpolate(0.5, normalized=True)               # 다리 선의 한가운데 점
    d = dr.geometry.distance(mid)                                    # 이 점에서 모든 파괴 기록까지의 거리
    j = d.idxmin()                                                   # 가장 가까운 파괴 기록
    ad = assess.geometry.distance(mid)                               # 현장 평가 다리까지의 거리
    k = ad.idxmin()
    e0, e1 = Point(r.geometry.coords[0][:2]), Point(r.geometry.coords[-1][:2])                           # 다리 양 끝점
    db = dr[(dr.feature_type == "bridge") & (dr.geometry.distance(r.geometry) <= 5)]                       # destroyed OSM bridges lying on the bridge line (다리 선 5 m 안의 파괴된 OSM 다리)
    same = dr[(dr.geometry.distance(e0) <= 10) & (dr.geometry.distance(e1) <= 10) & (dr.feature_type == "bridge")]   # a destroyed bridge that touches both ends of it (양 끝 10 m 안에 모두 닿는 파괴된 다리)
    rows.append({"bridge": r.name, "nearest_destroyed_osm_feature": f"{dr.loc[j, 'feature_type']} ({dr.loc[j, 'destroyed_highway']})", "distance_m": round(float(d.min())),
                 "destroyed_roads_bridges_within_300m": int((d <= 300).sum()),
                 "destroyed_osm_bridges_on_the_bridge_line": f"{len(db)} ({', '.join(str(round(x)) + ' m' for x in db.geometry.length)})" if len(db) else "0",
                 "destroyed_osm_bridge_touching_both_ends": f"yes ({round(same.geometry.length.iloc[0])} m long)" if len(same) else "no",
                 "nearest_assessed_bridge": assess.loc[k, "name"], "assessed_distance_m": round(float(ad.min())),
                 "assessed_status": assess.loc[k, "status"], "assessed_length_m": assess.loc[k, "length_m"]})
evidence = pd.DataFrame(rows)
evidence.to_csv(OUT_T / "bridge_evidence.csv", index=False)
print(evidence.to_string(index=False))

# %% [markdown]
# ## 3. Question 2 — assessed bridges and the network
#
# Every assessed bridge is matched to the network: first to a **bridge segment** within MATCH_BRIDGE_M, otherwise to the nearest **road segment** (at most 500 m long) within MATCH_ROAD_M.
# "none" means the bridge is not in our network: it may be a Bailey/hydropower bridge that OSM never had, or it has already been removed from OSM after the flood.
# Only bridges inside the study polygon are used.

# %%
# [한국어 설명]  3. 질문 2: 현장 평가의 다리 각각을 우리 네트워크의 길 조각에 맞춥니다. 먼저 100 m 안의 '다리 조각', 없으면 30 m 안의 '도로 조각'(길이 500 m 이하).
#   맞지 않는 다리("none")는 OSM에 처음부터 없었거나(Bailey 다리, 수력발전소 다리 등) 홍수 뒤 이미 지워진 것일 수 있습니다.
edge_is_bridge = edges.is_bridge.astype(bool).to_numpy()           # 길 조각마다 다리 여부
edge_tree_geoms = edges.geometry                                     # (쓰이지 않는 변수. 동작에는 영향 없음)


def match_bridge(pt):
    """평가 다리의 위치 pt를 네트워크 길 조각에 맞춥니다. 반환: (조각 번호 또는 None, 맞춘 방식, 거리 m)."""
    dist = edges.geometry.distance(pt).to_numpy()                     # 모든 길 조각까지의 거리
    cand = np.where(edge_is_bridge & (dist <= MATCH_BRIDGE_M))[0]     # 100 m 안의 다리 조각 후보
    if len(cand):
        j = cand[dist[cand].argmin()]                                 # 그중 가장 가까운 것
        return j, "bridge segment", float(dist[j])
    cand = np.where((edges.grp.to_numpy() == "road") & (edges.length_m.to_numpy() <= 500) & (dist <= MATCH_ROAD_M))[0]   # 없으면 30 m 안의 짧은 도로 조각
    if len(cand):
        j = cand[dist[cand].argmin()]
        return j, "road segment", float(dist[j])
    return None, "none", float(dist.min())                            # 어느 쪽에도 못 맞춤


ab = assess[assess.geometry.within(poly)].copy()                      # 연구 지역 안의 평가 다리만
m = [match_bridge(p) for p in ab.geometry]
ab["edge"], ab["match"], ab["match_distance_m"] = [x[0] for x in m], [x[1] for x in m], [round(x[2]) for x in m]
ab["bridge_inferred_dist_m"] = [round(float(inferred.geometry.distance(p).min())) if len(inferred) else None for p in ab.geometry]   # 2주차에 더한 다리까지의 거리(참고; 9주차에는 다리를 더하지 않아 없음)
ab[["name", "status", "location", "length_m", "adm3_name", "match", "match_distance_m", "bridge_inferred_dist_m"]].to_csv(OUT_T / "assessed_bridges_matched.csv", index=False)
print(pd.crosstab(ab.status, ab.match))                               # 상태(떠내려감·멀쩡함) × 맞춘 방식의 개수표
washed = ab[(ab.status == "Washed out") & ab.edge.notna()]            # 떠내려갔고 우리 조각에 맞춘 다리
X_EDGES = sorted(set(int(e) for e in washed.edge))                    # 홍수 이후 Q에서 뺄 조각 번호(중복 제거)
print(f"washed-out bridges in the polygon: {int((ab.status == 'Washed out').sum())}; matched to a network segment: {len(washed)} -> {len(X_EDGES)} distinct segments")

# %% [markdown]
# ## 4. Network states: A, D, P (pre-event) and Q (post-event)
#
# * **A** — OpenStreetMap of 2026-10-07 as downloaded.
# * **D** — A + the two bridges added in week 2 (the reference of weeks 2-4).
# * **P (pre-event)** — A + every destroyed or damaged **road/bridge** of the flood layer near the study area, tied to the network where its ends are within SNAP_M of a network node
#   (touching destroyed ways are first merged into chains; a way that already lies almost completely on the existing network is not added again).
# * **Q (post-event)** — A minus the segments matched to **washed-out** assessed bridges.
#
# The event as seen by the model is the step from P to Q: the restored ways R (destroyed, no longer in OSM) and the matched washed-out segments X (destroyed, still in OSM).

# %%
# [한국어 설명]  4. 네트워크 4상태 만들기. 가장 어려운 부분은 P(홍수 이전)입니다: 파괴된 도로·다리 기록을 A에 "되살려" 이어 붙입니다. 순서는 다음과 같습니다.
#   ① 맞닿은 파괴 조각을 한 사슬로 묶음 → ② 이미 네트워크에 있는 사슬은 제외 → ③ 사슬의 양 끝을 30 m 안의 점이나 길에 이음(길 중간에 닿으면 그 길을 쪼갬)
#   → ④ 어디에도 이어지지 않는 막다른 토막은 제거. 이렇게 남은 것(R)을 A에 더한 것이 P입니다.
def tmin(length_m, hw, grp):
    """길 조각을 지나는 시간(분) = 길이(km) ÷ 속도(km/h) × 60. 트랙(track)은 12 km/h, 나머지는 도로·오솔길(grp)별 속도."""
    v = SPEED_KMH["track"] if hw == "track" else SPEED_KMH[grp]
    return length_m / 1000 / v * 60


def snap_xy(x, y):
    """좌표에서 가장 가까운 점의 (배열 위치, 거리 m)."""
    d = np.hypot(node_xy[:, 0] - x, node_xy[:, 1] - y)
    return int(d.argmin()), float(d.min())


def base_rows(with_bridges):
    """지도 A(with_bridges=False) 또는 D(True)의 길 조각 목록. 각 조각: 양 끝 점, 시간, 다리 여부, 길이, 원래 번호(rec), 되살린 길 여부, 중점, 모양, 종류."""
    best = {}
    for r in edges.itertuples():
        if r.u == r.v:                                                # 제자리로 돌아오는 고리는 건너뜀
            continue
        key = tuple(sorted((idx_of[r.u], idx_of[r.v])))               # 양 끝 점 쌍(순서 무관)
        t = tmin(r.length_m, r.hw, r.grp)
        if key in best and best[key]["t"] <= t:                       # 같은 두 점 사이에 이미 더 빠른 조각이 있으면 버림
            continue
        best[key] = {"a": key[0], "b": key[1], "t": t, "bridge": bool(r.is_bridge), "len": r.length_m, "rec": r.Index, "restored": False, "mid": r.geometry.interpolate(0.5, normalized=True), "geom": r.geometry, "hw": r.grp}
    if with_bridges:                                                   # 지도 D: 2주차에 더한 다리 2개를 선으로 더함
        for b in inferred.itertuples():
            (x0, y0), (x1, y1) = b.geometry.coords[0][:2], b.geometry.coords[-1][:2]
            (na, da), (nb, db) = snap_xy(x0, y0), snap_xy(x1, y1)
            assert da < 1 and db < 1, f"bridge end not on a node: {b.name}"
            key = tuple(sorted((na, nb)))
            t = tmin(b.length_m, "unclassified" if b.kind == "road" else "path", b.kind)
            if key not in best or best[key]["t"] > t:
                best[key] = {"a": key[0], "b": key[1], "t": t, "bridge": True, "len": b.length_m, "rec": -1, "restored": False, "mid": b.geometry.interpolate(0.5, normalized=True), "geom": b.geometry, "hw": b.kind}
    return list(best.values())


ROAD_HW = {"motorway", "trunk", "primary", "secondary", "tertiary", "unclassified", "residential", "service", "living_street", "road", "track"}   # 도로로 치는 OSM 길 종류(나머지는 오솔길)
A_rows, D_rows = base_rows(False), base_rows(True)

# --- 파괴된 도로·다리 되살리기 (restore destroyed roads and bridges) --------------------------------------------------------------------------------
if PREFLOOD_OSM:
    # Week 9: the network is the pre-flood OSM state. A segment is destroyed if one of its OSM ways is recorded as a destroyed road/bridge of this flood,
    # or (ways that mappers split or re-created after the flood get new ids) if at least half of it lies within 10 m of such a record.
    sel = destroyed[destroyed.feature_type.isin(["road", "bridge"]) & (destroyed.status == "Destroyed") & destroyed.geometry.intersects(poly1k)
                    & (destroyed.damage_event.isna() | (destroyed.damage_event == "2026NepalFlood"))].copy()
    dead_ids = {int(str(i).split("/")[1]) for i in sel["id"] if str(i).startswith("way/")}
    hit_zone = unary_union(list(sel.geometry.buffer(HIT_OVERLAP_M)))
    by_id, by_geom = set(), set()
    for j, r in enumerate(edges.itertuples()):
        ids = {int(x) for x in str(r.osmid).replace("[", "").replace("]", "").replace(",", ";").split(";") if x.strip().lstrip("-").isdigit()}
        if ids & dead_ids:
            by_id.add(j)
        elif r.geometry.length > 0 and r.geometry.intersection(hit_zone).length / r.geometry.length >= HIT_OVERLAP_FRAC:
            by_geom.add(j)
    DEAD = by_id | by_geom
    print(f"destroyed roads/bridges in the records: {len(sel)} ({len(dead_ids)} OSM ways); network segments hit: {len(by_id)} by way id, {len(by_geom)} more by geometry")
    R_rows, N_ALL = [], NN
    P_rows = list(D_rows)                                              # 홍수 이전 P = D (8월 25일 OSM + 2주차 다리 2개가 없으면 더함)
    X_SET = set(X_EDGES) | DEAD
    Q_rows = [r for r in D_rows if r["rec"] not in X_SET and r["rec"] != -1]   # 홍수 이후 Q = P − 파괴 기록 − 떠내려간 다리 − 2주차 다리 2개(5주차에 파괴로 확인)
    X_EDGES = sorted(X_SET)
    print(f"segments: A {len(A_rows):,}  D {len(D_rows):,}  P {len(P_rows):,}  Q {len(Q_rows):,} (removed from P: {len(P_rows) - len(Q_rows)})")
else:
    sel = destroyed[destroyed.feature_type.isin(["road", "bridge"]) & (destroyed.status == "Destroyed") & destroyed.geometry.intersects(poly1k)
                    & (destroyed.damage_event.isna() | (destroyed.damage_event == "2026NepalFlood")) & (destroyed.geometry.geom_type == "LineString")].copy()   # 도로·다리, 상태 "파괴", 연구 지역+1 km 안, 이번 홍수(또는 사건 미표기), 선 모양인 것만
    print(f"destroyed roads/bridges used: {len(sel)} ({sel.feature_type.value_counts().to_dict()}), {sel.geometry.length.sum() / 1000:.1f} km")
    net_union = unary_union(list(edges.geometry.buffer(OVERLAP_M)))      # 기존 네트워크 주변 5 m 영역(이미 있는 길인지 판정용)
    merged = linemerge(unary_union(list(sel.geometry)))                  # 맞닿은 파괴 조각을 이어 붙여 사슬로
    pieces = list(merged.geoms) if isinstance(merged, MultiLineString) else [merged]   # 사슬 목록
    hw_of = {}                                           # (쓰이지 않는 변수) highway class of a piece = class of the destroyed feature nearest to its middle
    sel_geoms = sel.geometry.to_numpy()
    new_xy, new_key = [], {}                             # 네트워크에 없던 새 점의 좌표 (new_xy[i]가 점 번호 NN + i)
    rec_pos = {r["rec"]: i for i, r in enumerate(A_rows)}  # 길 조각 원래 번호 -> A_rows의 행 (중복 제거에서 살아남은 조각만)
    splits = {}                                          # 길 조각 번호 -> [(조각을 따라 간 거리, 새 점)]: 파괴된 길의 끝이 그 조각의 중간에 닿아 쪼개야 하는 위치
    LOOSE = set()                                        # 네트워크의 점에도 길에도 닿지 않은 "떠 있는" 새 점


    def new_node(x, y):
        """좌표 (x, y)에 새 점을 만들고 번호를 돌려줍니다. 같은 자리(0.5 m 격자)에는 같은 점을 재사용합니다."""
        key = (round(x / 0.5), round(y / 0.5))
        if key not in new_key:
            new_key[key] = NN + len(new_xy)
            new_xy.append((x, y))
        return new_key[key]


    def endpoint_node(pt):
        """A network node within SNAP_M, else a point on the nearest network edge within SNAP_M (that edge is split there), else a loose new node."""
        # (설명) 파괴된 길의 끝점 pt를 어디에 이을지 정합니다: ① 30 m 안의 기존 점 → ② 30 m 안의 기존 길 위(그 길을 거기서 쪼갬) → ③ 어디에도 안 닿으면 떠 있는 새 점.
        d, i = node_tree.query([pt.x, pt.y])
        if d <= SNAP_M:
            return int(i), "node"
        dist = edges.geometry.distance(pt).to_numpy()
        ok = np.array([j in rec_pos for j in range(len(edges))])
        dist = np.where(ok, dist, np.inf)                                  # 중복 제거에서 사라진 조각은 후보에서 제외
        j = int(dist.argmin())
        if dist[j] <= SNAP_M:
            along = edges.geometry.iloc[j].project(pt)                    # pt에서 가장 가까운, 그 조각을 따라 간 거리
            n = new_node(*edges.geometry.iloc[j].interpolate(along).coords[0])   # 그 위치에 새 점
            if all(abs(along - a_) > 0.5 for a_, _ in splits.get(j, [])):   # 같은 자리에 이미 쪼갠 점이 없으면 새로 기록
                splits.setdefault(j, []).append((along, n))
            else:
                n = next(nn for a_, nn in splits[j] if abs(along - a_) <= 0.5)   # 있으면 그 점을 재사용
            return n, "edge"
        n = new_node(pt.x, pt.y)
        LOOSE.add(n)                                                       # 떠 있는 점으로 기록(나중에 막다른 토막 제거에 씀)
        return n, "loose"


    R_rows, skipped_present = [], 0                                        # 되살린 조각 목록, 이미 네트워크에 있어 건너뛴 사슬 수
    for g in pieces:
        if g.length < 1:                                                   # 1 m도 안 되는 사슬은 무시
            continue
        if g.intersection(net_union).length / g.length >= OVERLAP_FRAC:    # 80% 이상이 기존 길과 겹치면 이미 있는 길
            skipped_present += 1
            continue
        mid = g.interpolate(0.5, normalized=True)
        src = sel.iloc[int(np.argmin([s_.distance(mid) for s_ in sel_geoms]))]   # 사슬 중간에서 가장 가까운 원래 파괴 기록(길 종류를 물려받기 위해)
        hw = src.destroyed_highway if isinstance(src.destroyed_highway, str) else "path"   # 길 종류(없으면 오솔길)
        grp = "road" if hw in ROAD_HW else "trail"
        (na, ka), (nb, kb) = endpoint_node(Point(g.coords[0])), endpoint_node(Point(g.coords[-1]))   # 사슬의 양 끝을 어디에 이을지
        if na == nb:                                                       # 두 끝이 같은 점이면 길이 아님
            continue
        R_rows.append({"a": min(na, nb), "b": max(na, nb), "t": tmin(g.length, hw, grp), "bridge": src.feature_type == "bridge", "len": g.length, "rec": -2, "restored": True, "mid": mid, "ends": (ka, kb), "geom": g, "hw": grp})
    N_ALL = NN + len(new_xy)                                               # 새 점까지 포함한 점의 총 수

    # 파괴된 길의 끝이 닿은 기존 길 조각을 그 지점에서 쪼갭니다 (이것이 "쪼갠 A" = 홍수 이전 지도의 바탕)
    A_split = []
    for r in A_rows:
        j = r["rec"]
        if j not in splits:                                                # 쪼갤 필요 없는 조각은 그대로
            A_split.append(r)
            continue
        g = edges.geometry.iloc[j]
        pts = [(0.0, r["a"])] + sorted(splits[j]) + [(g.length, r["b"])]   # 조각을 따라: 시작점, 새 점들(거리순), 끝점
        for (s0, n0), (s1, n1) in zip(pts[:-1], pts[1:]):                  # 이웃한 두 점 사이마다 새 조각
            f = (s1 - s0) / g.length                                       # 원래 조각에서 차지하는 비율
            A_split.append({**r, "a": min(n0, n1), "b": max(n0, n1), "t": r["t"] * f, "len": r["len"] * f, "rec": -3, "geom": substring(g, s0, s1)})   # 시간·길이를 비율만큼

    # 막다른 토막 제거: 떠 있는 새 점에서 끝나고 거기에 다른 조각이 하나도 안 이어진 되살린 조각은 아무것도 잇지 못하므로 뺍니다(더 이상 없을 때까지 되풀이)
    R_keep = list(R_rows)
    while True:
        deg = {}                                                           # 점마다 이어진 조각 수(차수)
        for r in A_split + R_keep:
            deg[r["a"]] = deg.get(r["a"], 0) + 1; deg[r["b"]] = deg.get(r["b"], 0) + 1
        nxt = [r for r in R_keep if not ((r["a"] in LOOSE and deg[r["a"]] == 1) or (r["b"] in LOOSE and deg[r["b"]] == 1))]   # 막다른 토막(떠 있는 점이고 차수 1)을 뺀 나머지
        if len(nxt) == len(R_keep):                                        # 더 뺄 것이 없으면 끝
            break
        R_keep = nxt
    n_links = sum(1 for r in R_keep if r["ends"][0] != "loose" and r["ends"][1] != "loose")   # 양 끝이 모두 네트워크에 이어진 되살린 조각 수
    print(f"{len(pieces)} chains of destroyed ways: {skipped_present} already on the network, {len(R_rows)} candidates ({sum(r['len'] for r in R_rows) / 1000:.1f} km); "
          f"{len(R_keep)} kept after removing spurs that connect nothing ({sum(r['len'] for r in R_keep) / 1000:.1f} km), of which {n_links} tied at both ends to the network; "
          f"{len(splits)} network segments were split to attach them")
    R_rows = R_keep
    P_rows = A_split + R_rows                                              # 홍수 이전 P = (쪼갠 A) + 되살린 길 R
    X_SET = set(X_EDGES)
    Q_rows = [r for r in A_rows if r["rec"] not in X_SET]                  # 홍수 이후 Q = A에서 떠내려간 다리에 맞춘 조각 X를 뺀 것
    print(f"segments: A {len(A_rows):,}  D {len(D_rows):,}  P {len(P_rows):,}  Q {len(Q_rows):,} (removed from A: {len(A_rows) - len(Q_rows)})")

# %% [markdown]
# ## 5. Access in the four states
#
# Same definitions as weeks 3-4 (people-weighted share within 30/60/120 min of the nearest hospital/clinic and school, share reaching one at all). The check compares the A and D results with the week-3 table.

# %%
# [한국어 설명]  5. 네 상태의 접근성: 3·4주차와 같은 정의(사람 수 가중, 30·60·120분 안 비율, 닿는 비율, 중앙값)로 A, D, P, Q를 계산합니다.
cell_node = np.array([idx_of[n] for n in cells.node])               # 칸이 붙은 점의 배열 위치
cell_leg = cells.snap_m.to_numpy() / 1000 / WALK_KMH * 60           # 칸에서 그 점까지 걷는 시간(분)
pop = cells["pop"].to_numpy()                                        # 칸의 인구
muni = cells.municipality.to_numpy()                                 # 칸이 속한 지자체
GEOS = {"all": np.ones(len(cells), bool), **{m_: muni == m_ for m_ in ("Bidur", "Kalika", "Uttargaya", "Gosaikunda")}}   # 지표를 낼 범위: 전체 + 지자체 4곳
KINDS = ["health", "school"]
fb = [np.array(sorted({idx_of[r.node] for r in fac[fac.kind == k].itertuples()})) for k in KINDS]   # 시설 종류별로 시설이 붙은 점들
fl = [np.array([min(fac[(fac.kind == k) & (fac.node == node_ids[n])].snap_m.min() / 1000 / WALK_KMH * 60, 1e9) for n in fb[i]]) for i, k in enumerate(KINDS)]   # 그 점마다 시설에서 걷는 시간(여러 시설이면 가장 짧은 것)


def dist_for(rows, k):
    """길 조각 목록 rows로 그래프를 만들고, 시설 종류 k(0 병원, 1 학교)를 묶은 가상 출발점(번호 N_ALL)에서 모든 점까지 최단 시간(분)을 구합니다."""
    a = np.array([r["a"] for r in rows]); b = np.array([r["b"] for r in rows]); t = np.maximum([r["t"] for r in rows], 1e-9)
    src = np.full(len(fb[k]), N_ALL)                                   # 가상 출발점 번호를 시설 점 수만큼 반복
    r_ = np.concatenate([a, src]); c_ = np.concatenate([b, fb[k]]); w_ = np.concatenate([t, np.maximum(fl[k], 1e-9)])
    m = csr_matrix((np.concatenate([w_, w_]), (np.concatenate([r_, c_]), np.concatenate([c_, r_]))), shape=(N_ALL + 1, N_ALL + 1))   # 양방향 희소 행렬
    return dijkstra(m, directed=False, indices=N_ALL)


def wmedian(t, w):
    """사람 수 가중 중앙값(닿지 못하는 칸 제외)."""
    ok = np.isfinite(t)
    if not ok.any():
        return np.nan
    o = np.argsort(t[ok]); cw = np.cumsum(w[ok][o]) / w.sum()
    return float(t[ok][o][np.searchsorted(cw, 0.5)]) if cw[-1] >= 0.5 else np.nan


def access(rows):
    """dict (kind, place) -> {within_30, within_60, within_120, reachable, median_min}"""
    out = {}
    for k, kind in enumerate(KINDS):
        t_all = dist_for(rows, k)[cell_node] + cell_leg                # 모든 칸의 시간 = 점까지 최단 시간 + 걷는 시간
        for g, mask in GEOS.items():
            w, t = pop[mask], t_all[mask]
            d = {f"within_{th}": 100 * w[t <= th].sum() / w.sum() for th in THRESH}   # th분 안에 닿는 사람의 비율(%)
            d["reachable"] = 100 * w[np.isfinite(t)].sum() / w.sum()                    # 시간과 상관없이 닿는 비율(%)
            d["median_min"] = wmedian(t, w)                                              # 중앙값(분)
            out[(kind, g)] = d
    return out


STATES = {"A": A_rows, "D": D_rows, "P": P_rows, "Q": Q_rows}          # 네트워크 4상태
ACC = {s: access(rows) for s, rows in STATES.items()}                  # 상태별 접근성
w3 = pd.read_csv(PROC / "week3_tables/baseline_access_summary.csv")
for v in ("A", "D"):                                                    # A·D는 3주차 표와 같아야 합니다(같은 계산이라는 증거)
    for kind in KINDS:
        ref = w3[(w3.variant == v) & (w3.to == kind)].iloc[0]
        got = ACC[v][(kind, "all")]
        assert abs(got["within_60"] - ref["within_60_min_%"]) < 0.11 and abs(100 - got["reachable"] - ref["unreachable_%"]) < 0.11, (v, kind)
print("A and D reproduce the week-3 table")

# 06_simulation_pre_event.py(5b)가 읽을 4상태의 배열 묶음: 홍수 이전 P를 4주차처럼 끊어 보기 위해 저장합니다
pack = {"N_ALL": np.array(N_ALL), "cell_node": cell_node, "cell_leg": cell_leg, "pop": pop, "muni": muni.astype(str), "fb0": fb[0], "fb1": fb[1], "fl0": fl[0], "fl1": fl[1]}   # 마을 칸·시설 정보
for s_, rows_ in STATES.items():
    pack[f"{s_}_a"] = np.array([r["a"] for r in rows_]); pack[f"{s_}_b"] = np.array([r["b"] for r in rows_]); pack[f"{s_}_t"] = np.array([r["t"] for r in rows_])   # 조각 양 끝 점, 시간
    pack[f"{s_}_bridge"] = np.array([r["bridge"] for r in rows_]); pack[f"{s_}_mid"] = np.array([[r["mid"].x, r["mid"].y] for r in rows_])                        # 다리 여부, 중점
np.savez_compressed(OUT_T / "network_states_arrays.npz", **pack)       # 압축한 배열 묶음 파일(.npz)
# 상태별 조각의 모양(선): 위 배열의 i번째 행 = 파일의 i번째 선. 웹페이지용 07_make_web_data.py가 씁니다
for s_, rows_ in STATES.items():
    gpd.GeoDataFrame({"row": range(len(rows_)), "bridge": [bool(r["bridge"]) for r in rows_], "restored": [bool(r["restored"]) for r in rows_], "kind": [r["hw"] for r in rows_]},
                     geometry=[r["geom"] for r in rows_], crs=UTM).to_file(OUT_T / "network_states_segments.gpkg", layer=s_, driver="GPKG")

# 네 상태의 그래프 구조(조각 수, 섬 수, 가장 큰 덩어리의 크기)와 접근성 요약
frag, LAB = [], {}
for s, rows in STATES.items():
    a = np.array([r["a"] for r in rows]); b = np.array([r["b"] for r in rows])
    mm = csr_matrix((np.ones(len(a)), (a, b)), shape=(N_ALL, N_ALL))   # 연결 여부만 담은 희소 행렬
    nc, lab = connected_components(mm, directed=False)                  # 점마다 섬 번호
    LAB[s] = lab
    used = np.unique(np.concatenate([a, b]))                            # 조각이 하나라도 닿는 점만
    sizes = np.bincount(lab[used])                                       # 섬 번호별 점의 수
    frag.append({"state": s, "segments": len(rows), "bridges": int(sum(r["bridge"] for r in rows)), "km": round(sum(r["len"] for r in rows) / 1000, 1),
                 "connected_pieces": int((sizes > 0).sum()), "main_piece_nodes": int(sizes.max()),
                 "health_60min_%": round(ACC[s][("health", "all")]["within_60"], 1), "health_no_path_%": round(100 - ACC[s][("health", "all")]["reachable"], 1),
                 "school_60min_%": round(ACC[s][("school", "all")]["within_60"], 1), "school_no_path_%": round(100 - ACC[s][("school", "all")]["reachable"], 1)})
states = pd.DataFrame(frag)
states.to_csv(OUT_T / "network_states.csv", index=False)
print(states.to_string(index=False))

# 되살린 파괴 기록이 2주차에 손으로 이은 두 다리의 양 끝을 저절로 이어 주는가? (A·Q에서는 끊기고 P에서만 이어지면 두 증거가 같은 곳을 가리키는 것)
chk = []
for r in inferred.itertuples():
    (x0, y0), (x1, y1) = r.geometry.coords[0][:2], r.geometry.coords[-1][:2]
    na, nb = snap_xy(x0, y0)[0], snap_xy(x1, y1)[0]                     # 다리 양 끝의 점
    chk.append({"bridge": r.name, "ends_connected_in_A": bool(LAB["A"][na] == LAB["A"][nb]), "ends_connected_in_P": bool(LAB["P"][na] == LAB["P"][nb]), "ends_connected_in_Q": bool(LAB["Q"][na] == LAB["Q"][nb])})   # 같은 섬 번호면 이어진 것
bridge_check = pd.DataFrame(chk)
bridge_check.to_csv(OUT_T / "bridge_restoration_check.csv", index=False)
print(bridge_check.to_string(index=False))

# %% [markdown]
# ## 6. Question 4 — the event against random cuts
#
# From the pre-event network P the event removes the restored ways R and the matched washed-out segments X. The comparison draws the **same number of segments at random** from P
# (N_REP draws) and computes access for each draw; if the event's value lies far below the random band, the event hit segments that matter more than an average segment.

# %%
# [한국어 설명]  6. 질문 4: 홍수가 P에서 끊은 조각 수(R + X)와 같은 수를 P에서 무작위로 200번 끊어, 실제 홍수(Q)의 값이 무작위 범위 안에 있는지 봅니다.
#   범위보다 훨씬 아래면 홍수가 평균적인 조각보다 중요한 곳을 골라 끊은 것이고, 범위 안이면 구별되지 않습니다.
rng = np.random.default_rng(SEED)
n_cut = len(P_rows) - len(Q_rows) if PREFLOOD_OSM else len(R_rows) + len(X_EDGES)   # 홍수가 끊은 조각 수 (9주차: P와 Q의 차이 / 5주차: 되살린 길 + 떠내려간 다리 조각)
rows_P = np.array(P_rows, dtype=object)
draws = {k: [] for k in ("health_60", "school_60", "health_reach", "school_reach")}
for _ in range(N_REP):
    keep = np.ones(len(P_rows), bool); keep[rng.choice(len(P_rows), n_cut, replace=False)] = False   # P에서 무작위로 n_cut개를 뽑아 끊음
    acc = access(list(rows_P[keep]))                                     # 남은 조각으로 접근성 계산
    draws["health_60"].append(acc[("health", "all")]["within_60"]); draws["school_60"].append(acc[("school", "all")]["within_60"])
    draws["health_reach"].append(acc[("health", "all")]["reachable"]); draws["school_reach"].append(acc[("school", "all")]["reachable"])
comp, comp2 = [], []                                                    # comp2: 같은 표의 소수 둘째 자리판 (수업 자료용)
for name, key, kind, metric in (("health within 60 min", "health_60", "health", "within_60"), ("school within 60 min", "school_60", "school", "within_60"),
                                ("health reached at all", "health_reach", "health", "reachable"), ("school reached at all", "school_reach", "school", "reachable")):
    d = np.array(draws[key])
    comp.append({"metric": name, "pre_event_P": round(ACC["P"][(kind, "all")][metric], 1), "post_event_Q": round(ACC["Q"][(kind, "all")][metric], 1),
                 "same_number_random_mean": round(d.mean(), 1), "random_p10": round(np.percentile(d, 10), 1), "random_p90": round(np.percentile(d, 90), 1), "segments_cut": n_cut,
                 "share_of_P_segments_%": round(100 * n_cut / len(P_rows), 2)})   # 홍수 P·Q 값과 무작위 평균, 10~90% 범위, 끊은 조각이 P의 몇 %인지
    comp2.append({"metric": name, "pre_event_P": round(ACC["P"][(kind, "all")][metric], 2), "post_event_Q": round(ACC["Q"][(kind, "all")][metric], 2),
                  "same_number_random_mean": round(d.mean(), 2), "random_p10": round(np.percentile(d, 10), 2), "random_p90": round(np.percentile(d, 90), 2), "segments_cut": n_cut,
                  "share_of_P_segments_%": round(100 * n_cut / len(P_rows), 2)})
event_vs_random = pd.DataFrame(comp)
event_vs_random.to_csv(OUT_T / "event_vs_random.csv", index=False)
pd.DataFrame(comp2).to_csv(OUT_T / "event_vs_random_2dp.csv", index=False)
print(event_vs_random.to_string(index=False))

# %% [markdown]
# ## 7. Tables for all places and figures

# %%
# [한국어 설명]  7. 모든 범위(전체·지자체)의 표와 그림 3장: (1) 지도, (2) 네 상태의 접근성 막대, (3) 홍수 vs 무작위 상자그림.
long = []
for s, acc in ACC.items():
    for (kind, g), d in acc.items():
        for met, val in d.items():
            long.append((s, kind, g, met, round(val, 2)))
pd.DataFrame(long, columns=["state", "kind", "place", "metric", "value"]).to_csv(OUT_T / "access_by_state.csv", index=False)   # 상태·시설·범위·지표별 모든 값
(OUT_T / "event_settings.json").write_text(json.dumps({"seed": SEED, "n_rep": N_REP, "snap_m": SNAP_M, "match_bridge_m": MATCH_BRIDGE_M, "match_road_m": MATCH_ROAD_M,
                                                      "restored_ways": len(R_rows), "restored_km": round(sum(r["len"] for r in R_rows) / 1000, 1), "washed_out_segments_removed": len(X_EDGES),
                                                      "assessed_in_polygon": len(ab), "preflood_osm_2026_08_25": PREFLOOD_OSM, "segments_cut": int(len(P_rows) - len(Q_rows)), "snapshot_sha16": {k: v[1] for k, v in DATA.items()}}, indent=2))   # 설정값과 자료 지문을 남겨 재현할 수 있게

# 그림 1: 지도 (홍수 범위, 되살린 길, 평가 다리)
fig, ax = plt.subplots(figsize=(9, 9))
gpd.GeoSeries([poly], crs=UTM).boundary.plot(ax=ax, color="#1e8c80", linewidth=1.8)                          # 연구 지역 경계
gpd.GeoSeries([flood], crs=UTM).plot(ax=ax, color="#9ecbf0", alpha=0.6)                                       # 홍수 범위(파랑)
edges[edges.grp == "trail"].plot(ax=ax, color="#cfd6d8", linewidth=0.4)                                       # 오솔길
edges[edges.grp == "road"].plot(ax=ax, color="#7f8c8d", linewidth=0.8)                                        # 도로
if R_rows:
    gpd.GeoSeries([r["mid"] for r in R_rows], crs=UTM).plot(ax=ax, color="#d62828", markersize=14, label="restored destroyed road/bridge (R)")   # 되살린 길(중점을 빨간 점으로)
else:                                                                  # 9주차(8월 25일 OSM): 홍수가 없앤 조각을 빨간 점으로
    gpd.GeoSeries([r["mid"] for r in P_rows if r["rec"] in set(X_EDGES)], crs=UTM).plot(ax=ax, color="#d62828", markersize=14, label="segment destroyed in the flood")
ab[ab.status == "Washed out"].plot(ax=ax, color="black", marker="x", markersize=45, label="assessed: washed out")   # 평가: 떠내려감
ab[ab.status == "Intact"].plot(ax=ax, color="#2a9d8f", marker="o", markersize=30, label="assessed: intact")         # 평가: 멀쩡함
if len(inferred):
    inferred.plot(ax=ax, color="#7b4bc6", linewidth=5, label="bridges added in week 2")                      # 2주차에 더한 다리
minx, miny, maxx, maxy = poly1k.bounds
ax.set_xlim(minx, maxx); ax.set_ylim(miny, maxy)
ax.set_aspect("equal"); ax.set_axis_off(); ax.legend(loc="lower right", fontsize=9)
ax.set_title("Flood extent (blue), destroyed ways restored in P, assessed bridges")
fig.savefig(OUT_F / "fig1_event_map.png", dpi=140, bbox_inches="tight"); plt.close(fig)

# 그림 2: 네 상태의 접근성 (30·60·120분 안 비율의 막대)
fig, axs = plt.subplots(1, 2, figsize=(11.5, 4.6), sharey=True)
colors = {"A": "#c0392b", "D": "#1e8c80", "P": "#12343b", "Q": "#f4a261"}
for k, (ax, kind) in enumerate(zip(axs, KINDS)):
    x = np.arange(len(THRESH))
    for i, s in enumerate(STATES):
        ax.bar(x + (i - 1.5) * 0.2, [ACC[s][(kind, "all")][f"within_{t}"] for t in THRESH], 0.2, color=colors[s], label=s)   # 상태마다 막대를 옆으로 조금씩 옮겨 그립니다
    ax.set_xticks(x); ax.set_xticklabels([f"{t} min" for t in THRESH]); ax.set_title(f"people within X minutes of the nearest {kind}"); ax.grid(alpha=0.3, axis="y")
axs[0].set_ylabel("share of people (%)"); axs[0].legend(title="network")
fig.tight_layout(); fig.savefig(OUT_F / "fig2_access_states.png", dpi=140); plt.close(fig)

# 그림 3: 실제 홍수의 값이 무작위 범위(상자) 안에 있는가 (빨간 점 = 홍수 이후 Q, 검은 네모 = 홍수 이전 P)
fig, ax = plt.subplots(figsize=(7.5, 4.6))
for i, name in enumerate(["health_60", "school_60"]):
    d = np.array(draws[name]); kind = name.split("_")[0]
    ax.boxplot(d, positions=[i], widths=0.4, showfliers=False)                                              # 무작위 200번의 분포(상자그림)
    ax.scatter([i], [ACC["Q"][(kind, "all")]["within_60"]], color="#d62828", zorder=5, s=70, label="actual event (Q)" if i == 0 else None)
    ax.scatter([i], [ACC["P"][(kind, "all")]["within_60"]], color="#12343b", zorder=5, s=70, marker="s", label="pre-event (P)" if i == 0 else None)
ax.set_xticks([0, 1]); ax.set_xticklabels(["health", "school"]); ax.set_ylabel("people within 60 min (%)"); ax.grid(alpha=0.3, axis="y"); ax.legend()
ax.set_title(f"actual event vs {N_REP} random draws of {n_cut} segments cut from P")
fig.tight_layout(); fig.savefig(OUT_F / "fig3_event_vs_random.png", dpi=140); plt.close(fig)

# %% [markdown]
# ## 8. Results

# %%
# [한국어 설명]  8. 결과 보기: 노트북이면 그림 3장과 두 표를 화면에 보여 주고, 아니면 상태 요약표만 글자로 출력합니다.
try:
    from IPython.display import Image, display
    for f in ("fig1_event_map.png", "fig2_access_states.png", "fig3_event_vs_random.png"):
        display(Image(filename=str(OUT_F / f)))
    display(states)
    display(event_vs_random)
except ImportError:
    print(states.to_string(index=False))
