# %% [markdown]
# # Week 7 (Step 7): do the conclusions survive other assumptions?
#
# Weeks 3-5b used assumed speeds (road 25, track 12, trail 4 km/h; walking leg 4 km/h) and one time limit (60 minutes). Nobody measured them. Here every speed is changed on its own and
# in two combinations (pessimistic, optimistic), the cutting simulation of week 5b is repeated on the pre-flood (P) and post-flood (Q) networks, and the week-5 comparison of the flood with random
# cuts is repeated. The question is which conclusions stay the same.
#
# Two facts keep the design small:
# * Changing **all** speeds by the same factor is exactly the same as changing the time limit (2x slower, 60 min = 30 min at the old speeds), so the time limits 30/60/120 min already cover it.
# * The order of the random, bridges-first and clustered cuts does not depend on speeds, so it is drawn once (same seed as week 5b); only "most-used first" is recomputed for each scenario.
#
# Conclusions tested (the criteria were written down before looking at the results and are applied unchanged to hospitals and schools, at 30, 60 and 120 minutes):
# * **C1 S-shape**: with random cuts the steepest 10-point loss of the 60-minute curve starts at a cut of at least 5% (the curve is flat at first, then falls).
# * **C2 order of methods**: most-used-first needs less than half of the cut that random needs to halve access, clustered needs more than random.
# * **C3 bridges are not special**: the cut that halves access when bridges are cut first is within 20% of the random value.
# * **C4 flood**: the post-flood value lies inside the 10-90% range of the same number of random cuts from P (week-5 test, all four measures).
# * **C5 where**: the two upper municipalities (Uttargaya, Gosaikunda) lose the most 60-minute hospital access between P and Q.
#
# Run `04_actual_event.py` and `06_simulation_pre_event.py` first. Output: `data/processed/week7_tables/sensitivity_*.csv`, `docs/week7/fig1-3`.

# %%
# [한국어 설명]  7주차: 가정(속도·시간 기준)을 바꿔도 결론이 같은가?
#   3~5b주차는 가정한 속도(도로 25·트랙 12·샛길 4 km/h, 걷기 4 km/h)와 60분 기준 하나만 썼습니다. 여기서는 속도를 하나씩 바꾸고, 나쁜 쪽·좋은 쪽 조합도 만들어
#   5b주차의 끊기 시뮬레이션과 5주차의 "홍수 vs 같은 수 무작위 끊김" 비교를 다시 합니다. 모든 속도를 같은 비율로 바꾸는 것은 시간 기준을 바꾸는 것과 수학적으로 같으므로
#   (2배 느리면 60분 = 예전 속도의 30분) 30·60·120분 기준이 그것을 이미 덮습니다. 무작위·다리부터·몰아서 끊는 순서는 속도와 상관없으므로 한 번만 뽑고(5b와 같은 난수),
#   "많이 쓰는 길부터"만 시나리오마다 다시 계산합니다. 결론 다섯 개(C1~C5)는 결과를 보기 전에 판정 기준을 적어 두었습니다.
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from multiprocessing import get_context
from pathlib import Path

import geopandas as gpd
import matplotlib

if "ipykernel" not in sys.modules:            # 노트북이 아닌 일반 스크립트로 돌릴 때는 그림을 파일로만 저장하는 모드로 바꿉니다
    matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import dijkstra
from shapely.geometry import Point

ROOT = Path(__file__).resolve().parents[1] if "__file__" in globals() else Path("breaking-point").resolve()
RAW, PROC = ROOT / "data/raw", ROOT / "data/processed"
IN_T, OUT_T, OUT_F = PROC / "week5_tables", PROC / "week7_tables", ROOT / "docs/week7"
N_CUT = int(pd.read_csv(IN_T / "event_vs_random.csv")["segments_cut"].iloc[0])   # segments the flood removed from P (241 in week 5)
for p in (OUT_T, OUT_F):
    p.mkdir(parents=True, exist_ok=True)
UTM = 32645
N_REP = 100                                               # 5b주차와 같은 반복 횟수
N_REP_EVENT = 200                                         # 5주차(홍수 vs 무작위)와 같은 반복 횟수
SEED = 20261017                                           # 5b주차와 같은 난수 시작값 → 기준 시나리오가 5b 결과를 그대로 재현해야 합니다
SEED_EVENT = 20261022                                     # 5주차 난수 시작값
N_WORKERS = 4                                             # 동시에 돌리는 프로세스 수(공용 서버라 적게)
STEPS = np.round(np.arange(0, 100.01, 2.5), 1)            # 끊는 비율 41단계
THRESH = [30, 60, 120]
HEADLINE = 60
STATES = ["P", "Q"]
METHODS = ["random", "bridges_first", "cluster", "important_first"]
KINDS = ["health", "school"]
V0 = {"road": 25.0, "track": 12.0, "trail": 4.0}          # 3~5b주차에서 가정한 속도(km/h)
WALK0 = 4.0                                               # 칸·시설에서 가장 가까운 점까지 걷는 속도(km/h)
# 시나리오: 한 번에 하나씩 바꾸고, 마지막 둘은 조합(나쁜 쪽·좋은 쪽). uniform_10은 "도로·샛길 구분 없이 모두 10 km/h"입니다.
SCEN = {
    "base": dict(road=25, track=12, trail=4, walk=4),
    "road_15": dict(road=15, track=12, trail=4, walk=4), "road_40": dict(road=40, track=12, trail=4, walk=4),
    "track_6": dict(road=25, track=6, trail=4, walk=4), "track_20": dict(road=25, track=20, trail=4, walk=4),
    "trail_2.5": dict(road=25, track=12, trail=2.5, walk=4), "trail_6": dict(road=25, track=12, trail=6, walk=4),
    "walk_3": dict(road=25, track=12, trail=4, walk=3), "walk_5": dict(road=25, track=12, trail=4, walk=5),
    "uniform_10": dict(road=10, track=10, trail=10, walk=4),
    "pessimistic": dict(road=15, track=8, trail=2.5, walk=3), "optimistic": dict(road=40, track=20, trail=5.5, walk=5),
    # 칸을 길에 붙이는 규칙: 현재는 가장 가까운 점 하나. attach=R이면 칸은 반경 R(m) 안의 모든 점(과 원래 점) 중 가장 빨리 병원에 닿는 점으로 걸어갈 수 있습니다(직선 걷기).
    "attach_500": dict(road=25, track=12, trail=4, walk=4, attach=500), "attach_1000": dict(road=25, track=12, trail=4, walk=4, attach=1000),
}
# .npz는 배열을 읽을 때마다 파일에서 가져오므로, fork한 여러 프로세스가 같은 파일 위치를 공유해 압축 해제가 깨집니다 → 시작할 때 전부 메모리로 읽어 둡니다.
Z = {k: v for k, v in np.load(IN_T / "network_states_arrays.npz", allow_pickle=False).items()}
N_ALL = int(Z["N_ALL"])
cell_node, cell_leg0, pop, muni = Z["cell_node"], Z["cell_leg"], Z["pop"], Z["muni"]
FB, FL0 = [Z["fb0"], Z["fb1"]], [Z["fl0"], Z["fl1"]]
MUNIS = ("Bidur", "Kalika", "Uttargaya", "Gosaikunda")
GEOS = {"all": np.ones(len(pop), bool), **{m: muni == m for m in MUNIS}}
METRICS = [f"within_{t}" for t in THRESH] + ["reachable", "median_min"]
poly = gpd.read_file(RAW / "boundary/corridor_boundary.geojson").to_crs(UTM).geometry.union_all()
_nodes = gpd.read_file(PROC / "network_study_area.gpkg", layer="nodes"); NODE_XY = np.column_stack([_nodes.geometry.x, _nodes.geometry.y])   # 원래 점 6,615개의 좌표(P에서 복원 때 생긴 새 점 320개는 좌표가 없어 후보에서 빠짐)
_cells = gpd.read_file(PROC / "access_baseline.gpkg", layer="cells"); CELL_XY = np.column_stack([_cells.geometry.x, _cells.geometry.y])

# 조각마다 속도 분류(road/track/trail)를 되찾습니다: 04번은 시간 = 길이/속도로 만들었으므로, 모양의 길이와 시간에서 유효 속도를 거꾸로 구해 가장 가까운 분류로 정합니다
# (P·Q에서는 오차가 정확히 0임을 확인함).
CLS = {}
for s in STATES:
    g = gpd.read_file(IN_T / "network_states_segments.gpkg", layer=s)
    v_eff = g.geometry.length.to_numpy() / 1000 / (np.maximum(Z[f"{s}_t"], 1e-9) / 60)
    names = np.array(list(V0)); ref = np.array(list(V0.values()))
    pick = np.abs(np.log(v_eff[:, None] / ref[None, :])).argmin(1)
    assert np.abs(v_eff / ref[pick] - 1).max() < 0.01, s          # 분류가 모호한 조각이 없어야 합니다
    CLS[s] = names[pick]


class Ctx:
    """한 시나리오: 조각별 시간(속도 분류별 비율로 바꾼 것)과 걷는 구간 시간을 담고, 최단 시간·지표를 계산합니다."""

    def __init__(self, name, dedup=True):
        v = SCEN[name]; self.name = name; self.dedup = dedup
        self.cell_leg = cell_leg0 * WALK0 / v["walk"]
        self.FL = [x * WALK0 / v["walk"] for x in FL0]
        self.t = {s: np.maximum(Z[f"{s}_t"] * np.array([V0[c] / v[c] for c in CLS[s]]), 1e-9) for s in STATES}   # 새 속도에서의 조각 시간(분)
        self.cand = None
        if v.get("attach", 0) > 0:                          # 칸마다 반경 안의 점들(+원래 점)과 그 점까지 직선으로 걷는 시간을 미리 만들어 둡니다(모자라는 자리는 걷는 시간 무한대)
            R = v["attach"]; lists = []
            for i in range(len(pop)):
                dd = np.hypot(NODE_XY[:, 0] - CELL_XY[i, 0], NODE_XY[:, 1] - CELL_XY[i, 1]); idx = np.where(dd <= R)[0]
                lists.append((np.concatenate([[cell_node[i]], idx]), np.concatenate([[self.cell_leg[i]], dd[idx] / 1000 / v["walk"] * 60])))
            K = max(len(x[0]) for x in lists); self.cand = np.zeros((len(pop), K), int); self.leg = np.full((len(pop), K), np.inf)
            for i, (ix, lg) in enumerate(lists):
                self.cand[i, :len(ix)] = ix; self.leg[i, :len(ix)] = lg

    def matrix(self, s, keep, k):
        src = np.full(len(FB[k]), N_ALL)
        a, b, t = Z[f"{s}_a"], Z[f"{s}_b"], self.t[s]
        r = np.concatenate([a[keep], src]); c = np.concatenate([b[keep], FB[k]]); w = np.concatenate([t[keep], np.maximum(self.FL[k], 1e-9)])
        if self.dedup:                                       # 같은 두 점을 잇는 조각이 여럿이면 가장 빠른 것만 남깁니다(scipy는 같은 칸의 값을 합산해 버립니다; P에 그런 쌍이 16개 있음)
            lo, hi = np.minimum(r, c), np.maximum(r, c); key = lo.astype(np.int64) * (N_ALL + 1) + hi
            o = np.lexsort((w, key)); ks = key[o]; sel = o[np.r_[True, ks[1:] != ks[:-1]]]
            r, c, w = lo[sel], hi[sel], w[sel]
        return csr_matrix((np.concatenate([w, w]), (np.concatenate([r, c]), np.concatenate([c, r]))), shape=(N_ALL + 1, N_ALL + 1))

    def dist(self, s, keep):
        return np.vstack([dijkstra(self.matrix(s, keep, k), directed=False, indices=N_ALL) for k in range(2)])

    def times(self, d):
        """칸별 시간 [시설종류, 칸] = 점까지 최단 시간 + 걷는 시간."""
        if self.cand is not None:                           # 칸은 후보 점들 중 (그 점까지 최단 시간 + 걷는 시간)이 가장 작은 점을 씁니다
            return np.vstack([(d[k][self.cand] + self.leg).min(axis=1) for k in range(2)])
        return np.vstack([d[k][cell_node] + self.cell_leg for k in range(2)])

    def metrics(self, d):
        out = np.full((2, len(GEOS), len(METRICS)), np.nan)
        tt_all = self.times(d)
        for k in range(2):
            for g, (_, mask) in enumerate(GEOS.items()):
                w, tt = pop[mask], tt_all[k][mask]
                for i, th in enumerate(THRESH):
                    out[k, g, i] = 100 * w[tt <= th].sum() / w.sum()
                out[k, g, 3] = 100 * w[np.isfinite(tt)].sum() / w.sum()
                ok = np.isfinite(tt)
                if ok.any():
                    o = np.argsort(tt[ok]); cw = np.cumsum(w[ok][o]) / w.sum()
                    out[k, g, 4] = float(tt[ok][o][np.searchsorted(cw, 0.5)]) if cw[-1] >= 0.5 else np.nan
        return out

    def importance(self, s):
        """'많이 쓰는 길부터'의 점수(06번과 같은 방식): 각 조각 아래(병원에서 먼 쪽)에 있는 사람 수. 시간이 바뀌면 최단 경로 나무가 바뀌므로 시나리오마다 다시 계산합니다."""
        a, b = Z[f"{s}_a"], Z[f"{s}_b"]
        dist, pred = dijkstra(self.matrix(s, np.ones(len(a), bool), 0), directed=False, indices=N_ALL, return_predecessors=True)
        sub = np.zeros(N_ALL + 1)
        np.add.at(sub, cell_node, np.where(np.isfinite(dist[cell_node]), pop, 0.0))
        edge_load = {}
        for n in np.argsort(-np.where(np.isfinite(dist), dist, -1.0)):
            p = pred[n]
            if not np.isfinite(dist[n]) or p < 0:
                continue
            sub[p] += sub[n]
            edge_load[(min(n, p), max(n, p))] = sub[n]
        return np.array([edge_load.get((min(x, y), max(x, y)), 0.0) for x, y in zip(a, b)])


# 속도와 상관없는 끊는 순서(무작위·다리부터·몰아서)는 5b주차와 같은 난수로 한 번만 뽑아 모든 시나리오가 같이 씁니다.
ORDERS = {}
for s in STATES:
    E = len(Z[f"{s}_a"]); bridge, mid = Z[f"{s}_bridge"], Z[f"{s}_mid"]
    rng = np.random.default_rng(SEED); ORDERS[(s, "random")] = [rng.permutation(E) for _ in range(N_REP)]
    rng = np.random.default_rng(SEED); ob = []
    for _ in range(N_REP):
        p = rng.permutation(E); ob.append(np.concatenate([p[bridge[p]], p[~bridge[p]]]))
    ORDERS[(s, "bridges_first")] = ob
    rng = np.random.default_rng(SEED)
    inside = np.array([poly.contains(Point(x, y)) for x, y in mid]); pts = mid[inside]
    ORDERS[(s, "cluster")] = [np.argsort(np.hypot(mid[:, 0] - pts[c][0], mid[:, 1] - pts[c][1])) for c in (rng.integers(len(pts)) for _ in range(N_REP))]


def run_task(args):
    """(시나리오, 상태, 방법) 하나를 0~100% 끊어 가며 지표를 계산하고 반복 평균·10%·90%를 돌려줍니다. 배열: [단계, 시설종류, 범위, 지표]."""
    name, s, method, dedup = args
    ctx = Ctx(name, dedup); E = len(Z[f"{s}_a"])
    if method == "important_first":
        rng = np.random.default_rng(SEED)
        orders = [np.argsort(-(ctx.importance(s) + rng.random(E) * 1e-6))]
    else:
        orders = ORDERS[(s, method)]
    res = np.zeros((len(orders), len(STEPS), 2, len(GEOS), len(METRICS)))
    for ri, order in enumerate(orders):
        rank = np.empty(E, int); rank[order] = np.arange(E)
        for si, f in enumerate(STEPS):
            res[ri, si] = ctx.metrics(ctx.dist(s, rank >= int(round(f / 100 * E))))
    return args, res.mean(0), np.percentile(res, 10, axis=0), np.percentile(res, 90, axis=0)


MEASURES = [(f"{kind} {what}", k, mi) for k, kind in enumerate(KINDS) for what, mi in (("within 30 min", 0), ("within 60 min", 1), ("within 120 min", 2), ("reached at all", 3))]   # 지표 8개


def event_task(args):
    """5주차의 비교를 이 시나리오에서 다시: P에서 241조각을 무작위로 끊은 200번의 값 vs 홍수 후(Q)의 값. 지표 8개(병원·학교 × 30·60·120분·닿음). 5주차의 네 지표가 그 안에 있습니다."""
    name, dedup = args
    ctx = Ctx(name, dedup); E = len(Z["P_a"])
    n_cut = N_CUT                                            # 5주차 표의 홍수 조각 수 (5주차: 되살린 길 233 + 떠내려간 다리 조각 8 = 241)
    rng = np.random.default_rng(SEED_EVENT)
    draws = []
    for _ in range(N_REP_EVENT):
        keep = np.ones(E, bool); keep[rng.choice(E, n_cut, replace=False)] = False
        m = ctx.metrics(ctx.dist("P", keep))[:, 0, :]        # [시설종류, 지표] 전체 인구
        draws.append([m[k, mi] for _, k, mi in MEASURES])
    mq = ctx.metrics(ctx.dist("Q", np.ones(len(Z["Q_a"]), bool)))[:, 0, :]
    mp = ctx.metrics(ctx.dist("P", np.ones(E, bool)))[:, 0, :]
    d = np.array(draws)
    return [dict(scenario=name, metric=label, P=mp[k, mi], Q=mq[k, mi], random_mean=d[:, j].mean(), random_p10=np.percentile(d[:, j], 10), random_p90=np.percentile(d[:, j], 90),
                 share_of_draws_below_Q_pct=100 * (d[:, j] < mq[k, mi]).mean()) for j, (label, k, mi) in enumerate(MEASURES)]


def first_below(f, y, level):
    below = np.where(y <= level)[0]
    if len(below) == 0:
        return np.nan
    j = below[0]
    return float(f[0]) if j == 0 else float(f[j - 1] + (y[j - 1] - level) / (y[j - 1] - y[j]) * (f[j] - f[j - 1]))


# %%
# [한국어 설명]  실행. 먼저 "옛 방식"(같은 두 점을 잇는 조각의 시간을 합산하던 5b주차 코드 그대로)으로 기준 시나리오만 돌려 5b·5주차 표가 그대로 재현되는지 확인하고(이 스크립트가
#   같은 계산이라는 증거), 이어서 "고친 방식"(그런 쌍은 가장 빠른 조각만)으로 시나리오 12개 × 상태 2개 × 방법 4개 = 96개 작업을 4개 프로세스로 돌립니다.
#   두 방식의 차이는 sensitivity_dedup_effect.csv에 남깁니다(P에만 해당: 복원한 길이 기존 길과 나란히 놓인 쌍 16개).
def execute(names, dedup):
    tasks = [(n, s, m, dedup) for n in names for s in STATES for m in METHODS]
    out = {}
    with ProcessPoolExecutor(N_WORKERS, mp_context=get_context("fork")) as ex:
        for i, (key, mean, p10, p90) in enumerate(ex.map(run_task, tasks, chunksize=1)):
            out[key[:3]] = (mean, p10, p90)
            if (i + 1) % 12 == 0:
                print(f"  {i + 1}/{len(tasks)} tasks ({time.time() - t0:.0f} s)", flush=True)
        evt = [r for rows in ex.map(event_task, [(n, dedup) for n in names]) for r in rows]
    return out, evt


if __name__ == "__main__" or "ipykernel" in sys.modules:
    t0 = time.time()
    OUT0, EVT0 = execute(["base"], False)                            # 옛 방식(합산), 기준 시나리오만
    # 검증: 옛 방식의 기준 시나리오는 5b주차의 곡선(pre_event_curves_long.csv)·5주차의 홍수 비교 표(event_vs_random_2dp.csv)와 같아야 합니다.
    ref = pd.read_csv(IN_T / "pre_event_curves_long.csv")
    worst = 0.0
    for (n, s, m), (mean, p10, p90) in OUT0.items():
        for k, kind in enumerate(KINDS):
            for i, met in enumerate(METRICS[:4]):
                r = ref[(ref.state == s) & (ref.method == m) & (ref.kind == kind) & (ref.place == "all") & (ref.metric == met)].sort_values("cut_percent")
                worst = max(worst, np.abs(r["mean"].to_numpy() - mean[:, k, 0, i]).max(), np.abs(r["p10"].to_numpy() - p10[:, k, 0, i]).max(), np.abs(r["p90"].to_numpy() - p90[:, k, 0, i]).max())
    assert worst < 0.0015, worst                                      # 5b 표는 소수 셋째 자리까지 저장됨
    print(f"legacy (summing) base scenario reproduces the week-5b curves (max difference {worst:.4f} points)")
    ev2 = pd.read_csv(IN_T / "event_vs_random_2dp.csv").set_index("metric")
    evb = pd.DataFrame(EVT0).set_index("metric")
    for met in ev2.index:                                            # 5주차 표에 있는 네 지표만 비교(이 스크립트는 30·120분 지표도 더 계산함)
        assert abs(evb.loc[met, "Q"] - ev2.loc[met, "post_event_Q"]) < 0.006 and abs(evb.loc[met, "random_mean"] - ev2.loc[met, "same_number_random_mean"]) < 0.006, met
    print("legacy (summing) base scenario reproduces the week-5 flood-vs-random table")
    OUT, EVT = execute(list(SCEN), True)                              # 고친 방식(가장 빠른 조각), 모든 시나리오
    print(f"all done ({time.time() - t0:.0f} s)")

    # 두 방식의 차이(기준 시나리오): 끊기 전 값, 절반 지점, 홍수 비교
    eff = []
    for (n, s, m), (mean0, _, _) in OUT0.items():
        mean1 = OUT[(n, s, m)][0]
        for k, kind in enumerate(KINDS):
            for i, th in enumerate(THRESH):
                y0, y1 = mean0[:, k, 0, i], mean1[:, k, 0, i]
                eff.append(dict(state=s, method=m, kind=kind, threshold_min=th, uncut_summing=y0[0], uncut_min=y1[0], half_cut_summing=first_below(STEPS, y0, 0.5 * y0[0]), half_cut_min=first_below(STEPS, y1, 0.5 * y1[0]),
                                max_abs_curve_difference=float(np.abs(y0 - y1).max())))
    pd.DataFrame(eff).round(3).to_csv(OUT_T / "sensitivity_dedup_effect.csv", index=False)
    e0 = pd.DataFrame(EVT0).set_index("metric"); e1 = pd.DataFrame(EVT); e1 = e1[e1.scenario == "base"].set_index("metric")
    pd.concat({"summing": e0.drop(columns="scenario"), "min": e1.drop(columns="scenario")}, axis=1).round(3).to_csv(OUT_T / "sensitivity_dedup_effect_event.csv")

    # %%
    # [한국어 설명]  결과 표 저장. (1) 곡선(전체 인구) (2) 끊기 전 값 (3) 절반 지점·가장 가파른 구간 (4) 홍수 vs 무작위 (5) 지자체별 손실 (6) 결론 판정.
    curves, uncut, halves = [], [], []
    for (n, s, m), (mean, p10, p90) in OUT.items():
        for k, kind in enumerate(KINDS):
            for i, met in enumerate(METRICS[:4]):
                for si, f in enumerate(STEPS):
                    curves.append((n, s, m, kind, met, f, mean[si, k, 0, i], p10[si, k, 0, i], p90[si, k, 0, i]))
            for i, th in enumerate(THRESH):
                y = mean[:, k, 0, i]; b0 = y[0]
                drops = (y[:-4] - y[4:]) / b0 * 100; j = int(drops.argmax())
                halves.append(dict(scenario=n, state=s, method=m, kind=kind, threshold_min=th, uncut_pct=b0, half_cut_pct=first_below(STEPS, y, 0.5 * b0),
                                   cut_at_75pct_of_uncut=first_below(STEPS, y, 0.75 * b0), steepest_10pt_start=float(STEPS[j]), steepest_10pt_loss_pct_of_uncut=float(drops[j])))
    pd.DataFrame(curves, columns=["scenario", "state", "method", "kind", "metric", "cut_percent", "mean", "p10", "p90"]).to_csv(OUT_T / "sensitivity_curves_long.csv", index=False, float_format="%.3f")
    H = pd.DataFrame(halves); H.round(2).to_csv(OUT_T / "sensitivity_halfpoints.csv", index=False)
    for n in SCEN:                                                    # 끊기 전(0%) 값: 방법과 상관없이 같으므로 random의 첫 단계를 씁니다
        for s in STATES:
            mean = OUT[(n, s, "random")][0]
            for k, kind in enumerate(KINDS):
                for g, geo in enumerate(GEOS):
                    for i, met in enumerate(METRICS):
                        uncut.append((n, s, kind, geo, met, mean[0, k, g, i]))
    U = pd.DataFrame(uncut, columns=["scenario", "state", "kind", "place", "metric", "value"]); U.round(2).to_csv(OUT_T / "sensitivity_uncut.csv", index=False)
    EV = pd.DataFrame(EVT); EV["Q_inside_10_90"] = (EV.Q >= EV.random_p10) & (EV.Q <= EV.random_p90); EV.round(2).to_csv(OUT_T / "sensitivity_event_vs_random.csv", index=False)

    # %%
    # [한국어 설명]  결론 C1~C5 판정(기준은 위 설명에 미리 적어 둔 대로, 모든 시나리오·상태에 같은 기준). C1~C3은 병원·학교 × 30·60·120분 기준마다, C4는 지표 8개 모두, C5는 60분 병원·학교.
    rows = []
    for n in SCEN:
        for s in STATES:
            for kind in KINDS:
                for th in THRESH:
                    h = H[(H.scenario == n) & (H.state == s) & (H.kind == kind) & (H.threshold_min == th)].set_index("method")
                    rnd, br, cl, im = h.loc["random", "half_cut_pct"], h.loc["bridges_first", "half_cut_pct"], h.loc["cluster", "half_cut_pct"], h.loc["important_first", "half_cut_pct"]
                    rows.append(dict(scenario=n, state=s, kind=kind, threshold_min=th, half_random=rnd, half_bridges_first=br, half_cluster=cl, half_important_first=im,
                                     C1_s_shape=bool(h.loc["random", "steepest_10pt_start"] >= 5), steepest_start=float(h.loc["random", "steepest_10pt_start"]),
                                     C2_order=bool(im < 0.5 * rnd and cl > rnd), C3_bridges_not_special=bool(0.8 <= br / rnd <= 1.2), bridges_over_random=br / rnd))
    C = pd.DataFrame(rows)
    C.round(2).to_csv(OUT_T / "sensitivity_conclusions.csv", index=False)
    ev_ok = EV.groupby("scenario").Q_inside_10_90.all()                                       # C4: 시나리오마다 8개 지표 모두 범위 안인가
    ev60 = EV[EV.metric.isin(["health within 60 min", "school within 60 min", "health reached at all", "school reached at all"])].groupby("scenario").Q_inside_10_90.all()   # 5주차의 네 지표만
    ml = []
    for n in SCEN:
        for kind in KINDS:
            up = U[(U.scenario == n) & (U.kind == kind) & (U.metric == "within_60")]
            for g in MUNIS:
                p_, q_ = up[(up.state == "P") & (up.place == g)].value.iloc[0], up[(up.state == "Q") & (up.place == g)].value.iloc[0]
                ml.append(dict(scenario=n, kind=kind, place=g, P=p_, Q=q_, loss_points=p_ - q_))
    ML = pd.DataFrame(ml); ML.round(2).to_csv(OUT_T / "sensitivity_municipality_loss.csv", index=False)
    top2 = ML.sort_values(["scenario", "kind", "loss_points"], ascending=[True, True, False]).groupby(["scenario", "kind"]).head(2).groupby(["scenario", "kind"]).place.apply(lambda x: set(x) == {"Uttargaya", "Gosaikunda"})
    print(f"C1-C3: number of (scenario x state) cases in which the criterion holds, out of {2 * len(SCEN)}")
    print(C.groupby(["kind", "threshold_min"])[["C1_s_shape", "C2_order", "C3_bridges_not_special"]].sum().to_string())
    print("\nC4 flood inside the random 10-90% band: week-5 four measures in", int(ev60.sum()), "of", len(ev60), "scenarios; all eight measures in", int(ev_ok.sum()), "of", len(ev_ok))
    print("C5 the two upper municipalities lose most (60 min):", top2.groupby("kind").sum().to_dict(), "of", len(SCEN), "scenarios each")
    print("\ncases that fail C1-C3:\n", C[~(C.C1_s_shape & C.C2_order & C.C3_bridges_not_special)][["scenario", "state", "kind", "threshold_min", "C1_s_shape", "steepest_start", "C2_order", "C3_bridges_not_special"]].to_string(index=False))

    # %%
    # [한국어 설명]  그림 3장: (1) 절반 지점이 시나리오마다 얼마나 움직이는가(방법별) (2) 홍수 vs 무작위 범위를 시나리오마다 (3) 무작위 끊김 곡선을 시나리오마다 겹쳐 그림(끊기 전 값 = 100으로 맞춤).
    col = {"random": "#586A70", "bridges_first": "#3B3B98", "cluster": "#E8833A", "important_first": "#D62828"}
    names = list(SCEN)
    fig, axs = plt.subplots(1, 2, figsize=(13, 5.2), sharey=True)
    for ax, s in zip(axs, STATES):
        for m in METHODS:
            h = H[(H.state == s) & (H.method == m) & (H.kind == "health") & (H.threshold_min == HEADLINE)].set_index("scenario").loc[names]
            ax.scatter(h.half_cut_pct, range(len(names)), color=col[m], label=m, s=45, zorder=3)
        ax.set_yticks(range(len(names))); ax.set_yticklabels(names); ax.invert_yaxis(); ax.grid(alpha=0.3); ax.set_xscale("log")
        ax.set_title(f"{'pre-flood (P)' if s == 'P' else 'post-flood (Q)'}: cut that halves 60-min hospital access"); ax.set_xlabel("segments cut (%), log scale")
    fig.legend(*axs[0].get_legend_handles_labels(), loc="lower center", ncol=4, fontsize=10, frameon=False)
    fig.tight_layout(rect=(0, 0.06, 1, 1)); fig.savefig(OUT_F / "fig1_halfpoints_by_scenario.png", dpi=150); plt.close(fig)

    fig, ax = plt.subplots(figsize=(8.5, 5.6))
    e = EV[EV.metric == "health within 60 min"].set_index("scenario").loc[names]
    ax.hlines(range(len(names)), e.random_p10, e.random_p90, color="#9CA3AF", lw=6, label="random cuts, 10-90%")
    ax.scatter(e.random_mean, range(len(names)), color="#586A70", s=30, zorder=3, label="random mean")
    ax.scatter(e.Q, range(len(names)), color="#D62828", s=55, marker="D", zorder=4, label="post-flood (Q)")
    ax.set_yticks(range(len(names))); ax.set_yticklabels(names); ax.invert_yaxis(); ax.grid(alpha=0.3); ax.legend(loc="lower left", fontsize=9)
    ax.set_xlabel("people within 60 min of a hospital/clinic (%)"); ax.set_title(f"The flood against {N_CUT} random cuts from P, by scenario")
    fig.tight_layout(); fig.savefig(OUT_F / "fig2_flood_vs_random_by_scenario.png", dpi=150); plt.close(fig)

    cv = pd.DataFrame(curves, columns=["scenario", "state", "method", "kind", "metric", "cut_percent", "mean", "p10", "p90"])
    fig, axs = plt.subplots(1, 2, figsize=(12, 4.8), sharey=True)
    for ax, s in zip(axs, STATES):
        for n in names:
            c = cv[(cv.scenario == n) & (cv.state == s) & (cv.method == "random") & (cv.kind == "health") & (cv.metric == "within_60")].sort_values("cut_percent")
            ax.plot(c.cut_percent, 100 * c["mean"] / c["mean"].iloc[0], color="#0F4C81" if n == "base" else "#9CA3AF", lw=2.6 if n == "base" else 1.1, zorder=3 if n == "base" else 2)
        ax.set_title(f"{'pre-flood (P)' if s == 'P' else 'post-flood (Q)'}: random cuts, 60 min, uncut = 100"); ax.set_xlabel("segments cut (%)"); ax.grid(alpha=0.3)
    axs[0].set_ylabel("relative access (%)")
    fig.tight_layout(); fig.savefig(OUT_F / "fig3_random_curves_all_scenarios.png", dpi=150); plt.close(fig)
    print("saved tables to", OUT_T, "and figures to", OUT_F)
