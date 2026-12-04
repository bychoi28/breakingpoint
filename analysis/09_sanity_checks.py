# %% [markdown]
# # Week 7 (Step 7): sanity checks and the isolated villages
#
# Before the numbers are written into a report, five things are checked with code and one with the eye.
#
# 1. **Inputs**: the population adds up; every cell is attached to the network within a plausible distance.
# 2. **Monotone**: with a fixed cutting order, cutting more can never give more access, so every saved curve must be non-increasing.
# 3. **Independent recalculation**: all 567 travel times in P and Q are recomputed with another library (networkx) from the segment *lengths* and speed classes, not from the saved times.
# 4. **100% cut**: the villages that still reach a facility when every segment is cut are listed and the reason is tested, not assumed.
# 5. **Isolated villages** (no path to any hospital even before any cut): who they are, how far each lies from the nearest mapped path that does lead to a hospital, and a map to look at.
# 6. **Attachment rule**: cells are attached to the nearest node, even when that node sits on a small piece of network that leads nowhere. Isolated cells are re-attached to the best connected node within R metres to see how much the answer depends on that rule.
#
# Run `04_actual_event.py` and `06_simulation_pre_event.py` first. Output: `data/processed/week7_tables/sanity_*.csv`, `isolated_*.csv`, `docs/week7/fig4-5`.

# %%
# [한국어 설명]  7주차 점검: 보고서에 숫자를 쓰기 전에 다섯 가지를 코드로, 하나를 눈으로 확인합니다.
#   ① 입력(인구 합, 칸이 길에 붙은 거리) ② 단조성(끊는 순서가 같으면 더 끊을수록 접근성이 늘 수 없음) ③ 다른 라이브러리(networkx)로 567칸의 시간을 길이·속도에서 다시 계산
#   ④ 100% 끊어도 닿는 칸의 이유를 가정이 아니라 검사로 확인 ⑤ 끊기 전에도 병원에 못 닿는 '고립 마을': 누구이고, 병원으로 이어지는 가장 가까운 길에서 얼마나 떨어져 있는지, 그리고 지도.
import sys
from pathlib import Path

import geopandas as gpd
import matplotlib

if "ipykernel" not in sys.modules:
    matplotlib.use("Agg")
import matplotlib.pyplot as plt
import networkx as nx
import numpy as np
import pandas as pd
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import connected_components, dijkstra

ROOT = Path(__file__).resolve().parents[1] if "__file__" in globals() else Path("breaking-point").resolve()
PROC = ROOT / "data/processed"
IN_T, W7, OUT_F = PROC / "week5_tables", PROC / "week7_tables", ROOT / "docs/week7"
W7.mkdir(parents=True, exist_ok=True); OUT_F.mkdir(parents=True, exist_ok=True)
STATES, KINDS = ["P", "Q"], ["health", "school"]
V0 = {"road": 25.0, "track": 12.0, "trail": 4.0}
Z = {k: v for k, v in np.load(IN_T / "network_states_arrays.npz", allow_pickle=False).items()}
N_ALL = int(Z["N_ALL"]); cell_node, cell_leg, pop, muni = Z["cell_node"], Z["cell_leg"], Z["pop"], Z["muni"]
FB, FL = [Z["fb0"], Z["fb1"]], [Z["fl0"], Z["fl1"]]
cells = gpd.read_file(PROC / "access_baseline.gpkg", layer="cells"); fac = gpd.read_file(PROC / "access_baseline.gpkg", layer="facilities")
SEG = {s: gpd.read_file(IN_T / "network_states_segments.gpkg", layer=s) for s in STATES}
checks = []                                                       # 점검 결과 표: (번호, 항목, 값, 통과)


def add(no, what, value, ok):
    checks.append(dict(no=no, check=what, value=value, passed=bool(ok))); print(f"[{'ok' if ok else 'FAIL'}] {no} {what}: {value}")


def csr(s, keep, k, dedup=True):
    a, b, t = Z[f"{s}_a"], Z[f"{s}_b"], np.maximum(Z[f"{s}_t"], 1e-9)
    src = np.full(len(FB[k]), N_ALL)
    r = np.concatenate([a[keep], src]); c = np.concatenate([b[keep], FB[k]]); w = np.concatenate([t[keep], np.maximum(FL[k], 1e-9)])
    if dedup:                                                  # 같은 두 점을 잇는 조각이 여럿이면 가장 빠른 것만(scipy는 같은 칸의 값을 합산합니다; 3~5주차 코드는 합산 → 아래 3b)
        lo, hi = np.minimum(r, c), np.maximum(r, c); key = lo.astype(np.int64) * (N_ALL + 1) + hi
        o = np.lexsort((w, key)); ks = key[o]; sel = o[np.r_[True, ks[1:] != ks[:-1]]]
        r, c, w = lo[sel], hi[sel], w[sel]
    return csr_matrix((np.concatenate([w, w]), (np.concatenate([r, c]), np.concatenate([c, r]))), shape=(N_ALL + 1, N_ALL + 1))


def cell_times(s, keep, k, dedup=True):
    return dijkstra(csr(s, keep, k, dedup), directed=False, indices=N_ALL)[cell_node] + cell_leg


# %%
# ① 입력
add("1a", "population adds up to the 87,346 of week 3", int(round(float(pop.sum()))), abs(pop.sum() - 87346) < 1)
snap = cells.snap_m.to_numpy()
add("1b", "cells further than 1 km from the nearest mapped node (walking leg > 15 min)", f"{int((snap > 1000).sum())} cells, max {snap.max() / 1000:.2f} km", True)
add("1c", "every cell's attached node exists in the graph", int(cell_node.max()), cell_node.max() < N_ALL)

# ② 단조성: 5b주차 곡선(평균·10%·90%)과 7주차 곡선 모두 끊을수록 줄거나 같아야 함
cv5 = pd.read_csv(IN_T / "pre_event_curves_long.csv"); cv7 = pd.read_csv(W7 / "sensitivity_curves_long.csv")
worst = 0.0
for df, keys in ((cv5, ["state", "method", "kind", "place", "metric"]), (cv7, ["scenario", "state", "method", "kind", "metric"])):
    d = df[df.metric.isin(["within_30", "within_60", "within_120", "reachable"])].sort_values("cut_percent")
    for _, g in d.groupby(keys):
        for col in ("mean", "p10", "p90"):
            worst = max(worst, float(np.diff(g[col].to_numpy()).max()))   # 가장 큰 '증가량'(0 이하여야 함; 저장이 소수 셋째 자리라 0.001까지는 반올림)
add("2", "largest increase of any saved curve between two steps (must be <= 0.001)", f"{worst:.4f} points", worst <= 0.0011)

# ③ 독립 재계산: 길이(m)와 속도 분류에서 시간을 다시 만들고 networkx로 가장 가까운 시설까지 최단 시간을 구해 scipy 결과와 비교
worst = 0.0
for s in STATES:
    g = SEG[s]; a, b = Z[f"{s}_a"], Z[f"{s}_b"]
    v_eff = g.geometry.length.to_numpy() / 1000 / (np.maximum(Z[f"{s}_t"], 1e-9) / 60)
    cls = np.array(list(V0.values()))[np.abs(np.log(v_eff[:, None] / np.array(list(V0.values()))[None, :])).argmin(1)]
    w_len = g.geometry.length.to_numpy() / 1000 / cls * 60       # 시간 = 길이 ÷ 속도(분류에서) — 저장된 시간을 쓰지 않음
    for k in range(2):
        G = nx.Graph()
        for x, y, w in zip(a, b, w_len):                          # 같은 두 점 사이 여러 조각은 가장 짧은 것(저장 때와 같은 규칙)
            if G.has_edge(x, y):
                G[x][y]["weight"] = min(G[x][y]["weight"], w)
            else:
                G.add_edge(x, y, weight=w)
        for n_, leg in zip(FB[k], FL[k]):
            G.add_edge("src", int(n_), weight=max(float(leg), 1e-9))
        dd = nx.single_source_dijkstra_path_length(G, "src", weight="weight")
        t_nx = np.array([dd.get(int(n_), np.inf) for n_ in cell_node]) + cell_leg
        t_sp = cell_times(s, np.ones(len(a), bool), k)
        both = np.isfinite(t_nx) & np.isfinite(t_sp)
        assert (np.isfinite(t_nx) == np.isfinite(t_sp)).all(), (s, k)       # 닿는 칸의 집합도 같아야 함
        worst = max(worst, float(np.abs(t_nx[both] - t_sp[both]).max()))
add("3", "largest difference between networkx (from lengths) and scipy (from saved times, parallel segments reduced to the fastest), P and Q, hospitals and schools, 567 cells each", f"{worst:.2e} min", worst < 1e-6)
# 3b: 3~5b주차 코드가 쓰던 방식(같은 두 점 사이 조각의 시간을 합산)과의 차이. 합산은 틀린 값이므로 FAIL로 표시하고 크기를 남깁니다.
a_, b_ = Z["P_a"], Z["P_b"]; key_ = np.minimum(a_, b_).astype(np.int64) * (N_ALL + 1) + np.maximum(a_, b_)
n_dup = int((np.unique(key_, return_counts=True)[1] > 1).sum())
diff_cells, diff_max = 0, 0.0
for k in range(2):
    d_ = np.abs(cell_times("P", np.ones(len(a_), bool), k, False) - cell_times("P", np.ones(len(a_), bool), k, True)); d_ = d_[np.isfinite(d_)]
    diff_cells += int((d_ > 1e-9).sum()); diff_max = max(diff_max, float(d_.max()))
add("3b", "legacy matrix (parallel segments summed, as in weeks 3-5b): node pairs with more than one segment in P / cell-times that differ / largest difference", f"{n_dup} pairs / {diff_cells} cell-times / {diff_max:.3f} min", n_dup == 0)

# ④ 100% 끊기: 아무 길도 남기지 않았는데 닿는 칸 = 칸이 붙은 점에 시설이 바로 붙어 있는 칸이어야 함
rem = []
for s in STATES:
    for k, kind in enumerate(KINDS):
        t = cell_times(s, np.zeros(len(Z[f"{s}_a"]), bool), k)
        ok = np.isfinite(t) & (t < 1e8)                            # 시설이 1e9분짜리 걷기 표지(시설 위치 없음)로만 이어진 경우는 제외
        same_node = np.isin(cell_node, FB[k])                      # 칸이 붙은 점에 시설이 붙어 있는가
        rem.append(dict(state=s, kind=kind, cells=int(ok.sum()), people=int(round(float(pop[ok].sum()))), people_pct=100 * float(pop[ok].sum() / pop.sum()), max_min=float(t[ok].max()), all_on_a_facility_node=bool((same_node[ok]).all()), cells_on_facility_node_not_reached=int((same_node & ~ok).sum())))
R = pd.DataFrame(rem); R.round(2).to_csv(W7 / "sanity_100pct_remainder.csv", index=False)
add("4", "cells that still reach a facility with every segment cut: all of them sit on a node that has a facility", f"{R.cells.tolist()} cells ({R.kind.tolist()}) x (P,Q)", bool(R.all_on_a_facility_node.all()))

# %%
# [한국어 설명]  ⑤ 고립 마을: 끊기 전(0%)에도 가장 가까운 병원(또는 학교)에 길로 닿지 못하는 칸.
#   (a) 칸의 연결 덩어리(섬)가 병원이 붙은 덩어리와 다른 경우입니다. (b) 각 칸에서 '병원으로 이어지는 길'까지의 직선거리를 재서, 짧으면(≤250 m) 지도 연결 누락일 가능성이,
#   멀면 정말 외딴 곳일 가능성이 큽니다(둘을 구별할 자료는 없음). (c) 눈으로 볼 수 있게 지도를 그립니다(위성 사진은 새로 받지 않음).
iso_rows, comp_rows = [], []
for s in STATES:
    a, b = Z[f"{s}_a"], Z[f"{s}_b"]
    nc, lab = connected_components(csr_matrix((np.ones(len(a)), (a, b)), shape=(N_ALL, N_ALL)), directed=False)
    g = SEG[s].copy(); g["comp"] = lab[a]
    for k, kind in enumerate(KINDS):
        fac_lab = set(lab[FB[k]].tolist())                          # 시설이 붙은 덩어리들
        t = cell_times(s, np.ones(len(a), bool), k); iso = ~np.isfinite(t)
        conn_seg = g[g.comp.isin(fac_lab)]                          # 시설로 이어지는 길 조각들
        near = conn_seg.sindex.nearest(cells.geometry.to_numpy(), return_all=False)            # 가장 가까운 조각
        dist_m = np.array([cells.geometry.iloc[i].distance(conn_seg.geometry.iloc[j]) for i, j in zip(near[0], near[1])])
        for i in np.where(iso)[0]:
            cg = g[g.comp == lab[cell_node[i]]]                     # 이 칸이 속한 덩어리의 조각들(조각이 없으면 칸이 붙은 점만 있는 외톨이)
            gap = float(cg.geometry.union_all().distance(conn_seg.geometry.union_all())) if len(cg) else np.nan
            iso_rows.append(dict(state=s, kind=kind, cell=int(i), municipality=str(muni[i]), people=float(pop[i]), cell_to_connected_path_m=float(dist_m[i]), component=int(lab[cell_node[i]]),
                                 component_segments=int(len(cg)), component_km=float(cg.geometry.length.sum() / 1000), component_gap_m=gap, x=cells.geometry.iloc[i].x, y=cells.geometry.iloc[i].y))
I = pd.DataFrame(iso_rows); I.round(2).to_csv(W7 / "isolated_cells.csv", index=False)
bins = [0, 250, 1000, 3000, np.inf]; names = ["<=250 m", "250 m - 1 km", "1 - 3 km", "> 3 km"]
I["distance_class"] = pd.cut(I.cell_to_connected_path_m, bins, labels=names, include_lowest=True)
S = (I.groupby(["state", "kind", "distance_class"], observed=False).agg(cells=("cell", "count"), people=("people", "sum")).reset_index())
S["people_pct_of_all"] = 100 * S.people / float(pop.sum()); S.round(2).to_csv(W7 / "isolated_summary.csv", index=False)
print(S[S.kind == "health"].round(1).to_string(index=False))
print("\nisolated cells (before any cut), by state and kind:")
print(I.groupby(["state", "kind"]).agg(cells=("cell", "count"), people=("people", "sum"), median_dist_m=("cell_to_connected_path_m", "median")).round(1))
print("\nby municipality (health):"); print(I[I.kind == "health"].groupby(["state", "municipality"]).agg(cells=("cell", "count"), people=("people", "sum")).round(0).T)
pd.DataFrame(checks).to_csv(W7 / "sanity_checks.csv", index=False)

# %%
# [한국어 설명]  ⑥ 칸을 길에 붙이는 규칙의 민감도. 3~5b주차는 칸을 '가장 가까운 점'에 붙입니다. 그 점이 병원으로 이어지지 않는 작은 조각 위에 있으면, 가까이에 연결된 길이 있어도 '길 없음'이 됩니다.
#   그래서 고립된 칸만 반경 R 안에서 '병원으로 이어지는 점' 중 (직선 걷기 4 km/h + 그 점에서 병원까지 시간)이 가장 짧은 점으로 다시 붙여 봅니다(R=0이 현재 규칙). 점 좌표는 원래 점 6,615개만 있어서
#   P에서는 복원 때 생긴 새 점 320개가 후보에서 빠집니다(근사). 이것은 정정이 아니라 민감도입니다: 어느 쪽이 맞는지는 알 수 없습니다.
nodes_xy = np.column_stack([(g_ := gpd.read_file(PROC / "network_study_area.gpkg", layer="nodes")).geometry.x, g_.geometry.y]); n0 = len(nodes_xy)
cxy = np.column_stack([cells.geometry.x, cells.geometry.y]); snap_rows = []
for s in STATES:
    for k, kind in enumerate(KINDS):
        d = dijkstra(csr(s, np.ones(len(Z[f"{s}_a"]), bool), k), directed=False, indices=N_ALL)
        t0 = d[cell_node] + cell_leg; iso = ~np.isfinite(t0)
        cand = np.where(np.isfinite(d[:n0]))[0]; cx = nodes_xy[cand]; dc = d[cand]
        for R in (0, 500, 1000, 2000, 3000):
            t = t0.copy()
            if R > 0:
                for i in np.where(iso)[0]:
                    dd = np.hypot(cx[:, 0] - cxy[i, 0], cx[:, 1] - cxy[i, 1]); ok = dd <= R
                    if ok.any():
                        t[i] = float((dc[ok] + dd[ok] / 1000 / 4.0 * 60).min())     # 직선 걷기 4 km/h
            snap_rows.append(dict(state=s, kind=kind, radius_m=R, within_60_pct=100 * float(pop[t <= 60].sum() / pop.sum()), reached_pct=100 * float(pop[np.isfinite(t)].sum() / pop.sum()),
                                  cells_rescued=int((iso & np.isfinite(t)).sum()), people_rescued=float(pop[iso & np.isfinite(t)].sum())))
SN = pd.DataFrame(snap_rows); SN.round(2).to_csv(W7 / "snap_sensitivity.csv", index=False)
print("\nattach isolated cells to the best connected node within R metres (R = 0 is the rule of weeks 3-5):")
print(SN.round(1).to_string(index=False))

# %%
# [한국어 설명]  그림 두 장. fig4: P·Q 전체 지도(회색=길, 짙은 회색=병원으로 이어지는 길, 빨강=고립된 덩어리의 길, 빨간 원=고립 마을(크기=인구), 파란 네모=병원).
#   fig5: Q에서 고립 인구가 가장 많은 덩어리 4곳을 확대(주변 3 km). 눈으로 "길이 거의 닿는데 이어지지 않았는가"를 봅니다.
hosp = fac[fac.kind == "health"] if "kind" in fac.columns else fac
fig, axs = plt.subplots(1, 2, figsize=(14, 7.6))
for ax, s in zip(axs, STATES):
    a, b = Z[f"{s}_a"], Z[f"{s}_b"]; nc, lab = connected_components(csr_matrix((np.ones(len(a)), (a, b)), shape=(N_ALL, N_ALL)), directed=False)
    g = SEG[s].copy(); g["comp"] = lab[a]; conn = g.comp.isin(set(lab[FB[0]].tolist()))
    g[~conn].plot(ax=ax, color="#D62828", lw=1.4, zorder=3); g[conn].plot(ax=ax, color="#9CA3AF", lw=0.5, zorder=2)
    ci = I[(I.state == s) & (I.kind == "health")]
    ok = cells.drop(index=ci.cell.to_numpy()); ax.scatter(ok.geometry.x, ok.geometry.y, s=3, color="#586A70", zorder=4)
    ax.scatter(ci.x, ci.y, s=18 + ci.people * 0.25, facecolor="none", edgecolor="#D62828", lw=1.4, zorder=5)
    ax.scatter(hosp.geometry.x, hosp.geometry.y, marker="s", s=40, color="#1D4ED8", zorder=6)
    pe = 100 * ci.people.sum() / pop.sum()
    ax.set_title(f"{'pre-flood (P)' if s == 'P' else 'post-flood (Q)'}: {len(ci)} cells, {ci.people.sum():,.0f} people ({pe:.1f}%) cannot reach a hospital", fontsize=11)
    ax.set_aspect("equal"); ax.set_xticks([]); ax.set_yticks([])
fig.suptitle("Villages with no road/trail path to any hospital or clinic (before any cut). Red lines: pieces of network not connected to a hospital. Gray dots: villages that reach one.", fontsize=10)
fig.tight_layout(); fig.savefig(OUT_F / "fig4_isolated_cells.png", dpi=150); plt.close(fig)

s = "Q"; a, b = Z[f"{s}_a"], Z[f"{s}_b"]; nc, lab = connected_components(csr_matrix((np.ones(len(a)), (a, b)), shape=(N_ALL, N_ALL)), directed=False)
g = SEG[s].copy(); g["comp"] = lab[a]; conn = g.comp.isin(set(lab[FB[0]].tolist()))
ci = I[(I.state == s) & (I.kind == "health")].copy()
grp = ci.groupby("component").agg(people=("people", "sum"), cells=("cell", "count"), x=("x", "mean"), y=("y", "mean"), dist=("cell_to_connected_path_m", "min")).sort_values("people", ascending=False).head(4)
fig, axs = plt.subplots(2, 2, figsize=(12, 12))
for ax, (comp, r) in zip(axs.ravel(), grp.iterrows()):
    half = max(3000.0, r.dist + 1500)
    x0, x1, y0, y1 = r.x - half, r.x + half, r.y - half, r.y + half
    win = g.cx[x0:x1, y0:y1]
    win[win.comp.isin(set(lab[FB[0]].tolist()))].plot(ax=ax, color="#586A70", lw=0.9)
    win[win.comp == comp].plot(ax=ax, color="#D62828", lw=2.0)
    others = win[~win.comp.isin(set(lab[FB[0]].tolist())) & (win.comp != comp)]
    if len(others):
        others.plot(ax=ax, color="#E8833A", lw=1.2)
    cw = cells.cx[x0:x1, y0:y1]; isoset = set(ci.cell)
    ax.scatter(cw.geometry.x, cw.geometry.y, s=10, color=["#D62828" if i in isoset else "#1E8C80" for i in cw.index], zorder=4)
    hw = hosp.cx[x0:x1, y0:y1]
    ax.scatter(hw.geometry.x, hw.geometry.y, marker="s", s=60, color="#1D4ED8", zorder=5)
    ax.set_xlim(x0, x1); ax.set_ylim(y0, y1); ax.set_aspect("equal"); ax.set_xticks([]); ax.set_yticks([])
    ax.set_title(f"component {comp}: {r.cells:.0f} cells, {r.people:,.0f} people, nearest connected path {r.dist:,.0f} m", fontsize=10)
fig.suptitle("Post-flood (Q): the four isolated groups with the most people (3 km around each).\nGray: network that reaches a hospital; red: the isolated piece; orange: other isolated pieces;\nred dots: isolated villages; green dots: villages that reach a hospital; blue squares: hospitals.", fontsize=10)
fig.tight_layout(); fig.savefig(OUT_F / "fig5_isolated_zoom.png", dpi=140); plt.close(fig)
print("saved", W7, OUT_F)
