# %% [markdown]
# # Week 9 (syllabus week 3): population on the 100 m grid instead of the 1 km grid
#
# The model puts people on WorldPop 2025 1 km cells (567 cells, UN-adjusted, 87,346 people); everyone in a cell walks from the cell centre to the nearest
# road point. The syllabus asks for the 100 m grid. WorldPop 2025 at 100 m exists only without the UN adjustment (constrained, R2025A), so two effects are
# separated:
#   (i)   main model: 1 km cells (UN-adjusted);
#   (ii)  100 m people summed into the same 567 cells (same attachment points): the effect of the other population product alone;
#   (iii) every 100 m cell on its own, walking from its own centre to its own nearest road point: the effect of finer locations.
# Rule, fixed before running: the main model keeps the 1 km cells unless (iii) moves hospital access within 60 min by more than 2 points before or after
# the flood (the limit of the slope rule of week 6b), or the flood loss by more than 1 point, or changes which two municipalities lose most; then
# switching is proposed (user decision). Percentages do not depend on a constant scaling of the population, so the missing UN adjustment matters only if
# it is not uniform.
#
# Input: `data/raw/worldpop_100m/npl_pop_2025_CN_100m_R2025A_v1.tif` (downloaded 2026-12-03 with the user's approval, 32.0 MB), the 1 km raster of week 3,
# the networks P and Q (`network_states_arrays.npz`). Output: `data/processed/week9_tables/population_100m_*.csv`.

# %%
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
import rasterio
from rasterio.mask import mask
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import dijkstra
from scipy.spatial import cKDTree
from shapely.geometry import Point

ROOT = Path(__file__).resolve().parents[1] if "__file__" in globals() else Path("breaking-point").resolve()
RAW, PROC = ROOT / "data/raw", ROOT / "data/processed"
OUT = PROC / "week9_tables"; OUT.mkdir(parents=True, exist_ok=True)
UTM, WALK_KMH = 32645, 4.0
MUNIS = ("Bidur", "Kalika", "Uttargaya", "Gosaikunda")

boundary = gpd.read_file(RAW / "boundary/corridor_boundary.geojson")
poly = boundary.to_crs(UTM).geometry.union_all()
muni = gpd.read_file(RAW / "boundary/corridor_municipalities.geojson").to_crs(UTM)
Z = {k: v for k, v in np.load(PROC / "week5_tables/network_states_arrays.npz", allow_pickle=False).items()}
N = int(Z["N_ALL"])
nodes = gpd.read_file(PROC / "network_study_area.gpkg", layer="nodes"); assert len(nodes) == N
ntree = cKDTree(np.column_stack([nodes.geometry.x, nodes.geometry.y]))
cells1 = gpd.read_file(PROC / "access_baseline.gpkg", layer="cells")
C1 = np.column_stack([cells1.geometry.x, cells1.geometry.y])

# the attachment rule of the main model, reproduced: nearest node, straight walk at 4 km/h
d, i = ntree.query(C1)
assert (i == Z["cell_node"]).all() and np.allclose(d / 1000 / WALK_KMH * 60, Z["cell_leg"]), "attachment of the main model not reproduced"

# %% [markdown]
# ## 1. The 100 m cells inside the study area

# %%
with rasterio.open(RAW / "worldpop_100m/npl_pop_2025_CN_100m_R2025A_v1.tif") as r:
    arr, tf = mask(r, [boundary.to_crs(r.crs).geometry.union_all()], crop=True, nodata=-1.0, all_touched=False)
    nod = r.nodata
    a = arr[0].astype(float)
    ok = (a > 0) & (a != (nod if nod is not None else -99999))
    rows, cols = np.where(ok)
    xs, ys = rasterio.transform.xy(tf, rows, cols)
    c100 = gpd.GeoDataFrame({"pop": a[rows, cols]}, geometry=[Point(x, y) for x, y in zip(xs, ys)], crs=r.crs).to_crs(UTM)
c100 = c100[c100.geometry.within(poly)].reset_index(drop=True)
c100["municipality"] = gpd.sjoin(c100, muni[["municipality", "geometry"]], how="left", predicate="within")["municipality"].values
X100 = np.column_stack([c100.geometry.x, c100.geometry.y])
print(f"100 m cells with people: {len(c100):,}, {c100['pop'].sum():,.0f} people (1 km, UN-adjusted: {Z['pop'].sum():,.0f}; ratio {c100['pop'].sum() / Z['pop'].sum():.3f})")
share = c100.groupby("municipality")["pop"].sum() / c100["pop"].sum()
share1 = pd.Series(Z["pop"]).groupby(Z["muni"]).sum() / Z["pop"].sum()
print("share of people by municipality, 100 m vs 1 km:", {m: (round(100 * share.get(m, 0), 1), round(100 * share1.get(m, 0), 1)) for m in MUNIS})

# %% [markdown]
# ## 2. Travel times on P and Q

# %%


def node_times(state, kind):
    fnode, fleg = Z[f"fb{kind}"], Z[f"fl{kind}"]
    a, b, t = Z[f"{state}_a"], Z[f"{state}_b"], Z[f"{state}_t"]
    r = np.concatenate([a, np.full(len(fnode), N)]); c = np.concatenate([b, fnode]); w = np.concatenate([t, np.maximum(fleg, 1e-9)])
    lo, hi = np.minimum(r, c), np.maximum(r, c); key = lo.astype(np.int64) * (N + 1) + hi
    o = np.lexsort((w, key)); ks = key[o]; sel = o[np.r_[True, ks[1:] != ks[:-1]]]
    r, c, w = lo[sel], hi[sel], w[sel]
    G = csr_matrix((np.concatenate([w, w]), (np.concatenate([r, c]), np.concatenate([c, r]))), shape=(N + 1, N + 1))
    return dijkstra(G, directed=False, indices=N)


d100, n100 = ntree.query(X100)
leg100 = d100 / 1000 / WALK_KMH * 60
parent = cKDTree(C1).query(X100)[1]                              # the main-model cell each 100 m cell falls in (nearest 1 km centre)
pop_ii = np.bincount(parent, weights=c100["pop"].to_numpy(), minlength=len(C1))
VARIANTS = {"(i) 1 km cells (main model)": (Z["pop"].astype(float), Z["cell_node"], Z["cell_leg"], Z["muni"]),
            "(ii) 100 m people in the 1 km cells": (pop_ii, Z["cell_node"], Z["cell_leg"], Z["muni"]),
            "(iii) 100 m cells on their own": (c100["pop"].to_numpy(), n100, leg100, c100["municipality"].fillna("").to_numpy())}
NT = {(s, k): node_times(s, k) for s in ("P", "Q") for k in (0, 1)}


def stats(w, tP, tQ):
    W = w.sum(); p60, q60 = 100 * w[tP <= 60].sum() / W, 100 * w[tQ <= 60].sum() / W
    return {"P_within_60_%": round(p60, 1), "Q_within_60_%": round(q60, 1), "loss_points": round(p60 - q60, 1),
            "P_within_30_%": round(100 * w[tP <= 30].sum() / W, 1), "Q_within_30_%": round(100 * w[tQ <= 30].sum() / W, 1),
            "P_no_path_%": round(100 * w[~np.isfinite(tP)].sum() / W, 1), "Q_no_path_%": round(100 * w[~np.isfinite(tQ)].sum() / W, 1),
            "pushed_beyond_60_share_%": round(100 * w[(tP <= 60) & (tQ > 60)].sum() / W, 2)}


rows = []
for name, (w, node, leg, mu) in VARIANTS.items():
    for k, kind in ((0, "hospital"), (1, "school")):
        tP, tQ = NT[("P", k)][node] + leg, NT[("Q", k)][node] + leg
        rows.append({"variant": name, "to": kind, "municipality": "all", **stats(w, tP, tQ)})
        for m in MUNIS:
            sel = mu == m
            rows.append({"variant": name, "to": kind, "municipality": m, **stats(w[sel], tP[sel], tQ[sel])})
res = pd.DataFrame(rows)
res.to_csv(OUT / "population_100m_access.csv", index=False)
show = res[res.municipality == "all"].drop(columns="municipality")
print(show.to_string(index=False))
print(res[res.to == "hospital"].pivot(index="variant", columns="municipality", values="loss_points").to_string())
print(f"walk from cell centre to the road: 1 km cells median {np.median(Z['cell_leg']) * WALK_KMH / 60 * 1000:.0f} m (people-weighted "
      f"{np.average(Z['cell_leg'], weights=Z['pop']) * WALK_KMH / 60 * 1000:.0f} m); 100 m cells people-weighted {np.average(d100, weights=c100['pop']):.0f} m")

# %% [markdown]
# ## 3. The rule

# %%
h = res[(res.to == "hospital") & (res.municipality == "all")].set_index("variant")
base, fine = h.loc["(i) 1 km cells (main model)"], h.loc["(iii) 100 m cells on their own"]
assert (base["P_within_60_%"], base["Q_within_60_%"]) == (88.8, 81.2), "the main model is not reproduced"
top2 = lambda v: set(res[(res.variant == v) & (res.to == "hospital") & (res.municipality != "all")].nlargest(2, "loss_points").municipality)
moved = {"P": round(fine["P_within_60_%"] - base["P_within_60_%"], 1), "Q": round(fine["Q_within_60_%"] - base["Q_within_60_%"], 1),
         "loss": round(fine["loss_points"] - base["loss_points"], 1)}
same_top = top2("(i) 1 km cells (main model)") == top2("(iii) 100 m cells on their own")
switch = abs(moved["P"]) > 2 or abs(moved["Q"]) > 2 or abs(moved["loss"]) > 1 or not same_top
print(f"RULE: (iii) minus (i): before {moved['P']:+.1f}, after {moved['Q']:+.1f}, loss {moved['loss']:+.1f} points; two largest losses same: {same_top} "
      f"-> {'PROPOSE switching to 100 m (user decision)' if switch else 'KEEP the 1 km cells; report 100 m as a check'}")
