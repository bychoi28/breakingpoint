# %% [markdown]
# # Week 9: the pre-flood network from the OSM state of 25 August 2026 (the day before the flood)
#
# Weeks 2-5b used the OpenStreetMap state of 7 October 2026, six weeks after the flood, and rebuilt a pre-flood network (P) by restoring the roads that HOT recorded
# as destroyed (only 30 of 233 restored chains connect at both ends). This script downloads the OSM state of 2026-08-25T00:00Z instead (syllabus week 2),
# with the same pieces, server type and settings as `01_build_network.py`, into `data/raw/osm_2026-08-25/`. The later sections build the networks from it.
#
# Overpass "attic" queries (`[date:...]`) are answered by overpass-api.de only; the other public servers of week 2 do not keep the history.

# %%
# [한국어 설명]  1. 홍수 전날(2026-08-25 0시 UTC)의 OSM 상태를 2주차와 같은 조각(지자체 11곳, 확정 4곳은 2 km 여백)·같은 설정으로 내려받습니다.
#   과거 시점 질의는 overpass-api.de만 지원합니다. 조각마다 저장하므로 중간에 끊겨도 다시 돌리면 이어서 받습니다. 지금 자료(data/raw/osm/)는 건드리지 않습니다.
import datetime as dt
import json
import os
import time
from pathlib import Path

import geopandas as gpd
import numpy as np
import osmnx as ox
import requests

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data/raw"
DATE = "2026-08-25T00:00:00Z"
OSMD = RAW / "osm_2026-08-25"
CHUNKS = OSMD / "chunks"
CHUNKS.mkdir(parents=True, exist_ok=True)
UTM = 32645
EP = "https://overpass-api.de/api"
CONFIRMED = {"NP0329402": "Gosaikunda", "NP0328301": "Bidur", "NP0329404": "Kalika", "NP0329403": "Uttargaya"}
HOLD = {"NP0329401": "Aamachhodingmo", "NP0329405": "Naukunda", "NP0328302": "Belkotgadhi", "NP0328402": "Kispang",
        "NP0328406": "Likhu", "NP0328403": "Tarakeshwor", "NP0328404": "Suryagadhi"}

CONTACT = os.environ.get("BP_CONTACT", "")
if CONTACT:
    ox.settings.http_user_agent = f"breaking-point-research/0.2 ({CONTACT})"
ox.settings.log_console = False
ox.settings.useful_tags_way = sorted(set(ox.settings.useful_tags_way) | {"surface", "smoothness", "trail_visibility", "sac_scale", "bridge:structure", "foot", "motor_vehicle"})
ox.settings.use_cache = False
ox.settings.overpass_rate_limit = False                      # the /status page itself answers 502 when the server is busy, so we back off ourselves (below)
ox.settings.requests_timeout = 600
ox.settings.overpass_url = EP
ox.settings.overpass_settings = '[out:json][timeout:{timeout}]{maxsize}[date:"' + DATE + '"]'   # the OSM state at DATE (attic query)


def tidy(df):
    """Lists -> 'a;b' strings so that the table can be stored as parquet (as in 01_build_network.py)."""
    out = df.copy()
    for c in out.columns:
        if c != "geometry" and out[c].dtype == object:
            out[c] = out[c].map(lambda v: ";".join(map(str, v)) if isinstance(v, (list, tuple)) else v)
    return out


def fetch_chunk(poly_ll, tag, tries=12):
    nf, ef, mf = CHUNKS / f"{tag}_nodes.parquet", CHUNKS / f"{tag}_edges.parquet", CHUNKS / f"{tag}.json"
    if nf.exists() and ef.exists() and mf.exists():
        return json.loads(mf.read_text())
    for attempt in range(tries):
        t0 = time.time()
        try:
            G = ox.graph_from_polygon(poly_ll, network_type="all", simplify=False, retain_all=True, truncate_by_edge=True)
        except Exception as e:
            wait = min(900, 60 * 2 ** attempt)                       # exponential back-off as the server asks: 1, 2, 4, 8 minutes, then 15
            print(f"   {tag}: attempt {attempt + 1} failed after {time.time() - t0:.0f} s ({type(e).__name__}: {' '.join(str(e).split())[:90]}); waiting {wait} s", flush=True)
            time.sleep(wait)
            continue
        n, e_ = ox.graph_to_gdfs(G)
        tidy(n).to_parquet(nf)
        tidy(e_.reset_index()).to_parquet(ef)
        meta = {"tag": tag, "server": EP, "osm_date": DATE, "seconds": round(time.time() - t0),
                "downloaded_utc": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"), "nodes": len(n), "edges": len(e_)}
        mf.write_text(json.dumps(meta))
        return meta
    raise RuntimeError(f"could not download {tag} after {tries} attempts; run the script again later (finished pieces are kept)")


g = gpd.read_file(RAW / "boundary/source/npl_admin3.geojson")[["adm3_name", "adm3_pcode", "geometry"]]
cand = g[g.adm3_pcode.isin(list(CONFIRMED) + list(HOLD))].to_crs(UTM)
assert len(cand) == 11
metas = []
for r in cand.itertuples():
    margin = 2000 if r.adm3_pcode in CONFIRMED else 0
    poly = gpd.GeoSeries([r.geometry.buffer(margin)], crs=UTM).to_crs(4326).iloc[0]
    m = fetch_chunk(poly, r.adm3_pcode)
    metas.append({**m, "municipality": r.adm3_name, "margin_m": margin})
    print(f"{r.adm3_name:15s} nodes {m['nodes']:>7,} edges {m['edges']:>7,}  ({m['seconds']} s)", flush=True)
(OSMD / "download_meta.json").write_text(json.dumps({"osmnx": ox.__version__, "network_type": "all", "osm_date": DATE, "pieces": metas}, indent=1))
print("done:", sum(p["edges"] for p in metas), "edges in", len(metas), "pieces")
