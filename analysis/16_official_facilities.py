# %% [markdown]
# # Week 9 (syllabus week 3): the OpenStreetMap health facilities against the government list
#
# The model's destinations are the 10 hospitals and clinics of OpenStreetMap (week 3). The syllabus asks for a cross-check with an official list.
# The official list used here is the Department of Health / WHO list of health facilities on HDX ("Nepal health facilities", OCHA Nepal; the files are
# dated 21 September 2010, HDX gives 2015; 8,975 points, before the 2017 restructuring into the present municipalities).
#
# Questions, fixed before running:
# 1. Which official facilities lie in the study area, and of what type?
# 2. Is each OSM hospital/clinic on the official list (an official facility within 1 km), and is each official hospital or primary health centre in OSM?
# 3. How does access within 60 min change before and after the flood if the destinations are (a) the official hospitals and primary health centres,
#    (b) every official facility that treats patients (down to sub-health posts), (c) the OSM facilities plus (a)?
# Rule: the main model keeps the OSM hospitals and clinics; if an official hospital or primary health centre in the study area has no OSM facility within
# 1 km, it is reported as a candidate to add (decision for the user). (b) answers a different question (any public health post) and is reported as context.
#
# Input: `data/raw/official_facilities/shp/` (downloaded 2026-12-03 with the user's approval, 0.24 MB zip, sha256 260693ed...), the networks P and Q of
# weeks 5/9 (`network_states_arrays.npz`). Output: `data/processed/week9_tables/official_facilities_*.csv`.

# %%
import os
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import dijkstra
from scipy.spatial import cKDTree

ROOT = Path(__file__).resolve().parents[1] if "__file__" in globals() else Path("breaking-point").resolve()
RAW, PROC = ROOT / "data/raw", ROOT / "data/processed"
OUT = PROC / "week9_tables"; OUT.mkdir(parents=True, exist_ok=True)
UTM, WALK_KMH, MATCH_M = 32645, 4.0, 1000
SHP = RAW / "official_facilities/shp/npl_hltfac_DoH_WHO_wgs84.shp"
HOSPITAL_LEVEL = {"Hospital", "Zonal Hospital", "Central Hospital", "Private Hospital", "Primary Health Center"}
TREATS = HOSPITAL_LEVEL | {"Primary Health Post", "Health Center", "Health Care Center", "Health Post", "Sub Health Post"}   # no offices, stores or cold rooms

# %% [markdown]
# ## 1. Official facilities in the study area

# %%
poly = gpd.read_file(RAW / "boundary/corridor_boundary.geojson").to_crs(UTM).geometry.union_all()
muni = gpd.read_file(RAW / "boundary/corridor_municipalities.geojson").to_crs(UTM)
off = gpd.read_file(SHP).to_crs(UTM)
off["HF_TYPE"] = off.HF_TYPE.str.strip()
inside = off[off.within(poly)].copy()
inside["municipality"] = gpd.sjoin(inside, muni[["municipality", "geometry"]], how="left", predicate="within")["municipality"].values
print(f"official list: {len(off)} points in Nepal, {len(inside)} in the study area")
print(inside.groupby(["HF_TYPE"]).size().sort_values(ascending=False).to_string())
dup = inside.geometry.apply(lambda p: (round(p.x), round(p.y))).duplicated(keep=False).sum()
print(f"points sharing an exact location with another: {dup}")

# %% [markdown]
# ## 2. Matching with the OSM facilities

# %%
fac = gpd.read_file(PROC / "access_baseline.gpkg", layer="facilities")
osm = fac[fac.kind == "health"].reset_index(drop=True)
oxy, fxy = np.column_stack([osm.geometry.x, osm.geometry.y]), np.column_stack([inside.geometry.x, inside.geometry.y])
d1, i1 = cKDTree(fxy).query(oxy)
m_osm = pd.DataFrame({"osm_name": osm.name.fillna("(no name)"), "osm_tags": osm.tags, "nearest_official_type": inside.HF_TYPE.values[i1],
                      "nearest_official_vdc": inside.VDC_NAME1.values[i1], "distance_m": d1.round()})
hl = inside[inside.HF_TYPE.isin(HOSPITAL_LEVEL)].reset_index(drop=True)
d2, i2 = cKDTree(oxy).query(np.column_stack([hl.geometry.x, hl.geometry.y]))
m_off = pd.DataFrame({"official_type": hl.HF_TYPE, "vdc": hl.VDC_NAME1, "municipality": hl.municipality, "nearest_osm": osm.name.fillna("(no name)").values[i2],
                      "distance_m": d2.round(), "in_osm_within_1km": d2 <= MATCH_M})
print(m_osm.to_string(index=False)); print(m_off.to_string(index=False))
m_osm.to_csv(OUT / "official_facilities_osm_match.csv", index=False)
m_off.to_csv(OUT / "official_facilities_hospital_level.csv", index=False)

# %% [markdown]
# ## 3. Access with other destinations (same networks, speeds and walking legs as the main model)

# %%
Z = {k: v for k, v in np.load(PROC / "week5_tables/network_states_arrays.npz", allow_pickle=False).items()}
N = int(Z["N_ALL"])
nodes = gpd.read_file(PROC / "network_study_area.gpkg", layer="nodes")
assert len(nodes) == N
NXY = np.column_stack([nodes.geometry.x, nodes.geometry.y]); ntree = cKDTree(NXY)
pos = {o: i for i, o in enumerate(nodes.osmid)}
assert sorted(pos[n] for n in osm.node) == sorted(Z["fb0"].tolist()), "node numbering differs from the stored arrays"
pop, cnode, cleg, cmuni = Z["pop"].astype(float), Z["cell_node"], Z["cell_leg"], Z["muni"]


def dest(xy):
    d, i = ntree.query(xy)
    return i, d / 1000 / WALK_KMH * 60


def times(state, fnode, fleg):
    a, b, t = Z[f"{state}_a"], Z[f"{state}_b"], Z[f"{state}_t"]
    r = np.concatenate([a, np.full(len(fnode), N)]); c = np.concatenate([b, fnode]); w = np.concatenate([t, np.maximum(fleg, 1e-9)])
    lo, hi = np.minimum(r, c), np.maximum(r, c); key = lo.astype(np.int64) * (N + 1) + hi
    o = np.lexsort((w, key)); ks = key[o]; sel = o[np.r_[True, ks[1:] != ks[:-1]]]          # fastest of parallel links only
    r, c, w = lo[sel], hi[sel], w[sel]
    G = csr_matrix((np.concatenate([w, w]), (np.concatenate([r, c]), np.concatenate([c, r]))), shape=(N + 1, N + 1))
    return dijkstra(G, directed=False, indices=N)[cnode] + cleg


def stats(tP, tQ, mask=None):
    m = np.ones(len(pop), bool) if mask is None else mask
    w = pop[m]; W = w.sum()
    p60, q60 = 100 * w[tP[m] <= 60].sum() / W, 100 * w[tQ[m] <= 60].sum() / W
    return {"P_within_60_%": round(p60, 1), "Q_within_60_%": round(q60, 1), "loss_points": round(p60 - q60, 1),
            "P_no_path_%": round(100 * w[~np.isfinite(tP[m])].sum() / W, 1), "Q_no_path_%": round(100 * w[~np.isfinite(tQ[m])].sum() / W, 1),
            "pushed_beyond_60": int(round(w[(tP[m] <= 60) & (tQ[m] > 60)].sum()))}


# positional accuracy: distance from each facility to the nearest mapped road/trail node (OSM facilities are mapped on buildings next to the paths)
snap_off = ntree.query(np.column_stack([inside.geometry.x, inside.geometry.y]))[0]
print(f"distance to the nearest network node: OSM facilities median {np.median(osm.snap_m):.0f} m (max {osm.snap_m.max():.0f}); "
      f"official facilities median {np.median(snap_off):.0f} m (max {snap_off.max():.0f}, over 500 m: {(snap_off > 500).sum()} of {len(snap_off)})")
pd.DataFrame({"official_type": inside.HF_TYPE, "vdc": inside.VDC_NAME1, "municipality": inside.municipality, "to_network_m": snap_off.round()}).to_csv(OUT / "official_facilities_in_area.csv", index=False)
hl_n, hl_l = dest(np.column_stack([hl.geometry.x, hl.geometry.y]))
tr = inside[inside.HF_TYPE.isin(TREATS)]
tr_n, tr_l = dest(np.column_stack([tr.geometry.x, tr.geometry.y]))
SETS = {"OSM hospitals and clinics (main model)": (Z["fb0"], Z["fl0"]),
        "(a) official hospitals and primary health centres": (hl_n, hl_l),
        "(b) every official facility that treats patients": (tr_n, tr_l),
        "(c) OSM facilities plus (a)": (np.concatenate([Z["fb0"], hl_n]), np.concatenate([Z["fl0"], hl_l]))}
rows = []
for name, (fn, fl) in SETS.items():
    tP, tQ = times("P", fn, fl), times("Q", fn, fl)
    rows.append({"destinations": name, "n": len(fn), "municipality": "all", **stats(tP, tQ)})
    for mname in ("Bidur", "Kalika", "Uttargaya", "Gosaikunda"):
        rows.append({"destinations": name, "n": len(fn), "municipality": mname, **stats(tP, tQ, cmuni == mname)})
res = pd.DataFrame(rows)
print(res[res.municipality == "all"].to_string(index=False))
print(res.pivot(index="destinations", columns="municipality", values="Q_within_60_%").to_string())
res.to_csv(OUT / "official_facilities_access.csv", index=False)
base = res.iloc[0]
assert (base["P_within_60_%"], base["Q_within_60_%"]) == (88.8, 81.2), "the main model is not reproduced"
missing = m_off[~m_off.in_osm_within_1km]
print(f"RULE: official hospital-level facilities without an OSM facility within 1 km: {len(missing)}"
      + ("" if missing.empty else " -> candidates to add (user decision): " + "; ".join(f"{r.official_type} {r.vdc}" for r in missing.itertuples())))
