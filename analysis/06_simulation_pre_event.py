# %% [markdown]
# # Week 5b: cut the pre-event network (P) like week 4 cut D
#
# Week 5 showed that the OSM snapshot of weeks 2-4 was taken six weeks after the flood of 2026-08-27, so the "uncut" network of weeks 3-4 (A, D) is closer to a post-event state.
# Here the same four ways of cutting are run on **P** (A + the destroyed roads and bridges that could be tied to the network) and on **Q** (post-event), using the arrays that
# `04_actual_event.py` saved (`data/processed/week5_tables/network_states_arrays.npz`). Everything else (speeds, walking leg, 41 steps, 100 replicates, seed) is as in `03_simulation.py`;
# as a check, network D is run again and must reproduce the week-4 random-cut curve.
#
# Run `04_actual_event.py` first. Output: `data/processed/week5_tables/pre_event_*.csv`, `docs/week5/fig4_pre_event_curves.png`.

# %%
# [한국어 설명]  5b주차: 4주차의 "길 조각 끊기"를 홍수 이전(P)·이후(Q) 네트워크에서 다시 합니다.
#   4주차는 지도 D(홍수 이후에 가까운 OSM + 다리 2개)를 끊었는데, 5주차에서 그 지도가 홍수 6주 뒤의 모습임을 알게 되었습니다.
#   그래서 4주차와 똑같은 설정(41단계, 반복 100번, 난수 시작값, 가정 속도)으로 P와 Q를 끊어 결론이 달라지는지 봅니다.
#   확인용으로 D도 같은 코드로 다시 돌려, 4주차 곡선과 같은 값이 나오는지 맞춰 봅니다(코드가 4주차와 같다는 증거).
#   입력은 04_actual_event.py가 저장한 network_states_arrays.npz 입니다(그래서 04를 먼저 실행해야 합니다).
import sys                                    # 노트북 안인지 확인할 때 씁니다
import time                                   # 걸린 시간을 재는 용도
from pathlib import Path

import geopandas as gpd
import matplotlib

if "ipykernel" not in sys.modules:            # 노트북이 아니라 일반 스크립트로 돌릴 때는 화면이 없으므로 그림을 파일로만 저장하는 모드로 바꿉니다
    matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy.sparse import csr_matrix           # 대부분이 0인 큰 표(희소 행렬)를 효율적으로 담습니다. 길 연결표를 담는 데 씁니다
from scipy.sparse.csgraph import dijkstra     # 최단 경로(Dijkstra 알고리즘)
import json
from shapely.geometry import LineString, Point

# 저장소 맨 위 폴더: 스크립트로 돌리면 이 파일 위치 기준, 노트북이면 현재 폴더 안의 breaking-point 폴더(이전 주 노트북이 결과를 쓴 곳)
ROOT = Path(__file__).resolve().parents[1] if "__file__" in globals() else Path("breaking-point").resolve()
RAW, PROC = ROOT / "data/raw", ROOT / "data/processed"
OUT_T, OUT_F = PROC / "week5_tables", ROOT / "docs/week5"        # 결과 표 폴더, 그림 폴더
UTM = 32645                                                       # 미터 단위 좌표계(EPSG:32645)
N_REP = 100                                               # 4주차와 같은 반복 횟수 (빨리 시험하려면 20 정도로 줄이세요)
SEED = 20261017                                           # 4주차와 같은 난수 시작값: 같아야 D가 4주차 곡선을 그대로 재현합니다
STEPS = np.round(np.arange(0, 100.01, 2.5), 1)            # 끊는 비율: 0, 2.5, 5, ..., 100 (%) 41단계
THRESH = [30, 60, 120]                                    # 시간 기준(분)
HEADLINE = 60                                             # 곡선으로 요약하는 지표: 60분 안에 닿는 사람의 비율
STATES = ["P", "Q", "D"]                                  # P=홍수 이전, Q=홍수 이후, D는 4주차와 같은지 확인하는 용도로만 돌립니다
METHODS = ["random", "bridges_first", "cluster", "important_first", "river_first"]   # 무작위 / 다리부터 / 한 곳에 몰아서 / 많이 쓰는 길부터 / 강에 가까운 길부터(9주차)
RIVER_BAND_M = 50                                          # (9주차) 강에 가까운 길부터: 강까지 거리를 50 m 단위 띠로 묶어 가까운 띠부터, 같은 띠 안에서는 무작위로 끊습니다
KINDS = ["health", "school"]                              # 병원·의원, 학교
# 04번이 저장한 배열 묶음(.npz)을 읽습니다. 네트워크 4상태의 선(점 번호 a·b, 시간 t, 다리 여부, 중점)과 마을 칸·시설 정보가 들어 있습니다.
Z = np.load(OUT_T / "network_states_arrays.npz", allow_pickle=False)
N_ALL = int(Z["N_ALL"])                                   # 점의 총 수(홍수 복원 과정에서 새로 생긴 점 포함). 가상 출발점 번호로도 쓰입니다
cell_node, cell_leg, pop, muni = Z["cell_node"], Z["cell_leg"], Z["pop"], Z["muni"]   # 칸마다: 붙은 점 번호, 칸→점 걷는 시간(분), 인구, 지자체
FB, FL = [Z["fb0"], Z["fb1"]], [Z["fl0"], Z["fl1"]]       # 시설(병원, 학교)마다: 붙은 점 번호, 시설→점 걷는 시간
# 지표를 계산할 범위: 전체 + 지자체 4곳 (칸 단위 참/거짓 표시)
GEOS = {"all": np.ones(len(pop), bool), **{m: muni == m for m in ("Bidur", "Kalika", "Uttargaya", "Gosaikunda")}}
METRICS = [f"within_{t}" for t in THRESH] + ["reachable", "median_min"]   # 30·60·120분 안 비율, 닿는 비율, 중앙값
poly = gpd.read_file(RAW / "boundary/corridor_boundary.geojson").to_crs(UTM).geometry.union_all()   # 연구 지역 경계(몰아서 끊기에서 중심점을 고를 때 씁니다)


class Net:
    """한 상태(P, Q 또는 D)의 네트워크: 선들의 배열과, 시설 종류별 가상 출발점을 붙인 그래프를 만드는 함수들."""

    def __init__(self, s):
        # a, b = 각 길 조각 양 끝의 점 번호, t = 그 조각을 지나는 시간(분). 0분이면 계산에서 선이 사라질 수 있어 아주 작은 양수로 바꿉니다
        self.a, self.b, self.t = Z[f"{s}_a"], Z[f"{s}_b"], np.maximum(Z[f"{s}_t"], 1e-9)
        self.bridge, self.mid, self.E = Z[f"{s}_bridge"], Z[f"{s}_mid"], len(self.a)   # 다리 여부, 조각의 중점(좌표), 조각 수

    def matrix(self, keep, k):
        """남겨 둔 조각(keep=True)만으로 그래프를 만들고, 시설 종류 k(0=병원, 1=학교)를 모두 0분짜리 선으로 묶는 가상 출발점(번호 N_ALL)을 더합니다."""
        src = np.full(len(FB[k]), N_ALL)                       # 가상 출발점 번호를 시설 수만큼 반복
        r = np.concatenate([self.a[keep], src]); c = np.concatenate([self.b[keep], FB[k]]); w = np.concatenate([self.t[keep], np.maximum(FL[k], 1e-9)])
        # 희소 행렬: (행, 열) 자리에 시간을 적습니다. 길은 양방향이므로 (r→c)와 (c→r)를 모두 넣습니다
        return csr_matrix((np.concatenate([w, w]), (np.concatenate([r, c]), np.concatenate([c, r]))), shape=(N_ALL + 1, N_ALL + 1))

    def dist(self, keep):
        """가상 출발점에서 모든 점까지의 최단 시간. 0행 = 가장 가까운 병원까지, 1행 = 가장 가까운 학교까지 (남겨 둔 조각만 사용)."""
        return np.vstack([dijkstra(self.matrix(keep, k), directed=False, indices=N_ALL) for k in range(2)])


def wmedian(t, w):
    """사람 수(w)로 가중한 중앙값: 시간 t를 작은 것부터 세웠을 때 누적 인구가 절반을 넘는 지점의 시간. 닿지 못하는 칸(inf)은 제외합니다."""
    ok = np.isfinite(t)
    if not ok.any() or w[ok].sum() == 0:
        return np.nan
    o = np.argsort(t[ok]); cw = np.cumsum(w[ok][o]) / w.sum()          # 시간순 정렬, 누적 인구 비율
    return float(t[ok][o][np.searchsorted(cw, 0.5)]) if cw[-1] >= 0.5 else np.nan   # 누적이 처음 0.5를 넘는 칸의 시간 (전체의 절반이 닿지 못하면 NaN)


def metrics(d):
    """d(2행: 병원·학교, 열: 점)로 모든 지표를 계산: [시설종류, 범위, 지표] 배열 (비율은 %, 중앙값은 분)."""
    out = np.full((2, len(GEOS), len(METRICS)), np.nan)
    for k in range(2):
        t = d[k][cell_node] + cell_leg                                   # 칸의 시간 = 점까지 최단 시간 + 칸에서 점까지 걷는 시간
        for g, (_, mask) in enumerate(GEOS.items()):
            w, tt = pop[mask], t[mask]                                   # 이 범위(전체 또는 한 지자체)의 인구와 시간
            for i, th in enumerate(THRESH):
                out[k, g, i] = 100 * w[tt <= th].sum() / w.sum()         # th분 안에 닿는 사람의 비율(%)
            out[k, g, 3] = 100 * w[np.isfinite(tt)].sum() / w.sum()      # 시간과 상관없이 닿는 사람의 비율(%)
            out[k, g, 4] = wmedian(tt, w)                                # 중앙값(분)
    return out


NETS = {s: Net(s) for s in STATES}
# (9주차) 조각마다 가장 가까운 강·운하(2주차 OSM 선)까지의 거리(m): 10_river_slope.py와 같은 계산. "강에 가까운 길부터" 끊기에 씁니다.
_riv = json.loads((RAW / "osm/rivers.json").read_text(encoding="utf-8"))
_rivers = gpd.GeoDataFrame(geometry=[LineString([(q["lon"], q["lat"]) for q in el["geometry"]]) for el in _riv["elements"] if el.get("geometry")], crs=4326).to_crs(UTM)
RIVER_DIST = {}
for s in STATES:
    _g = gpd.read_file(OUT_T / "network_states_segments.gpkg", layer=s if s != "D" else "D")
    assert len(_g) == NETS[s].E
    RIVER_DIST[s] = _rivers.sindex.nearest(_g.geometry.values, return_all=False, return_distance=True)[1]
w5 = pd.read_csv(OUT_T / "network_states.csv").set_index("state")        # 5주차가 저장한 상태별 요약표
for s in STATES:                                           # 아무것도 끊지 않은 상태가 5주차 표와 같은 값을 내는지 확인(같지 않으면 입력이 달라진 것이므로 멈춥니다)
    m0 = metrics(NETS[s].dist(np.ones(NETS[s].E, bool)))
    assert abs(m0[0, 0, 1] - w5.loc[s, "health_60min_%"]) < 0.11 and abs(m0[1, 0, 1] - w5.loc[s, "school_60min_%"]) < 0.11, s
print({s: (n.E, int(n.bridge.sum())) for s, n in NETS.items()}, "= (segments, bridges); uncut networks reproduce the week-5 table")


# %%
# [한국어 설명]  끊는 순서를 만드는 함수와 실행 함수.
#   "순서"란 길 조각 번호를 어떤 차례로 끊을지의 목록입니다. x% 단계에서는 이 목록의 앞쪽 x%를 뺀 네트워크로 접근성을 다시 계산합니다.
def importance(net):
    """'많이 쓰는 길부터' 방법의 점수: 각 조각 아래에(병원에서 먼 쪽에) 있는 사람 수. 끊지 않은 네트워크에서 한 번만 계산합니다."""
    # 가상 출발점(병원들)에서 모든 점까지 최단 경로를 구하면서, 각 점에 오는 직전 점(pred)도 함께 받습니다 → 최단 경로 나무
    dist, pred = dijkstra(net.matrix(np.ones(net.E, bool), 0), directed=False, indices=N_ALL, return_predecessors=True)
    sub = np.zeros(N_ALL + 1)                                           # sub[점] = 그 점과 그 아래(나무에서 더 먼 쪽)에 있는 사람 수
    np.add.at(sub, cell_node, np.where(np.isfinite(dist[cell_node]), pop, 0.0))   # 먼저 각 점에 붙은 칸의 인구를 더합니다(닿지 못하는 칸은 0)
    edge_load = {}                                                      # (점, 점) → 그 조각이 짊어진 사람 수
    for n in np.argsort(-np.where(np.isfinite(dist), dist, -1.0)):      # 병원에서 먼 점부터 차례로
        p = pred[n]                                                     # n으로 오는 최단 경로에서 바로 앞 점(부모)
        if not np.isfinite(dist[n]) or p < 0:                           # 닿지 못하는 점이나 출발점은 건너뜁니다
            continue
        sub[p] += sub[n]                                                # 자식 쪽 사람 수를 부모에게 더해 올립니다(먼 점부터 하므로 부모를 쓸 때는 이미 자식이 다 더해져 있음)
        edge_load[(min(n, p), max(n, p))] = sub[n]                      # n과 p를 잇는 조각이 n 쪽 전체를 책임집니다
    return np.array([edge_load.get((min(x, y), max(x, y)), 0.0) for x, y in zip(net.a, net.b)])   # 조각 순서대로 점수 배열


def run(s, method):
    """상태 s(P/Q/D)를 method 방법으로 0~100% 끊어 가며 지표를 계산합니다. 반환: [반복, 단계, 시설종류, 범위, 지표] 배열."""
    net = NETS[s]
    rng = np.random.default_rng(SEED)                                   # 같은 시작값 → 누가 돌려도 같은 끊는 순서
    if method == "important_first":
        load = importance(net)
        orders = [np.argsort(-(load + rng.random(net.E) * 1e-6))]       # 점수가 큰 조각부터. 같은 점수끼리는 아주 작은 난수로 순서를 가릅니다. 순서가 하나라 1번만 계산
    elif method == "cluster":
        inside = np.array([poly.contains(Point(x, y)) for x, y in net.mid]); pts = net.mid[inside]   # 연구 지역 안에 있는 조각의 중점들
        # 반복마다 무작위 중심을 하나 고르고, 그 중심에서 가까운 조각부터(원이 커지듯) 끊습니다 = 홍수·산사태처럼 한 곳에 몰린 피해
        orders = [np.argsort(np.hypot(net.mid[:, 0] - pts[c][0], net.mid[:, 1] - pts[c][1])) for c in (rng.integers(len(pts)) for _ in range(N_REP))]
    elif method == "random":
        orders = [rng.permutation(net.E) for _ in range(N_REP)]         # 조각 번호를 무작위로 섞은 순서 100개
    elif method == "river_first":                                       # (9주차) 강까지 50 m 띠가 가까운 조각부터, 같은 띠 안에서는 무작위
        band = np.floor(RIVER_DIST[s] / RIVER_BAND_M)
        orders = [np.lexsort((rng.random(net.E), band)) for _ in range(N_REP)]
    else:  # "bridges_first"
        orders = []
        for _ in range(N_REP):
            p = rng.permutation(net.E); orders.append(np.concatenate([p[net.bridge[p]], p[~net.bridge[p]]]))   # 섞은 뒤 다리를 앞으로 빼고 나머지를 뒤에 붙임
    ORDERS[(s, method)] = orders                                       # (9주차) 대표 실행(중앙값에 가장 가까운 순서)을 저장하려고 보관
    res = np.zeros((len(orders), len(STEPS), 2, len(GEOS), len(METRICS)))   # 결과를 담을 빈 배열
    for ri, order in enumerate(orders):
        rank = np.empty(net.E, int); rank[order] = np.arange(net.E)    # rank[조각] = 그 조각이 끊기는 차례
        for si, f in enumerate(STEPS):
            # f% 단계: 끊는 차례가 앞쪽 f%(=round(f/100 × 조각 수)개)에 드는 조각을 빼고 남긴 것으로 지표를 다시 계산
            res[ri, si] = metrics(net.dist(rank >= int(round(f / 100 * net.E))))
    return res


t0 = time.time()
RES, ORDERS = {}, {}                                                    # (상태, 방법) → 결과 배열, 끊는 순서들
for s in STATES:
    for m in (METHODS if s != "D" else ["random"]):                     # D는 확인용이라 무작위 끊기만
        RES[(s, m)] = run(s, m)
        print(f"{s} {m:16s} done ({time.time() - t0:4.0f} s)")

# 확인: D가 4주차의 무작위 곡선을 그대로 재현하는가 (같은 시작값, 같은 조각 순서)
if (PROC / "week4_tables/curves_long.csv").exists():      # 5주차 입력 묶음만 풀어 놓은 폴더(4주차를 돌리지 않음)에서는 이 확인을 건너뜁니다
    w4 = pd.read_csv(PROC / "week4_tables/curves_long.csv")
    ref = w4[(w4.variant == "D") & (w4.method == "random") & (w4.kind == "health") & (w4.place == "all") & (w4.metric == "within_60")].sort_values("cut_percent")["mean"].to_numpy()
    got = RES[("D", "random")][:, :, 0, 0, 1].mean(0)                   # 이번에 계산한 D의 병원 60분 안 비율 평균 곡선
    assert np.allclose(ref, got, atol=0.01), np.abs(ref - got).max()    # 0.01%p 안에서 같아야 합니다
    print("D reproduces the week-4 random curve (max difference %.4f)" % np.abs(ref - got).max())
else:
    print("week-4 tables not found in this folder: the check of D against week 4 is skipped")

# %% [markdown]
# ## Tables

# %%
# [한국어 설명]  결과 표 두 개를 저장합니다.
#   pre_event_curves_long.csv  : 상태·방법·시설종류·범위·끊은 비율·지표별로 반복 100번의 평균과 10%·90% 값
#   pre_event_collapse_summary.csv : 병원 60분 곡선이 기준값의 90%·75%·50%로 줄어드는 때, 가장 가파르게 줄어드는 구간
long = []
for (s, m), res in RES.items():
    mean, p10, p90 = res.mean(0), np.percentile(res, 10, axis=0), np.percentile(res, 90, axis=0)   # 반복 축(0번)에 대해 평균, 10번째, 90번째 백분위
    for si, f in enumerate(STEPS):
        for k, kind in enumerate(KINDS):
            for g, geo in enumerate(GEOS):
                for i, met in enumerate(METRICS):
                    long.append((s, m, kind, geo, f, met, mean[si, k, g, i], p10[si, k, g, i], p90[si, k, g, i]))
long = pd.DataFrame(long, columns=["state", "method", "kind", "place", "cut_percent", "metric", "mean", "p10", "p90"])
long[long.state != "D"].to_csv(OUT_T / "pre_event_curves_long.csv", index=False, float_format="%.3f")   # D는 확인용이므로 저장하지 않습니다

# (9주차) 대표 실행: 반복마다의 병원 60분 곡선(전체 인구)이 단계별 중앙값 곡선에 가장 가까운(평균 절대 차이가 가장 작은) 반복. 지도의 예시로 씁니다(07_make_web_data.py).
REP = {}
for (s, m), res in RES.items():
    if s == "D":
        continue
    y = res[:, :, 0, 0, 1]                                               # [반복, 단계] 병원 60분 안 비율
    k = int(np.abs(y - np.median(y, axis=0)).mean(axis=1).argmin())
    REP[f"{s}_{m}"] = np.asarray(ORDERS[(s, m)][k]); REP[f"{s}_{m}_draw"] = np.array(k)
np.savez_compressed(OUT_T / "representative_orders.npz", **REP)
print("representative (median) draws:", {k: int(v) for k, v in REP.items() if k.endswith("_draw")})


def first_below(f, y, level):
    """곡선 y(끊은 비율 f에 대한 값)가 처음으로 level 이하가 되는 끊은 비율을 두 점 사이 직선 보간으로 구합니다. 끝까지 안 내려가면 NaN."""
    below = np.where(y <= level)[0]
    if len(below) == 0:
        return np.nan
    j = below[0]                                                         # 처음 level 이하가 된 단계
    return float(f[0]) if j == 0 else float(f[j - 1] + (y[j - 1] - level) / (y[j - 1] - y[j]) * (f[j] - f[j - 1]))   # 직전 단계와 이번 단계 사이에서 level을 지나는 지점


rows, SPAN = [], int(round(10 / (STEPS[1] - STEPS[0])))                 # SPAN: 끊은 비율 10%포인트에 해당하는 단계 수(= 4단계)
for (s, m), res in RES.items():
    if s == "D":
        continue
    mean = res.mean(0)                                                   # 반복 평균: [단계, 시설종류, 범위, 지표]
    for k, kind in enumerate(KINDS):
        for g, geo in enumerate(GEOS):
            y = mean[:, k, g, THRESH.index(HEADLINE)]; b0 = y[0]        # 60분 안 비율의 곡선 y와 끊기 전 값 b0
            drops = (y[:-SPAN] - y[SPAN:]) / b0 * 100                    # 10%포인트 구간마다 기준값의 몇 %를 잃었는가
            j = int(drops.argmax())                                      # 가장 많이 잃은 구간의 시작 단계
            rows.append({"state": s, "method": m, "kind": kind, "place": geo, "baseline_%": round(b0, 1),
                         "cut_at_90%_of_baseline": first_below(STEPS, y, 0.9 * b0), "cut_at_75%_of_baseline": first_below(STEPS, y, 0.75 * b0), "cut_at_50%_of_baseline": first_below(STEPS, y, 0.5 * b0),
                         "largest_10pt_loss_%_of_baseline": round(float(drops[j]), 1), "largest_loss_between_cut_%": f"{STEPS[j]:g}-{STEPS[j + SPAN]:g}"})
summary = pd.DataFrame(rows).round(1)
summary.to_csv(OUT_T / "pre_event_collapse_summary.csv", index=False)
pd.DataFrame(rows).round(2).to_csv(OUT_T / "pre_event_collapse_summary_2dp.csv", index=False)   # 같은 표를 소수 둘째 자리까지 (수업 자료용)
print(summary[(summary.place == "all") & (summary.kind == "health")].to_string(index=False))   # 화면에는 전체 인구·병원 기준만 보여 줍니다

# %% [markdown]
# ## Figure: random cuts on the pre-event (P) and post-event (Q) networks

# %%
# [한국어 설명]  그림 4: 무작위로 끊을 때 홍수 이전(P, 초록)과 홍수 이후(Q, 빨강)의 60분 안 접근 비율. 띠는 반복 100번의 10~90% 범위.
fig, axs = plt.subplots(1, 2, figsize=(12.5, 4.8), sharey=True)         # 왼쪽 병원, 오른쪽 학교. 세로축은 공유
for k, (ax, kind) in enumerate(zip(axs, KINDS)):
    for s, c in (("P", "#1e8c80"), ("Q", "#c0392b")):
        res = RES[(s, "random")][:, :, k, 0, THRESH.index(HEADLINE)]     # [반복, 단계]: 전체 인구, 60분 안 비율
        ax.plot(STEPS, res.mean(0), color=c, lw=2.4, label=f"{s}"); ax.fill_between(STEPS, np.percentile(res, 10, axis=0), np.percentile(res, 90, axis=0), color=c, alpha=0.15)   # 평균선과 10~90% 띠
    ax.set_title(f"nearest {kind}: people within {HEADLINE} min, random cuts"); ax.set_xlabel("segments cut (%)"); ax.grid(alpha=0.3); ax.set_ylim(0, 100)
axs[0].set_ylabel("share of people (%)"); axs[0].legend()
fig.tight_layout(); fig.savefig(OUT_F / "fig4_pre_event_curves.png", dpi=140); plt.close(fig)
print(f"done in {time.time() - t0:.0f} s")
