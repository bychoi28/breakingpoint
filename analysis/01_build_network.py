# =====================================================================================================================
# 01_build_network.py  (2주차)  OpenStreetMap 길을 받아 "점과 선"의 네트워크로 바꾸고, 믿을 수 있는지 검사합니다
# =====================================================================================================================
# [한국어 요약]
#   1) 연구 지역 4개 지자체 + 보류한 7개 지자체의 길(도로·오솔길·다리)을 OpenStreetMap에서 내려받습니다(osmnx, Overpass API).
#   2) 교차로를 점(노드), 그 사이의 길 한 토막을 선(엣지)으로 하는 그래프를 만듭니다. 다리는 따로 한 조각으로 남겨 둡니다(나중에 다리만 끊어 볼 수 있게).
#   3) 1주차에서 남은 질문을 검사합니다: 진짜 도로 경로가 어느 지자체를 지나는가, 지자체별로 지도가 얼마나 촘촘한가, 경계로 자르면 양 끝에서 무엇이 잘리는가.
#   4) 길이 끊겨 있는 곳(섬)을 찾고, 끊긴 곳이 강 위인지, 위성사진으로 확인한 다리를 더하면 경로가 어떻게 달라지는지 봅니다(지도 A/B/C/D).
#   5) 연구 지역 네트워크(경계 + 1 km)와 표·그림을 저장합니다. 이 결과가 3주차 이후의 입력입니다.
#   하지 않는 것: 시설·마을·접근성·시뮬레이션(3주차 이후). 지자체 목록도 바꾸지 않습니다(결과는 결정을 돕는 근거일 뿐).
#   실행 시간: OSM 내려받기는 공개 서버 상태에 따라 몇 분~20분(조각마다 저장해 두어, 중간에 끊겨도 이어서 됩니다). 내려받은 조각이 있으면 약 1분.
#   입력: 인터넷(또는 data/raw/osm/chunks 캐시), 출력: data/processed/network_study_area.gpkg, week2_tables/*.csv, docs/week2/*.png
# =====================================================================================================================
# %% [markdown]
# # Breaking Point — Week 2: OSM network and corridor verification
#
# Continues the week-1 study-area work (see `docs/method.md`). This notebook/script:
#
# 1. Downloads the OSM **road, trail and bridge** network for the 4 confirmed municipalities **plus the 7 on-hold ones** (so that the
#    on-hold municipalities can be judged against the real network), from the Overpass API through `osmnx`.
# 2. Builds a clean undirected graph in which **bridges stay separate edges** (they are the elements that will fail in the simulation).
# 3. Verifies the week-1 open issues:
#    * which municipalities does the real **road route** Rasuwagadhi → Trishuli Bazaar pass through (is Kalika/Uttargaya really on it)?
#    * how close is the OSM network to complete in each municipality (km per km²)?
#    * what happens to the network at the two ends if it is clipped to the polygon (0 to 2 km buffers)?
# 4. Saves the study-area network and the tables/figures used in the week-2 report.
#
# **Not done here:** no facilities/settlements, no access metrics, no simulation (weeks 3+). The municipality list is **not changed** here —
# the results are evidence for the project owner's decision.
#
# Requirements: Python ≥ 3.11 and internet access. Downloads: the HDX boundary (60 MB, quick) and the OSM query. The OSM query took about 20 minutes
# on 2026-10-07 because the public Overpass servers were overloaded (a few minutes when they are healthy); it is cached piece by piece, so an
# interrupted run continues where it stopped.
# Runs in Colab as a single notebook (it re-creates the week-1 boundary itself if it is missing) and locally as a script.

# %%
# %pip install -q osmnx geopandas shapely rasterio matplotlib requests pyarrow
# [한국어 설명] 위 줄은 노트북에서 필요한 패키지를 설치하는 명령입니다(스크립트로 돌릴 때는 conda 환경에 이미 설치되어 있어야 합니다. 저장소의 environment.yml 참고).

# %%
# [한국어 설명]  설정 셀 1: 도구를 불러오고 파이썬 버전을 확인합니다.
import datetime as dt                              # 날짜·시각(내려받은 시각을 기록할 때)
import hashlib                                     # 파일 지문(sha256) 계산
import json
import os
import sys
import zipfile                                     # zip 풀기(경계 자료)
from pathlib import Path

import geopandas as gpd                            # 지도 자료를 표처럼 다루는 도구
import matplotlib.pyplot as plt                    # 그림
import networkx as nx                              # 그래프(점과 선) 계산
import numpy as np
import osmnx as ox                                 # OpenStreetMap 길을 받아 그래프로 만드는 도구
import pandas as pd
import requests                                    # 인터넷에서 내려받기
from matplotlib.lines import Line2D                # 범례용 선
from shapely.geometry import LineString, Point

try:
    from IPython.display import display            # 노트북에서 표를 예쁘게 보여 주는 함수
except ImportError:  # plain-python fallback
    display = print                                # 노트북이 아니면(일반 스크립트) 그냥 print로 대신합니다

assert sys.version_info >= (3, 11), "needs Python >= 3.11"
print("osmnx", ox.__version__, "| networkx", nx.__version__, "| geopandas", gpd.__version__)   # 사용한 라이브러리 버전을 기록해 둡니다

# %%
# Everything lives under WORK (Colab: /content/breaking-point; locally: the repo, run from its parent folder).
# [한국어 설명] 설정 셀 2: 폴더 경로와 연구 지역·기준점·확인한 다리 같은 고정 자료를 정합니다.
WORK = Path("breaking-point")
RAW_B = WORK / "data/raw/boundary"                 # 1주차 경계 자료
SRC = RAW_B / "source"                             # 내려받은 네팔 전국 경계 원본
OSM = WORK / "data/raw/osm"                        # 내려받은 OSM 원자료(조각 캐시)
PROC = WORK / "data/processed"                     # 가공 결과
FIG = WORK / "docs/week2"                          # 그림
for p in (SRC, OSM, PROC, FIG):
    p.mkdir(parents=True, exist_ok=True)           # 폴더가 없으면 만듭니다

UTM = 32645  # WGS84 / UTM 45N, used for metric length / area / distance only (미터 단위 좌표계: 길이·넓이·거리 계산 전용)
# Optional: your own e-mail address, sent to the map servers as a courtesy (leave empty if you prefer not to).
# Do NOT put a made-up address here: the main Overpass server answers a header with a placeholder like "your-email@example.com" with
# "HTTP 406 Not Acceptable". With an empty value osmnx's own User-Agent is used, which the public servers accept.
# (한국어: 서버에 알려 줄 본인 이메일을 환경변수 BP_CONTACT로 줄 수 있습니다. 비워 두면 osmnx 기본 값을 쓰고, 가짜 주소를 넣으면 서버가 거절(406)합니다.)
CONTACT = os.environ.get("BP_CONTACT", "")
if CONTACT:
    ox.settings.http_user_agent = f"breaking-point-research/0.2 ({CONTACT})"
ox.settings.log_console = False                    # osmnx의 자세한 로그 출력을 끕니다
# 길 하나에 붙일 추가 꼬리표(포장 상태, 보행 가능 여부 등)를 기본 목록에 더해 받습니다
ox.settings.useful_tags_way = sorted(set(ox.settings.useful_tags_way) | {"surface", "smoothness", "trail_visibility", "sac_scale", "bridge:structure", "foot", "motor_vehicle"})

# Municipalities (P-codes: names are not unique in Nepal-wide data). Confirmed by the project owner on 2026-10-07.
# (한국어: 지자체는 이름이 겹칠 수 있어 코드(P-code)로 고릅니다. 확정 4곳과 보류 7곳.)
CONFIRMED = {"NP0329402": "Gosaikunda", "NP0328301": "Bidur", "NP0329404": "Kalika", "NP0329403": "Uttargaya"}
HOLD = {"NP0329401": "Aamachhodingmo", "NP0329405": "Naukunda", "NP0328302": "Belkotgadhi", "NP0328402": "Kispang",
        "NP0328406": "Likhu", "NP0328403": "Tarakeshwor", "NP0328404": "Suryagadhi"}
ANCHORS = {  # lon, lat (OSM Nominatim, geocoded once in week 1)  기준점: 경도, 위도
    "Rasuwagadhi": (85.3778, 28.2778), "Dhunche": (85.2961, 28.1128), "Betrawati": (85.1860, 27.9731),
    "Trishuli Bazaar": (85.1480, 27.9232), "Devighat": (85.1101, 27.8600)}

SETTLEMENTS = {  # road-side settlements used in week 1 as evidence for Kalika / Uttargaya (lon, lat)  1주차에 Kalika·Uttargaya를 포함한 근거로 쓴 길가 마을
    "Mailung": (85.2071, 28.0718), "Ramche": (85.2192, 28.0326), "Dhaibung": (85.2112, 28.0022),
    "Syafru": (85.3374, 28.1637), "Chilime": (85.3022, 28.1836)}

# Bridges that are visible in satellite imagery but missing from OSM. Checked by eye on 2026-10-09 (Esri World Imagery, zoom 18; the
# imagery itself is not stored in this repository). They are kept in a separate, flagged layer and never mixed silently into the OSM data.
# (한국어: 위성사진에는 보이지만 OSM에 없는 다리 2개. 눈으로 확인한 것이며 OSM 자료와 섞지 않고 별도 층(inferred_bridges)에 표시해 저장합니다.
#  ※ 5주차에 홍수 자료와 대조한 결과 이 두 다리는 2026년 8월 홍수에 파괴된 다리로 보입니다.)
IMAGERY_CHECKED_BRIDGES = [
    {"name": "Betrawati road bridge (Falaakhu River)", "kind": "road", "center": (85.1858, 27.9743),
     "seen": "wide concrete road bridge between the Betrawati bazaar and the paved road to the south; deck and approaches not in OSM"},
    {"name": "Syafru suspension footbridge (Bhote Koshi)", "kind": "trail", "ends": ((85.35518, 28.20907), (85.35377, 28.20878)),
     "seen": "suspension footbridge spanning the river exactly between the two mapped trail ends"},
]

# Highway classes: "road" = motor-vehicle roads and tracks, "trail" = foot/bridle/steps/etc. (everything else is ignored)
# (한국어: OSM의 길 종류(highway 꼬리표)를 두 묶음으로 나눕니다. road = 차가 다니는 길, trail = 걷는 길. 그 밖의 종류는 버립니다.)
ROAD = {"motorway", "trunk", "primary", "secondary", "tertiary", "unclassified", "residential", "service", "living_street", "road", "track"}
TRAIL = {"path", "footway", "bridleway", "steps", "pedestrian", "cycleway", "corridor"}

# %% [markdown]
# ## 1. Boundary data (week-1 result; re-created here if the files are missing)

# %%
# [한국어 설명]  1. 경계 자료: 1주차에서 쓴 HDX 지자체 경계를 (없으면) 내려받아 읽고, 후보 11곳(확정 4 + 보류 7)의 경계와 넓이를 만듭니다.
def ensure_adm3():
    """Download HDX cod-ab-npl (OCHA FIS) ADM3 + ADM0 if not present; the address is looked up via the HDX API."""
    adm3, adm0 = SRC / "npl_admin3.geojson", SRC / "npl_admin0.geojson"
    if adm3.exists() and adm0.exists():             # 이미 있으면 내려받지 않습니다
        return adm3, adm0
    pkg = requests.get("https://data.humdata.org/api/3/action/package_show", params={"id": "cod-ab-npl"}, timeout=60).json()["result"]   # HDX에 자료 목록을 물어봅니다
    res = next(r for r in pkg["resources"] if r["format"] == "GeoJSON")      # 그중 GeoJSON 형식 파일
    zpath = SRC / "npl_admin_boundaries.geojson.zip"
    sha = hashlib.sha256()                                                    # 내려받는 동안 파일 지문을 함께 계산
    with requests.get(res["url"], stream=True, timeout=300) as r, open(zpath, "wb") as f:
        r.raise_for_status()
        for chunk in r.iter_content(1 << 20):                                 # 1 MB씩 조각내어 받기
            f.write(chunk)
            sha.update(chunk)
    print("downloaded", res["url"], "| sha256", sha.hexdigest()[:16], "...")
    with zipfile.ZipFile(zpath) as z:
        for n in ("npl_admin3.geojson", "npl_admin0.geojson"):                # 필요한 두 파일만 풉니다
            z.extract(n, SRC)
    return adm3, adm0


ADM3, ADM0 = ensure_adm3()
g = gpd.read_file(ADM3)[["adm3_name", "adm3_pcode", "adm2_name", "geometry"]]               # 네팔 지자체 775개
cand = g[g.adm3_pcode.isin(list(CONFIRMED) + list(HOLD))].copy()                              # 후보 11곳
assert len(cand) == 11                                                                        # 11개가 아니면 멈춤
cand["status"] = np.where(cand.adm3_pcode.isin(list(CONFIRMED)), "confirmed", "hold")        # 확정/보류 표시
cand_u = cand.to_crs(UTM)                                                                     # 미터 좌표계로
cand_u["area_km2"] = cand_u.area / 1e6                                                        # 넓이(km²)

study_u = cand_u[cand_u.status == "confirmed"].geometry.union_all()      # == dissolved week-1 polygon (1주차에 합친 연구 지역과 같은 도형)
study_ll = gpd.GeoSeries([study_u], crs=UTM).to_crs(4326).iloc[0]                             # 경도·위도 버전
print("study area:", round(study_u.area / 1e6, 2), "km2 (week-1 value: 1267.63)")            # 1주차 값과 같은지 확인

# The files that the week-1 work leaves in data/raw/boundary are needed by weeks 3-5. If they are not there (the week-1 notebook was run in another folder), write them here
# from the same HDX boundaries, so that the later notebooks can run in this folder as well. Existing week-1 files are never overwritten.
# (한국어: 3~5주차가 1주차 경계 파일을 읽습니다. 1주차를 다른 폴더에서 돌려 파일이 없으면 여기서 같은 경계로 만들어 둡니다. 이미 있으면 덮어쓰지 않습니다.)
if not (RAW_B / "corridor_boundary.geojson").exists() or not (RAW_B / "corridor_municipalities.geojson").exists():
    conf = cand_u[cand_u.status == "confirmed"]
    members = conf.to_crs(4326).rename(columns={"adm3_name": "municipality", "adm3_pcode": "pcode", "adm2_name": "district"})[["municipality", "pcode", "district", "geometry"]].copy()
    members["area_km2"] = (conf.area / 1e6).round(2).to_numpy()
    members.to_file(RAW_B / "corridor_municipalities.geojson", driver="GeoJSON")
    gpd.GeoDataFrame({"name": ["study area (4 confirmed municipalities dissolved)"], "area_km2": [round(study_u.area / 1e6, 2)]}, geometry=[study_ll], crs=4326).to_file(RAW_B / "corridor_boundary.geojson", driver="GeoJSON")
    print("wrote the week-1 boundary files corridor_boundary.geojson and corridor_municipalities.geojson (they were missing)")

anch_u = {k: gpd.GeoSeries([Point(v)], crs=4326).to_crs(UTM).iloc[0] for k, v in ANCHORS.items()}      # 기준점을 미터 좌표계의 점으로
sett_u = {k: gpd.GeoSeries([Point(v)], crs=4326).to_crs(UTM).iloc[0] for k, v in SETTLEMENTS.items()}  # 길가 마을도 같게

# %% [markdown]
# ## 2. OSM download (Overpass via osmnx), one municipality at a time
#
# `network_type="all"` keeps every non-private way with a `highway` tag (roads, tracks, paths, footways, steps, bridleways ...).
# * The 4 confirmed municipalities are downloaded with a **2 km margin** (needed for the end-clipping test in section 7);
#   the 7 on-hold ones without margin (they are only used to judge the route).
# * Public Overpass servers are sometimes overloaded, so each piece is requested separately, from the first server that answers,
#   and **cached piece by piece** — a failed run can simply be started again.
# * **OSM changes daily**: the server's data timestamp and the download time are saved in `download_meta.json`.
#   (The public ohsome API cannot be used here: it refuses geometry downloads, it only does counts.)

# %%
# [한국어 설명]  2. OSM 내려받기: 지자체 하나씩 따로 요청하고, 조각마다 파일(parquet)로 저장해 둡니다. 공개 서버가 바쁘면 다음 서버로 넘어가며 재시도합니다.
#   저장해 둔 조각이 있으면 다시 내려받지 않으므로 중간에 끊겨도 이어서 돌릴 수 있습니다. OSM은 매일 바뀌므로 받은 시각·서버 시각도 함께 기록합니다.
import time

ENDPOINTS = ["https://overpass-api.de/api", "https://maps.mail.ru/osm/tools/overpass/api",
             "https://overpass.private.coffee/api", "https://overpass.kumi.systems/api"]   # 시도해 볼 Overpass 서버 목록(앞에서부터)
# Week 9 (2026-12-03): the network is built from the OSM state of the day before the flood, 2026-08-25 (syllabus week 2). Weeks 2-8 used the state of
# 2026-10-07 (its pieces are kept in data/raw/osm/chunks; BP_OSM_DATE=2026-10-07 rebuilds that network). Dated ("attic") queries are answered by overpass-api.de only.
# (한국어: 9주차부터 홍수 전날(2026-08-25) OSM으로 네트워크를 만듭니다. 예전(2026-10-07) 조각은 data/raw/osm/chunks에 그대로 있고, BP_OSM_DATE=2026-10-07로 다시 만들 수 있습니다.)
OSM_DATE = os.environ.get("BP_OSM_DATE", "2026-08-25")
if OSM_DATE == "2026-10-07":
    CHUNKS = OSM / "chunks"                        # 조각 캐시 폴더 (2~8주차)
else:
    CHUNKS = WORK / f"data/raw/osm_{OSM_DATE}/chunks"   # 조각 캐시 폴더 (9주차~: 홍수 전날)
    ENDPOINTS = ["https://overpass-api.de/api"]    # 과거 시점 질의를 받는 서버
    ox.settings.overpass_settings = "[out:json][timeout:{timeout}]{maxsize}" + f'[date:"{OSM_DATE}T00:00:00Z"]'
CHUNKS.mkdir(parents=True, exist_ok=True)
ox.settings.use_cache = False          # we cache whole pieces ourselves (below) (osmnx 자체 캐시는 끄고 조각 단위로 직접 저장합니다)
ox.settings.overpass_rate_limit = False            # 서버의 대기 시간 확인을 건너뜁니다(서버가 자주 응답하지 않아서)
ox.settings.requests_timeout = 240                 # 요청 하나를 최대 240초 기다립니다


def server_timestamp(ep):
    """Data timestamp of an Overpass server, or None if it does not answer quickly."""
    try:
        r = requests.get(ep + "/timestamp", headers={"User-Agent": ox.settings.http_user_agent}, timeout=10)
        return r.text.strip()[:20] if r.ok and r.text.strip() else None
    except requests.RequestException:
        return None


def explain(ep):
    """What does this server answer to a tiny test query? (so that a failure message can say why)"""
    try:
        r = requests.post(ep + "/interpreter", data={"data": "[out:json][timeout:5];node(1);out count;"},
                          headers={"User-Agent": ox.settings.http_user_agent}, timeout=20)
        return f"HTTP {r.status_code} {r.reason}: {' '.join(r.text.split())[:90]}"
    except requests.RequestException as e:
        return type(e).__name__


def tidy(df):
    """Lists -> 'a;b' strings so that the table can be stored as parquet."""
    out = df.copy()
    for c in out.columns:
        if c != "geometry" and out[c].dtype == object:
            out[c] = out[c].map(lambda v: ";".join(map(str, v)) if isinstance(v, (list, tuple)) else v)   # 목록이 든 칸은 "a;b" 글자로 바꿔야 parquet로 저장됩니다
    return out


FAILS = {ep: 0 for ep in ENDPOINTS}  # servers that failed before are tried last (실패한 서버는 뒤로 미룹니다)


def fetch_chunk(poly_ll, tag, tries=3):
    """폴리곤(경도·위도) 하나의 길을 내려받아 tag 이름으로 저장합니다. 이미 저장돼 있으면 읽기만 하고, 서버 순서를 바꿔 가며 tries번 시도합니다."""
    nf, ef, mf = CHUNKS / f"{tag}_nodes.parquet", CHUNKS / f"{tag}_edges.parquet", CHUNKS / f"{tag}.json"   # 점, 선, 받은 정보 파일
    if nf.exists() and ef.exists() and mf.exists():                                                            # 세 파일이 다 있으면 이미 받은 조각
        return json.loads(mf.read_text())
    for attempt in range(tries):
        for ep in sorted(ENDPOINTS, key=lambda e: (FAILS[e], ENDPOINTS.index(e))):        # 실패 횟수가 적은 서버부터
            ox.settings.overpass_url = ep
            t0 = time.time()
            try:
                # simplify=False: 아직 합치지 않은 원본 그래프를 받습니다(합치기는 3절에서 다리·길 종류를 보존하며 직접). truncate_by_edge: 경계에 걸친 선도 남깁니다
                G = ox.graph_from_polygon(poly_ll, network_type="all", simplify=False, retain_all=True, truncate_by_edge=True)
            except Exception as e:
                FAILS[ep] += 1
                print(f"   {tag}: {ep} failed after {time.time() - t0:.0f} s ({type(e).__name__}); the server says: {explain(ep)}; trying the next server")
                continue
            n, e_ = ox.graph_to_gdfs(G)                                              # 그래프를 점 표와 선 표로
            tidy(n).to_parquet(nf)
            tidy(e_.reset_index()).to_parquet(ef)
            meta = {"tag": tag, "server": ep, "server_data_timestamp": server_timestamp(ep), "seconds": round(time.time() - t0),
                    "downloaded_utc": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"), "nodes": len(n), "edges": len(e_)}   # 받은 서버·시각·크기 기록
            mf.write_text(json.dumps(meta))
            return meta
        print(f"   {tag}: no server answered (attempt {attempt + 1}/{tries}); waiting 30 s")
        time.sleep(30)
    raise RuntimeError(
        f"could not download {tag}. HTTP 403/406 = the server refuses this client (a blocked or shared address: wait and run the cell again, or set CONTACT "
        "to your real e-mail); HTTP 5xx or time-outs = the public servers are overloaded (wait a few minutes and run "
        "the cell again). Pieces that are finished are kept, so nothing is downloaded twice.")


metas = []
for r in cand_u.itertuples():                                                         # 후보 11곳을 하나씩
    margin = 2000 if r.status == "confirmed" else 0                                    # 확정 4곳은 2 km 여백을 두고 받습니다(7절의 끝 자르기 시험용)
    poly = gpd.GeoSeries([r.geometry.buffer(margin)], crs=UTM).to_crs(4326).iloc[0]
    m = fetch_chunk(poly, r.adm3_pcode)
    metas.append({**m, "municipality": r.adm3_name, "margin_m": margin})
    print(f"{r.adm3_name:15s} nodes {m['nodes']:>7,} edges {m['edges']:>7,}  server {m['server'].split('/')[2]}  ({m['seconds']} s, data {m.get('server_data_timestamp', m.get('osm_date'))})")
META = CHUNKS.parent / "download_meta.json"
META.write_text(json.dumps({"osmnx": ox.__version__, "network_type": "all", "pieces": metas}, indent=1))   # 받은 조각들의 기록을 한 파일로

# Put the pieces together (an edge that shows up in two pieces is kept once)
# (한국어: 조각을 하나로 합칩니다. 두 조각에 걸친 선·점은 한 번만 남깁니다.)
nodes_all = pd.concat([gpd.read_parquet(CHUNKS / f"{p}_nodes.parquet") for p in cand_u.adm3_pcode])
edges_all = pd.concat([gpd.read_parquet(CHUNKS / f"{p}_edges.parquet") for p in cand_u.adm3_pcode])
nodes_all = nodes_all[~nodes_all.index.duplicated()]                                   # 같은 점 번호가 두 번 나오면 하나만
edges_all["osmid"] = edges_all["osmid"].astype(str)
edges_all = edges_all.drop_duplicates(["u", "v", "osmid"])                             # 같은 선(양 끝 점 + OSM 번호) 중복 제거
edges_all["key"] = edges_all.groupby(["u", "v"]).cumcount()                            # 같은 두 점 사이에 선이 여럿이면 0, 1, 2... 번호
G_raw = ox.graph_from_gdfs(gpd.GeoDataFrame(nodes_all, geometry="geometry", crs=4326), gpd.GeoDataFrame(edges_all.set_index(["u", "v", "key"]), geometry="geometry", crs=4326))   # 표를 다시 그래프로
print("raw graph:", len(G_raw.nodes), "nodes,", len(G_raw.edges), "edges")

# %% [markdown]
# ## 3. Build the graph
#
# * Simplify (merge degree-2 chains) **but never merge across a change of `bridge` or `highway`**, so every bridge stays its own edge
#   and every edge has one highway class.
# * Make it undirected (for access/connectivity a footpath or road can be used both ways; one-way rules are ignored in this project).
# * Classify: `road` / `trail`; flag bridges.

# %%
# [한국어 설명]  3. 그래프 만들기: ① 길의 모양을 따라 찍힌 중간 점을 없애 한 조각으로 합칩니다(단, 다리 여부나 길 종류가 바뀌는 곳은 합치지 않음).
#   ② 방향을 없앱니다(일방통행은 무시: 접근성에서는 길을 양방향으로 씁니다). ③ road/trail로 나누고 다리를 표시합니다.
G_s = ox.simplify_graph(G_raw, edge_attrs_differ=["bridge", "highway"])     # 다리·길 종류가 바뀌는 곳에서는 합치지 않으며 중간 점만 제거
G_u = ox.convert.to_undirected(G_s)                                        # 방향 없는 그래프
nodes, edges = ox.graph_to_gdfs(G_u)                                       # 점 표, 선 표


def first(v):
    """OSM 꼬리표 값이 목록("a;b" 또는 [a, b])이면 첫 번째 값만 씁니다."""
    if isinstance(v, (list, tuple)):
        return v[0]
    return v.split(";")[0] if isinstance(v, str) else v


def is_bridge(v):
    """bridge 꼬리표가 "no"나 빈 값이 아니면 다리로 봅니다(yes, viaduct, suspension 등)."""
    vals = v if isinstance(v, (list, tuple)) else (v.split(";") if isinstance(v, str) else [v])
    return any(isinstance(x, str) and x not in ("no", "") for x in vals)


edges = edges.reset_index()                                   # columns u, v, key (양 끝 점 번호와 순번을 열로)
edges["hw"] = edges["highway"].map(first)                      # 길 종류(highway)
edges["grp"] = np.where(edges.hw.isin(ROAD), "road", np.where(edges.hw.isin(TRAIL), "trail", "other"))   # road / trail / other
edges["is_bridge"] = edges["bridge"].map(is_bridge) if "bridge" in edges else False                       # 다리 여부


def is_restricted(v):
    """access=private / access=no: the way exists, but ordinary people may not use it (e.g. border or hydropower roads)."""
    vals = v if isinstance(v, (list, tuple)) else (v.split(";") if isinstance(v, str) else [])
    return any(x in ("private", "no") for x in vals)


edges["restricted"] = edges["access"].map(is_restricted) if "access" in edges else False   # 일반인 출입이 제한된 길 표시
edges = edges[edges.grp != "other"].copy()                    # road·trail이 아닌 종류는 버립니다
edges_u = edges.to_crs(UTM)                                   # 미터 좌표계 버전
edges_u["length_m"] = edges_u.length                          # 조각 길이(m)
nodes_u = nodes.to_crs(UTM)
print(f"graph: {len(nodes)} nodes, {len(edges)} edges | road {int((edges.grp=='road').sum())}, trail {int((edges.grp=='trail').sum())}, bridges {int(edges.is_bridge.sum())}")

# Undirected graph over the kept edges (this is the object all analyses below use)
# (한국어: 남긴 선으로 방향 없는 다중 그래프를 만듭니다. 아래 모든 분석이 이 그래프를 씁니다. MultiGraph = 같은 두 점 사이에 선이 여럿이어도 됨)
G = nx.MultiGraph()
for r in edges_u.itertuples():
    G.add_edge(r.u, r.v, key=r.key, length=r.length_m, grp=r.grp, is_bridge=r.is_bridge, restricted=r.restricted, idx=r.Index)


def snap(point, sub=None):
    """Nearest graph node to a UTM point (optionally only among the nodes of `sub`)."""
    # (설명) 점 하나에서 가장 가까운 그래프 점의 (번호, 거리 m). sub를 주면 그 그래프의 점들 중에서만 찾습니다.
    ids = np.array(list(sub.nodes)) if sub is not None else nodes_u.index.to_numpy()
    xy = np.column_stack([nodes_u.loc[ids].geometry.x, nodes_u.loc[ids].geometry.y])
    d = np.hypot(xy[:, 0] - point.x, xy[:, 1] - point.y)
    return ids[d.argmin()], float(d.min())


# %% [markdown]
# ## 4. What does the network look like? (candidate area and study area)

# %%
# [한국어 설명]  4. 네트워크의 규모: 후보 11곳 전체와 연구 지역(경계에 닿는 선)에서 길 종류별 개수·길이·다리 수를 셉니다.
inside = edges_u.intersects(study_u)                                 # edges touching the study area (end stubs kept) (경계에 닿는 선: 경계 밖으로 삐져나온 끝도 남김)
edges_u["in_study"] = inside


def summarize(df):
    """길 종류(road/trail)와 세부 종류(hw)별 선 개수, 길이(km), 다리 선 수."""
    t = df.groupby(["grp", "hw"]).agg(edges=("u", "size"), km=("length_m", lambda s: s.sum() / 1000),
                                      bridge_edges=("is_bridge", "sum")).reset_index()
    return t.sort_values(["grp", "km"], ascending=[True, False])


tab_cand = summarize(edges_u)                                         # 후보 11곳 전체
tab_study = summarize(edges_u[edges_u.in_study])                      # 연구 지역
print("study area (edges touching the polygon):")
display(tab_study.round(1))
tot = lambda df: pd.Series({"edges": len(df), "km": df.length_m.sum() / 1000, "road_km": df[df.grp == "road"].length_m.sum() / 1000,
                            "trail_km": df[df.grp == "trail"].length_m.sum() / 1000, "bridges": int(df.is_bridge.sum()),
                            "bridge_km": df[df.is_bridge].length_m.sum() / 1000})   # 합계 표 한 줄을 만드는 함수(선 수, 총 길이, 도로·오솔길 길이, 다리 수와 길이)
totals = pd.DataFrame({"candidate_area": tot(edges_u), "study_area": tot(edges_u[edges_u.in_study])}).round(1)
display(totals)

# %% [markdown]
# ## 5. Is the network connected? Where is the real corridor route?
#
# OSM is a volunteer map: a road can be present but not joined to its neighbour. So we do not assume the corridor is connected — we measure it.
# 1. Split the network (roads + trails) into **connected pieces** and see which piece each anchor/settlement falls in.
# 2. For every piece that is not the main one, measure the **gap** to the main piece (closest approach).
# 3. Find the **fastest route** (travel time with assumed speeds: road 25, track 12, footpath 4 km/h — an assumption, not a measurement, used only to
#    prefer roads over footpaths) from Trishuli Bazaar to the main piece's node nearest Rasuwagadhi, and see which municipalities it runs through.
# 4. If the study-area network itself is broken, test what would change if the **smallest gap were bridged** (sensitivity only: the bridge is a
#    temporary link, clearly marked, and is **not** written into the saved network).

# %%
# [한국어 설명]  5. 연결성: 자원봉사자가 그린 지도는 길이 있어도 이웃 길과 이어지지 않을 수 있습니다. 그래서 "이어져 있다"고 가정하지 않고 잽니다.
#   ① 네트워크를 서로 이어진 덩어리(섬)로 나누고, 기준점·마을이 어느 섬에 있는지 봅니다.  ② 주 덩어리가 아닌 섬마다 주 덩어리까지의 간격(틈)을 잽니다.
#   ③ Trishuli Bazaar에서 북쪽 끝까지 가장 빠른 길(가정 속도 기준)을 찾아 어느 지자체를 지나는지 봅니다.
#   ④ 끊긴 틈이 강 위인지 확인하고, 틈을 임시로 이었을 때(지도 B/C)와 위성사진으로 확인한 다리를 더했을 때(지도 D) 경로가 어떻게 달라지는지 봅니다.
comps = sorted(nx.connected_components(G), key=len, reverse=True)           # 서로 이어진 점 덩어리(섬)를 큰 것부터
cid = {n: i for i, c in enumerate(comps) for n in c}                          # 점 번호 -> 섬 번호
main_comp = comps[0]                                                           # 가장 큰 섬 = 주 덩어리
print(f"{len(comps)} connected pieces (roads + trails); the largest has {len(main_comp):,} nodes = {100 * len(main_comp) / G.number_of_nodes():.0f}% of all nodes")

rows = []
for name, pt in {**anch_u, **sett_u}.items():                                  # 기준점·마을마다
    n, d = snap(pt)                                                            # 가장 가까운 점과 거리
    rows.append({"place": name, "nearest_node_m": round(d), "piece": cid[n], "piece_nodes": len(comps[cid[n]]), "in_main_piece": cid[n] == 0})   # 어느 섬에 있는가
conn_tab = pd.DataFrame(rows)
display(conn_tab)


def node_xy(c):
    """점 번호 집합 c의 (번호 목록, 좌표 배열)."""
    ids = list(c)
    return ids, np.array([[nodes_u.geometry[n].x, nodes_u.geometry[n].y] for n in ids])


def closest(c1, c2):
    """Closest pair of nodes (one from each piece), by brute force in blocks."""
    # (설명) 두 섬 c1, c2에서 서로 가장 가까운 점 쌍과 그 거리를 찾습니다. 모든 쌍의 거리를 계산하되 메모리를 아끼려고 500개씩 나눠 봅니다.
    i1, a = node_xy(c1)
    i2, b = node_xy(c2)
    best = (1e18, None, None)
    for st in range(0, len(a), 500):
        d = np.hypot(a[st:st + 500, None, 0] - b[None, :, 0], a[st:st + 500, None, 1] - b[None, :, 1])   # 500 × (c2 점 수) 거리 행렬
        k = np.unravel_index(d.argmin(), d.shape)                                                         # 가장 작은 거리의 위치
        if d[k] < best[0]:
            best = (float(d[k]), i1[st + k[0]], i2[k[1]])
    return best


def lonlat(n):
    """점 번호 n의 (경도, 위도)를 소수 다섯째 자리까지."""
    p = gpd.GeoSeries([nodes_u.geometry[n]], crs=UTM).to_crs(4326).iloc[0]
    return round(p.x, 5), round(p.y, 5)


# Rivers (OSM waterway=river/canal): a gap that crosses a river is a place where a BRIDGE would be needed.
# (한국어: 강 자료. 끊긴 틈이 강을 가로지르면 거기에는 다리가 필요했을 것이라는 단서가 됩니다.)
def overpass_json(query, tries=3):
    """Overpass 서버에 질의문(query)을 보내 JSON 결과를 받습니다. 서버를 바꿔 가며 tries번 시도합니다."""
    for attempt in range(tries):
        for ep in sorted(ENDPOINTS, key=lambda e: (FAILS[e], ENDPOINTS.index(e))):
            try:
                r = requests.post(ep + "/interpreter", data={"data": query}, headers={"User-Agent": ox.settings.http_user_agent}, timeout=300)
                if r.ok and r.text.lstrip().startswith("{"):                 # 정상 응답(JSON)이면 돌려줌
                    return r.json()
            except requests.RequestException:
                pass
            FAILS[ep] += 1
        time.sleep(30)
    raise RuntimeError("no Overpass server answered - run this cell again later")


RIVERS = OSM / "rivers.json"
if not RIVERS.exists():                                                         # 한 번만 내려받아 저장해 둡니다
    w_, s_, e_, n_ = gpd.GeoSeries([cand_u.geometry.union_all()], crs=UTM).to_crs(4326).total_bounds   # 후보 지역을 감싸는 네모 (서, 남, 동, 북)
    RIVERS.write_text(json.dumps(overpass_json(f'[out:json][timeout:240];way["waterway"~"^(river|canal)$"]({s_},{w_},{n_},{e_});out tags geom;')))   # 강·운하 선을 받는 Overpass 질의
riv = [(el["tags"].get("name") or el["tags"].get("waterway"), LineString([(p["lon"], p["lat"]) for p in el["geometry"]]))
       for el in json.loads(RIVERS.read_text())["elements"] if el["type"] == "way" and len(el.get("geometry", [])) >= 2]
rivers_u = gpd.GeoDataFrame({"name": [a for a, _ in riv]}, geometry=[b for _, b in riv], crs=4326).to_crs(UTM)
print(len(rivers_u), "river/canal ways in the candidate area")


def crosses_river(lonlat_a, lonlat_b, tol=20):
    """Names of rivers that the straight link between two points crosses (or comes within `tol` m of)."""
    seg = gpd.GeoSeries([LineString([lonlat_a, lonlat_b])], crs=4326).to_crs(UTM).iloc[0]
    return sorted({str(n) for n, g_ in zip(rivers_u.name, rivers_u.geometry) if seg.distance(g_) <= tol})


def map_links(lon, lat):
    """그 위치를 OSM 지도와 위성지도(구글)에서 바로 열 수 있는 주소 두 개."""
    return f"https://www.openstreetmap.org/#map=18/{lat}/{lon}", f"https://www.google.com/maps/@{lat},{lon},300m/data=!3m1!1e3"


# gaps between the main piece and the pieces that contain the anchors / settlements but are not the main piece
# (한국어: 기준점·마을이 들어 있지만 주 덩어리가 아닌 섬마다, 주 덩어리와의 간격(틈)을 구합니다.)
gap_rows, seen = [], set()
for name, pt in {**anch_u, **sett_u}.items():
    n, _ = snap(pt)
    i = cid[n]
    if i == 0 or i in seen:                                                    # 주 덩어리이거나 이미 본 섬이면 건너뜀
        continue
    seen.add(i)
    d, n_main, n_piece = closest(main_comp, comps[i])                          # 주 덩어리와 이 섬의 가장 가까운 점 쌍
    gap_rows.append({"piece_of": name, "piece": i, "piece_nodes": len(comps[i]), "gap_m": round(d),
                     "main_side_lonlat": lonlat(n_main), "piece_side_lonlat": lonlat(n_piece),
                     "piece_side_in_nepal": bool(g.to_crs(UTM).contains(nodes_u.geometry[n_piece]).any()),      # 섬 쪽 점이 네팔 안인가(국경 밖 길 구분)
                     "crosses_river": ", ".join(crosses_river(lonlat(n_main), lonlat(n_piece))) or "-"})        # 틈이 가로지르는 강 이름
gaps = pd.DataFrame(gap_rows)
display(gaps)

# The national highway alone (trunk / primary / secondary): in how many pieces is it, and where does it break?
# (한국어: 간선도로(trunk/primary/secondary)만 따로 보아, 몇 덩어리로 나뉘고 어디서 끊기는지 봅니다.)
main_rd = edges_u[edges_u.hw.isin(["trunk", "primary", "secondary"])].copy()
Gp = nx.Graph()
Gp.add_edges_from(zip(main_rd.u, main_rd.v))
pcs = sorted(nx.connected_components(Gp), key=len, reverse=True)
pcid = {n: i for i, c in enumerate(pcs) for n in c}
main_rd["piece"] = main_rd.u.map(pcid)                                         # 간선 조각마다 덩어리 번호
cen_ll = gpd.GeoSeries(main_rd.geometry.interpolate(0.5, normalized=True), crs=UTM).to_crs(4326)   # 조각 중점의 경도·위도
main_rd["lat"], main_rd["lon"] = cen_ll.y.values, cen_ll.x.values
as_text = lambda v: ";".join(map(str, v)) if isinstance(v, (list, tuple)) else ("-" if pd.isna(v) else str(v))   # 값을 글자로(목록은 "a;b", 없으면 "-")
main_rd["ref_txt"] = main_rd["ref"].map(as_text) if "ref" in main_rd else "-"   # 도로 번호(ref, 예: NH18)
hw_pieces = (main_rd.groupby("piece").agg(edges=("u", "size"), km=("length_m", lambda x: round(x.sum() / 1000, 1)), lat_from=("lat", "min"), lat_to=("lat", "max"),
                                          refs=("ref_txt", lambda x: ",".join(sorted(set(x)))))
             .sort_values("km", ascending=False).round(3).reset_index())          # 덩어리별 조각 수·길이·위도 범위·도로 번호
print("trunk/primary/secondary road, connected pieces (largest first):")
display(hw_pieces.head(8))

# --- routes -----------------------------------------------------------------------------------------------------------
# (한국어: 경로 — Trishuli Bazaar에서 북쪽 끝까지 "시간이 가장 짧은 길"을 찾습니다. 속도는 도로를 오솔길보다 선호하게 하려는 가정일 뿐 측정값이 아닙니다.)
SPEED_KMH = {"road": 25.0, "track": 12.0, "trail": 4.0}   # ASSUMED average speeds (not measured); only used to prefer roads over footpaths


def minutes(length_m, hw, grp):
    """길 조각을 지나는 시간(분) = 길이(km) ÷ 속도(km/h) × 60."""
    v = SPEED_KMH["track"] if hw == "track" else SPEED_KMH[grp]
    return length_m / 1000 / v * 60


for _, _, _, d in G.edges(keys=True, data=True):
    d["tmin"] = minutes(d["length"], edges_u.loc[d["idx"], "hw"], d["grp"])      # 모든 선에 시간(tmin)을 붙입니다

G_main = G.subgraph(main_comp)                                                    # 주 덩어리만의 그래프
t_node, t_d = snap(anch_u["Trishuli Bazaar"], G_main)                             # 경로의 남쪽 끝: Trishuli Bazaar에서 가장 가까운 주 덩어리의 점
s_node, s_d = snap(anch_u["Rasuwagadhi"], G_main)                                 # 경로의 북쪽 끝: Rasuwagadhi에서 가장 가까운 주 덩어리의 점(국경 마을 자체는 주 덩어리에 없음)
print(f"route ends: Trishuli Bazaar node {t_d:.0f} m from the anchor; north end = main-piece node {s_d:.0f} m from Rasuwagadhi")
roads_only = G.edge_subgraph([(r.u, r.v, r.key) for r in edges_u[edges_u.grp == "road"].itertuples()])   # 차가 다니는 길만의 그래프
roads_connected = s_node in roads_only and t_node in roads_only and nx.has_path(roads_only, t_node, s_node)   # 도로만으로 이어지는가
print("connected by motor roads alone:", roads_connected)


def best_route(Gx):
    """그래프 Gx에서 t_node → s_node의 시간이 가장 짧은 경로. 반환: (경로를 이루는 길 조각 표, 걸리는 시간(시간 단위), 임시로 이은 구간 길이 m)."""
    p = nx.shortest_path(Gx, t_node, s_node, weight="tmin")                     # 점 번호 목록
    idx, inferred_m, hours = [], 0.0, 0.0
    for a, b in zip(p[:-1], p[1:]):                                              # 이웃한 두 점마다
        k = min(Gx[a][b], key=lambda k: Gx[a][b][k]["tmin"])                     # 같은 두 점 사이 선이 여럿이면 가장 빠른 것
        d = Gx[a][b][k]
        hours += d["tmin"] / 60
        if d.get("inferred"):                                                    # 지도에 없는 임시·확인 연결이면 길이만 따로 합산
            inferred_m += d["length"]
        else:
            idx.append(d["idx"])
    return edges_u.loc[idx].copy(), hours, inferred_m


def route_summary(label, r, hours, inferred_m):
    """경로 r의 요약 한 줄(길이, 시간, 오솔길 길이, 다리 수, 경계 밖 길이, 출입제한 길이)과 지자체별 통과 길이."""
    by = {x.adm3_name: r.geometry.intersection(x.geometry).length.sum() / 1000 for x in cand_u.itertuples()}   # 지자체마다 경로가 지나는 길이(km)
    km = r.length_m.sum() / 1000 + inferred_m / 1000
    row = {"variant": label, "km": round(km, 1), "hours": round(hours, 1), "trail_km": round(r[r.grp == "trail"].length_m.sum() / 1000, 1),
           "bridges": int(r.is_bridge.sum()), "km_outside_polygon": round(r.geometry.difference(study_u).length.sum() / 1000, 1),
           "restricted_km": round(r[r.restricted].length_m.sum() / 1000, 1), "inferred_link_m": round(inferred_m)}
    by["(not a candidate municipality)"] = max(0.0, r.length_m.sum() / 1000 - sum(by.values()))   # 후보 11곳 밖을 지나는 길이
    return row, by


# Variant A: the network exactly as downloaded
# (한국어: 지도 A — 내려받은 그대로)
route0, h0, inf0 = best_route(G)
row0, by0 = route_summary("A: as downloaded", route0, h0, inf0)

# Is the network inside the 4-municipality polygon connected from Trishuli to the north end?
# (한국어: 4개 지자체 경계 안만 보았을 때 Trishuli에서 북쪽 끝까지 이어지는가?)
sel_in = edges_u[edges_u.intersects(study_u)]
Gi = nx.Graph()
Gi.add_edges_from(zip(sel_in.u, sel_in.v))
pieces_in = sorted(nx.connected_components(Gi), key=len, reverse=True)
pid_in = {n: i for i, c in enumerate(pieces_in) for n in c}
print(f"inside the study polygon the network is split into {len(pieces_in)} pieces (largest {len(pieces_in[0]):,} nodes)")
inner_gap, link = None, None
if t_node in pid_in and s_node in pid_in and pid_in[t_node] != pid_in[s_node]:      # 두 끝이 서로 다른 섬이면 그 사이 틈을 잽니다
    dgap, nA, nB = closest(pieces_in[pid_in[t_node]], pieces_in[pid_in[s_node]])
    inner_gap = {"gap_m": round(dgap), "south_side_lonlat": lonlat(nA), "north_side_lonlat": lonlat(nB),
                 "crosses_river": crosses_river(lonlat(nA), lonlat(nB))}
    print(f"Trishuli piece and north-end piece are {dgap:.0f} m apart at {lonlat(nA)} / {lonlat(nB)}; the link crosses: {inner_gap['crosses_river'] or 'no mapped river'}")
    GAP_TOL_M = 250   # only a small gap is bridged for the sensitivity test (민감도 시험에서는 작은 틈만 임시로 잇습니다)
    if dgap <= GAP_TOL_M:
        link = (nA, nB, dgap)

# Variant B (sensitivity): the same network with that one small gap bridged by a temporary link
# (한국어: 지도 B — 그 틈 하나를 임시 선으로 이은 민감도 시험. 이 임시 연결은 저장하는 네트워크에 넣지 않습니다.)
if link:
    G_fix = G.copy()
    G_fix.add_edge(link[0], link[1], key="inferred", length=link[2], grp="road", is_bridge=False, inferred=True, idx=None,
                   tmin=minutes(link[2], "unclassified", "road"))
    route1, h1, inf1 = best_route(G_fix)
    row1, by1 = route_summary("B: 194 m test link at the track ends (not a real crossing)", route1, h1, inf1)
    # Variant C: as B, but ordinary public access only (edges tagged access=private / access=no are removed)
    # (한국어: 지도 C — B에서 출입 제한 길(private/no)을 뺀 것)
    G_pub = G_fix.copy()
    G_pub.remove_edges_from([(a, b, k) for a, b, k, d in G_pub.edges(keys=True, data=True) if d.get("restricted")])
    n_restricted = int(edges_u.restricted.sum())
    if s_node in G_pub and t_node in G_pub and nx.has_path(G_pub, t_node, s_node):
        route2, h2, inf2 = best_route(G_pub)
        row2, by2 = route_summary("C: as B, public-access edges only", route2, h2, inf2)
        print(f"public-access-only route: {row2['km']} km (restricted edges in the network: {n_restricted})")
    else:
        route2, row2, by2 = None, {"variant": "C: as B, public-access edges only", "km": None, "hours": None, "note": "no route without restricted edges"}, {}
        print("NO route from Trishuli Bazaar to the north end without restricted (private/no-access) edges")
    # Variant D: OSM + the bridges seen in satellite imagery (IMAGERY_CHECKED_BRIDGES). The reference network for the next steps.
    # (한국어: 지도 D — OSM + 위성사진으로 확인한 다리 2개. 3~4주차의 기준 네트워크입니다. ※ 5주차: 이 다리들은 홍수에 파괴된 것으로 보이므로 D는 홍수 이전에 가까운 상태입니다.)
    checked_links, inferred_rows, G_chk = [], [], G.copy()
    utm_pt = lambda ll: gpd.GeoSeries([Point(*ll)], crs=4326).to_crs(UTM).iloc[0]   # (경도, 위도)를 미터 좌표계의 점으로
    for b in IMAGERY_CHECKED_BRIDGES:
        if "center" in b:        # bridge position known, approaches not mapped: join the Trishuli piece and the north piece through it
            # (한국어: 다리 위치만 알고 양쪽 접속로가 지도에 없는 경우: 다리 중심을 지나게 두 섬의 가장 가까운 점을 잇습니다)
            c_ = utm_pt(b["center"])
            na = min(pieces_in[pid_in[t_node]], key=lambda n: nodes_u.geometry[n].distance(c_))
            nb = min(pieces_in[pid_in[s_node]], key=lambda n: nodes_u.geometry[n].distance(c_))
            L = nodes_u.geometry[na].distance(c_) + nodes_u.geometry[nb].distance(c_)
            geom = LineString([nodes_u.geometry[na], c_, nodes_u.geometry[nb]])
        else:                    # footbridge between two mapped trail ends
            # (한국어: 지도에 있는 두 오솔길 끝 사이를 잇는 출렁다리)
            na, _ = snap(utm_pt(b["ends"][0]))
            nb, _ = snap(utm_pt(b["ends"][1]))
            L = nodes_u.geometry[na].distance(nodes_u.geometry[nb])
            geom = LineString([nodes_u.geometry[na], nodes_u.geometry[nb]])
        G_chk.add_edge(na, nb, key="checked", length=L, grp=b["kind"], is_bridge=True, inferred=True, idx=None, restricted=False,
                       tmin=minutes(L, "unclassified" if b["kind"] == "road" else "path", b["kind"]))
        checked_links.append((na, nb, L))
        inferred_rows.append({"name": b["name"], "kind": b["kind"], "length_m": round(L), "seen": b["seen"],
                              "evidence": "satellite imagery (Esri World Imagery), checked by eye 2026-10-09", "geometry": geom})   # 근거를 함께 저장
    inferred_bridges = gpd.GeoDataFrame(inferred_rows, geometry="geometry", crs=UTM)    # 확인한 다리 2개의 표(별도 층으로 저장됨)
    routeD, hD, infD = best_route(G_chk)
    rowD, byD = route_summary("D: OSM + imagery-checked bridges", routeD, hD, infD)
    Gcomps = sorted(nx.connected_components(G_chk), key=len, reverse=True)
    cidD = {n: i for i, c in enumerate(Gcomps) for n in c}
    conn_tab["in_main_piece_with_checked_bridges"] = [cidD[snap(pt)[0]] == 0 for pt in {**anch_u, **sett_u}.values()]   # 다리를 더하면 어떤 마을이 주 덩어리에 합류하는가
    print(f"with the two checked bridges: {len(Gcomps)} pieces, main piece {len(Gcomps[0]):,} nodes; route {rowD['km']} km")
    display(conn_tab)
    variants = pd.DataFrame([row0, row1, row2, rowD])                                    # 지도 4종의 경로 요약표
    by_tab = pd.DataFrame({"A_as_downloaded_km": by0, "B_194m_test_link_km": by1, "C_public_only_km": by2, "D_checked_bridges_km": byD}).round(2)   # 지자체별 통과 길이
else:
    # Week 9 (OSM of 2026-08-25): Trishuli and the north end are already connected, so no bridge has to be added from imagery; an empty layer is saved.
    # (한국어: 9주차 홍수 전날 OSM에서는 두 끝이 이미 이어져 있어 위성사진 다리를 더할 필요가 없습니다. 빈 층을 저장합니다.)
    route1, routeD, checked_links = None, None, []
    inferred_bridges = gpd.GeoDataFrame({"name": pd.Series(dtype=str), "kind": pd.Series(dtype=str), "length_m": pd.Series(dtype=float), "seen": pd.Series(dtype=str),
                                         "evidence": pd.Series(dtype=str)}, geometry=gpd.GeoSeries([], crs=UTM), crs=UTM)
    variants = pd.DataFrame([row0])
    by_tab = pd.DataFrame({"A_as_downloaded_km": by0}).round(2)
display(variants)
by_tab.insert(0, "status", [cand_u.set_index("adm3_name").status.get(m, "-") for m in by_tab.index])   # 지자체의 확정/보류 표시를 맨 앞 열로
route_by_muni = by_tab.reset_index().rename(columns={"index": "municipality"})
display(route_by_muni)

# the reference route used for the end-clipping test and the figures: D (OSM + imagery-checked bridges) when available
# (한국어: 끝 자르기 시험과 그림에 쓰는 기준 경로: 가능하면 D(OSM + 확인한 다리), 아니면 A)
route = routeD if routeD is not None else route0
route_label = "D (OSM + imagery-checked bridges)" if routeD is not None else "A (as downloaded)"
ref_row = rowD if routeD is not None else row0
route_km = ref_row["km"]
straight_km = anch_u["Rasuwagadhi"].distance(anch_u["Trishuli Bazaar"]) / 1000     # 직선거리(비교용)
outside_km = ref_row["km_outside_polygon"]
print(f"reference route {route_label}: {route_km} km (straight line Trishuli-Rasuwagadhi {straight_km:.1f} km); {outside_km} km outside the polygon")

# Checklist of gaps to verify with imagery: every piece of >= 20 nodes that lies within 500 m of the main piece, plus the in-polygon gap above.
# (한국어: 위성사진으로 확인해 볼 틈의 목록: 점 20개 이상인 섬 중 주 덩어리에서 500 m 이내인 것 + 위에서 잰 경계 안의 틈)
cand_rows = []
for i, c in enumerate(comps):
    if i == 0 or len(c) < 20:
        continue
    d, n_main, n_piece = closest(main_comp, c)
    if d <= 500:
        cand_rows.append({"what": f"piece #{i} ({len(c)} nodes) <-> main piece", "gap_m": round(d), "lonlat_a": lonlat(n_main), "lonlat_b": lonlat(n_piece)})
if inner_gap:
    cand_rows.append({"what": "Trishuli piece <-> north piece (inside the polygon)", "gap_m": inner_gap["gap_m"], "lonlat_a": tuple(inner_gap["south_side_lonlat"]), "lonlat_b": tuple(inner_gap["north_side_lonlat"])})
gap_candidates = pd.DataFrame(cand_rows)
if len(gap_candidates):
    gap_candidates["crosses_river"] = [", ".join(crosses_river(a, b)) or "-" for a, b in zip(gap_candidates.lonlat_a, gap_candidates.lonlat_b)]   # 강을 가로지르는가
    gap_candidates["osm_link"] = [map_links(*a)[0] for a in gap_candidates.lonlat_a]                  # 확인용 지도 주소
    gap_candidates["satellite_link"] = [map_links(*a)[1] for a in gap_candidates.lonlat_a]
    gap_candidates = gap_candidates.sort_values("gap_m").reset_index(drop=True)

    def imagery_status(lonlat_a, lonlat_b):
        """'seen' when a gap lies within 300 m of a bridge that was checked in satellite imagery, else 'not checked'."""
        mid = gpd.GeoSeries([Point((lonlat_a[0] + lonlat_b[0]) / 2, (lonlat_a[1] + lonlat_b[1]) / 2)], crs=4326).to_crs(UTM).iloc[0]   # 틈의 한가운데
        for b_ in IMAGERY_CHECKED_BRIDGES:
            ref = b_["center"] if "center" in b_ else ((b_["ends"][0][0] + b_["ends"][1][0]) / 2, (b_["ends"][0][1] + b_["ends"][1][1]) / 2)
            if gpd.GeoSeries([Point(*ref)], crs=4326).to_crs(UTM).iloc[0].distance(mid) <= 300:
                return "seen in imagery: " + b_["name"]
        return "not checked"

    gap_candidates["imagery_check"] = [imagery_status(a, b) for a, b in zip(gap_candidates.lonlat_a, gap_candidates.lonlat_b)]
display(gap_candidates[["what", "gap_m", "crosses_river", "imagery_check"]] if len(gap_candidates) else gap_candidates)

# Restricted-access ways in the study area (access=private / access=no)
# (한국어: 연구 지역의 출입 제한 길 목록)
restricted_tab = (edges_u[edges_u.in_study & edges_u.restricted].groupby(["hw", "grp"]).agg(edges=("u", "size"), km=("length_m", lambda x: round(x.sum() / 1000, 1))).reset_index())
print("restricted-access edges touching the study area:")
display(restricted_tab)

# %% [markdown]
# ## 6. How complete is OSM here? (km of way per km², by municipality)
#
# A very low density does not prove a missing road, but a municipality whose network is far sparser than its neighbours deserves caution
# when the simulation later says "this settlement loses access".

# %%
# [한국어 설명]  6. 지도가 얼마나 촘촘한가: 지자체별로 1 km²당 도로·오솔길 길이를 셉니다. 값이 아주 낮다고 길이 없다는 증거는 아니지만,
#   이웃보다 훨씬 성긴 곳은 나중에 "이 마을이 접근을 잃는다"는 결과를 더 조심해서 읽어야 합니다.
dens = []
for r in cand_u.itertuples():
    e = edges_u[edges_u.intersects(r.geometry)]                    # 이 지자체에 걸치는 선
    clip = e.geometry.intersection(r.geometry)                     # 지자체 경계 안쪽 부분만 잘라서
    L = clip.length / 1000                                         # 길이(km)
    dens.append({"municipality": r.adm3_name, "status": r.status, "area_km2": round(r.area_km2, 1),
                 "road_km": round(L[e.grp.values == "road"].sum(), 1), "trail_km": round(L[e.grp.values == "trail"].sum(), 1),
                 "bridges": int(e.is_bridge.sum())})
dens = pd.DataFrame(dens)
dens["road_km_per_km2"] = (dens.road_km / dens.area_km2).round(2)    # 1 km²당 도로 km
dens["trail_km_per_km2"] = (dens.trail_km / dens.area_km2).round(2)  # 1 km²당 오솔길 km
dens = dens.sort_values(["status", "area_km2"], ascending=[True, False])
display(dens)

# %% [markdown]
# ## 7. The two ends: what does clipping to the polygon do?
#
# Week 1 found Rasuwagadhi 83 m and Devighat 183 m from the polygon edge. For each clip rule below we ask whether the reference route
# (see section 5) survives and how many edges/bridges are lost:
# * `inside` = keep only edges lying completely inside (polygon + buffer);
# * `touching` = keep every edge that touches it (edges sticking out stay as stubs).

# %%
# [한국어 설명]  7. 양 끝: 연구 지역 경계로 길을 자르면 무엇이 잘리는가. 경계에 아주 가까운 두 끝(Rasuwagadhi 83 m, Devighat 183 m)이 잘릴 수 있습니다.
#   경계 + 여백(0~2 km)과 자르는 규칙(inside = 완전히 안에 든 선만, touching = 닿는 선은 모두)마다 기준 경로가 살아남는지, 잃는 선·다리는 몇 개인지 셉니다.
base_len = route.length_m.sum()                                      # 기준 경로의 길이(m)
rows = []
for b in (0, 250, 500, 1000, 2000):                                  # 경계에서 바깥으로 넓히는 여백(m)
    P = study_u.buffer(b)
    for rule, mask in (("inside", edges_u.within(P)), ("touching", edges_u.intersects(P))):
        sel = edges_u[mask]                                          # 이 규칙으로 남는 선
        Gs = nx.Graph()
        Gs.add_edges_from(zip(sel.u, sel.v))
        Gr = nx.Graph()
        Gr.add_edges_from(zip(sel.u, sel.v))
        for a_, b_, _ in checked_links:
            if a_ in Gr and b_ in Gr:
                Gr.add_edge(a_, b_)               # the imagery-checked bridges (route variant D) (위성사진으로 확인한 다리를 더해 경로가 이어지는지 봅니다)
        conn = s_node in Gr and t_node in Gr and nx.has_path(Gr, s_node, t_node)    # 기준 경로의 두 끝이 여전히 이어지는가
        kept_route = route[route.index.isin(sel.index)].length_m.sum()               # 기준 경로 중 남은 길이
        rows.append({"buffer_m": b, "rule": rule, "edges": len(sel), "km": round(sel.length_m.sum() / 1000, 1), "bridges": int(sel.is_bridge.sum()),
                     "components": nx.number_connected_components(Gs), "route_connected": bool(conn),
                     "route_kept_pct": round(100 * kept_route / base_len, 1)})
buf = pd.DataFrame(rows)
display(buf)

# Edges lost / cut within 1 km of each end when the polygon is used as is
# (한국어: 경계를 그대로 쓸 때 양 끝 1 km 안에서 잘리거나 밖에 놓이는 선의 수)
zone = {}
for name in ("Rasuwagadhi", "Devighat"):
    z = edges_u[edges_u.distance(anch_u[name]) <= 1000]
    zone[name] = {"edges_in_1km": len(z), "bridges_in_1km": int(z.is_bridge.sum()),
                  "fully_inside": int(z.within(study_u).sum()),                                  # 완전히 안
                  "cut_by_boundary": int((z.intersects(study_u) & ~z.within(study_u)).sum()),    # 경계에 걸쳐 잘리는 것
                  "fully_outside": int((~z.intersects(study_u)).sum()),                          # 완전히 밖
                  "route_edges_in_1km": int(z.index.isin(route.index).sum())}
zone = pd.DataFrame(zone).T
display(zone)

# %% [markdown]
# ## 8. Save the study-area network and tables
#
# Study-area network = every edge that touches the polygon (rule `touching`, buffer 0). The end-clipping decision is left to the project
# owner; the table above is the evidence for it.

# %%
# [한국어 설명]  8. 저장: 연구 지역 네트워크(3주차 이후의 입력)와 표들을 저장합니다.
#   저장하는 네트워크 = 연구 지역 경계 + 1 km 안에 닿는 모든 선(양 끝의 길이 잘리지 않게 여백을 둠). in_polygon 열로 경계 안쪽 선을 구분할 수 있습니다.
NETWORK_BUFFER_M = 1000   # analysis network = polygon + 1 km, so that paths just outside the border are not cut (see the end-clipping table)
edges_u["in_polygon"] = edges_u.in_study
e_out = edges_u[edges_u.intersects(study_u.buffer(NETWORK_BUFFER_M))].copy()           # 경계 + 1 km에 닿는 선
n_ids = set(e_out.u) | set(e_out.v)                                                    # 그 선들의 양 끝 점 번호
n_out = nodes_u[nodes_u.index.isin(n_ids)].copy()
keep = ["u", "v", "key", "osmid", "hw", "grp", "is_bridge", "restricted", "in_polygon", "length_m", "name", "ref", "surface", "access", "bridge", "tunnel", "geometry"]   # 저장할 열 (osmid: 9주차부터, 피해 기록과 길 번호로 맞출 때 씀)
e_save = e_out[[c for c in keep if c in e_out.columns]].copy()
for c in e_save.columns:
    if c != "geometry" and e_save[c].dtype == object:
        e_save[c] = e_save[c].map(lambda v: ";".join(map(str, v)) if isinstance(v, (list, tuple)) else v)   # 목록 값은 "a;b" 글자로
gpkg = PROC / "network_study_area.gpkg"                                                 # 지도 파일(GeoPackage): 층(layer) 여러 개를 한 파일에
if gpkg.exists():
    gpkg.unlink()                                                                       # 다시 돌릴 때는 지우고 새로 씁니다
e_save.to_file(gpkg, layer="edges", driver="GPKG")                                      # 층 1: 선(길 조각)
n_out[["geometry"]].to_file(gpkg, layer="nodes", driver="GPKG")                         # 층 2: 점
if inferred_bridges is not None:
    inferred_bridges.to_file(gpkg, layer="inferred_bridges", driver="GPKG", geometry_type="LineString")   # 층 3: 위성사진으로 확인한 다리(OSM과 섞지 않은 별도 층; 9주차에는 비어 있을 수 있음)
TAB = PROC / "week2_tables"
TAB.mkdir(exist_ok=True)
for name, df in {"edge_summary_study_area": tab_study, "edge_summary_candidate_area": tab_cand, "totals": totals.reset_index(), "route_variants": variants, "inferred_bridges": inferred_bridges.drop(columns="geometry") if inferred_bridges is not None else pd.DataFrame(), "gap_candidates": gap_candidates.drop(columns=["lonlat_a", "lonlat_b"], errors="ignore") if len(gap_candidates) else gap_candidates, "restricted_edges": restricted_tab, "main_road_pieces": hw_pieces, "download_pieces": pd.DataFrame(metas),
                 "route_by_municipality": route_by_muni, "connectivity_of_places": conn_tab, "gaps_to_main_piece": gaps.astype(str), "density_by_municipality": dens, "end_clipping_buffers": buf,
                 "end_zones_1km": zone.reset_index()}.items():
    df.to_csv(TAB / f"{name}.csv", index=False)                                         # 위의 표 17개를 csv로 저장
# bridges in the study area, longest first
br = e_out[e_out.is_bridge & e_out.in_polygon].copy()   # bridges inside the study polygon (the 1 km margin is not counted) (연구 지역 안의 다리)
br_ll = gpd.GeoSeries(br.geometry.centroid, crs=UTM).to_crs(4326)   # centroid in metres, then to lon/lat (중점을 미터 좌표계에서 구한 뒤 경도·위도로)
br["lon"], br["lat"] = br_ll.x.round(5).values, br_ll.y.round(5).values
br[["hw", "length_m", "name", "lon", "lat"]].sort_values("length_m", ascending=False).round({"length_m": 1}).to_csv(TAB / "bridges_study_area.csv", index=False)   # 긴 다리부터
summary = {
    "study_area_km2": round(study_u.area / 1e6, 2), "reference_route": route_label, "reference_route_km": route_km, "straight_km": round(straight_km, 1),
    "route_bridges": int(route.is_bridge.sum()), "route_outside_polygon_km": outside_km, "roads_alone_connect": bool(roads_connected),
    "route_variants": variants.to_dict("records"), "inner_gap": inner_gap, "pieces_inside_polygon": len(pieces_in),
    "route_north_end_to_Rasuwagadhi_m": round(s_d), "route_south_end_to_Trishuli_m": round(t_d),
    "pieces": len(comps), "main_piece_nodes": len(main_comp), "gaps": gaps.to_dict("records"),
    "route_by_municipality": route_by_muni.set_index("municipality")[[c for c in route_by_muni.columns if c.endswith("_km")]].to_dict(),
    "study_area": totals["study_area"].to_dict(), "candidate_area": totals["candidate_area"].to_dict(),
    "osm_download": json.loads(META.read_text()) if META.exists() else None,
}
(TAB / "week2_summary.json").write_text(json.dumps(summary, indent=2, default=str))     # 핵심 결과를 한 파일에 모읍니다
print("saved", gpkg, "|", [p.name for p in TAB.iterdir()])

# %% [markdown]
# ## 9. Figures

# %%
# [한국어 설명]  9. 그림 4장: (1) 네트워크 전체 지도, (2) 두 경로와 지자체별 통과 길이, (3) 양 끝 자르기, (4) 북쪽의 끊긴 덩어리들.
C_ROAD, C_TRAIL, C_BRIDGE, C_ROUTE = "#12343b", "#9aa8ab", "#d62828", "#f4a261"     # 도로, 오솔길, 다리, 경로의 색
STATUS_FC = {"confirmed": "#d8efe9", "hold": "#fbe3cf"}                               # 확정/보류 지자체의 바탕색


def draw_munis(ax, label=True):
    """후보 11곳을 확정(연한 초록)/보류(연한 주황)로 칠하고 연구 지역 경계를 그립니다. label=True면 지자체 이름도 적습니다."""
    for r in cand_u.itertuples():
        gpd.GeoSeries([r.geometry], crs=UTM).plot(ax=ax, facecolor=STATUS_FC[r.status], edgecolor="white", linewidth=0.8)
    gpd.GeoSeries([study_u], crs=UTM).boundary.plot(ax=ax, color="#2a9d8f", linewidth=2)
    if label:
        for r in cand_u.itertuples():
            p = r.geometry.representative_point()
            ax.annotate(r.adm3_name, (p.x, p.y), ha="center", fontsize=7.5, color="#444", bbox=dict(fc="white", ec="none", alpha=0.6, pad=1))


# Fig 1: network overview
# (한국어: 그림 1 — 후보 11곳의 OSM 네트워크. 빨간 점이 다리, 보라 마름모가 기준점)
fig, ax = plt.subplots(figsize=(9, 9))
draw_munis(ax)
edges_u[edges_u.grp == "trail"].plot(ax=ax, color=C_TRAIL, linewidth=0.5)
edges_u[edges_u.grp == "road"].plot(ax=ax, color=C_ROAD, linewidth=1.2)
bpts = edges_u[edges_u.is_bridge].geometry.centroid                                    # 다리 조각의 중점
ax.scatter(bpts.x, bpts.y, s=14, c=C_BRIDGE, zorder=5, edgecolor="white", linewidth=0.4)
for n, pt in anch_u.items():
    ax.plot(pt.x, pt.y, "D", color="#6a4c93", ms=6, mec="white", zorder=6)
    ax.annotate(n, (pt.x, pt.y), xytext=(6, 4), textcoords="offset points", fontsize=8, color="#6a4c93", fontweight="bold",
                bbox=dict(fc="white", ec="none", alpha=0.7, pad=1), zorder=7)
ax.set_title("OSM network in the 11 candidate municipalities (green outline = study area)")
ax.legend(handles=[Line2D([0], [0], color=C_ROAD, lw=2, label="road / track"), Line2D([0], [0], color=C_TRAIL, lw=1.2, label="trail / footpath"),
                   Line2D([0], [0], marker="o", color="w", mfc=C_BRIDGE, ms=7, label="bridge"),
                   Line2D([0], [0], marker="D", color="w", mfc="#6a4c93", ms=7, label="anchor point"),
                   plt.Rectangle((0, 0), 1, 1, fc=STATUS_FC["confirmed"], label="confirmed municipality"),
                   plt.Rectangle((0, 0), 1, 1, fc=STATUS_FC["hold"], label="on hold")], loc="lower right", fontsize=8)
ax.set_xlabel("UTM 45N easting (m)"); ax.set_ylabel("UTM 45N northing (m)"); ax.set_aspect("equal")
fig.tight_layout(); fig.savefig(FIG / "fig1_network_overview.png", dpi=170); plt.show()

# Fig 2: the two routes and km per municipality
# (한국어: 그림 2 — 왼쪽은 지도 A(점선)와 D(실선)의 경로, 오른쪽은 지자체별 통과 길이)
fig, (ax, ax2) = plt.subplots(1, 2, figsize=(13.5, 7.2), gridspec_kw={"width_ratios": [1.1, 1]})
draw_munis(ax)
edges_u[edges_u.grp == "road"].plot(ax=ax, color="#c3cdcf", linewidth=0.8)
route0.plot(ax=ax, color="#c0392b", linewidth=2.2, linestyle="--")                      # 지도 A의 경로(빨간 점선)
if routeD is not None:
    routeD.plot(ax=ax, color=C_ROUTE, linewidth=3.4)                                    # 지도 D의 경로(주황 실선)
    for (na_, nb_, L_), nm_, off_ in zip(checked_links, ("Betrawati road bridge", "Syafru footbridge"), ((-125, -45), (-115, 25))):
        pa, pb = nodes_u.geometry[na_], nodes_u.geometry[nb_]
        ax.plot([pa.x, pb.x], [pa.y, pb.y], "-", color="#6a4c93", linewidth=6, zorder=8)   # 확인한 다리(보라)
        ax.annotate(f"{nm_}\n(seen in imagery, not in OSM)", (pa.x, pa.y), xytext=off_, textcoords="offset points", fontsize=8.5, fontweight="bold",
                    color="#6a4c93", arrowprops=dict(arrowstyle="->", color="#6a4c93"), bbox=dict(fc="white", ec="#6a4c93", alpha=0.9), zorder=9)
for n in ("Rasuwagadhi", "Trishuli Bazaar"):
    ax.plot(anch_u[n].x, anch_u[n].y, "D", color="#6a4c93", ms=7, mec="white", zorder=6)
ax.plot(nodes_u.geometry[s_node].x, nodes_u.geometry[s_node].y, "*", color="#c0392b", ms=14, mec="white", zorder=7)   # 경로의 북쪽 끝(별)
ax.set_title("Fastest route Trishuli Bazaar → north end of the connected network\n(star = north end, %.1f km short of Rasuwagadhi)" % (s_d / 1000), fontsize=10)
ax.legend(handles=[Line2D([0], [0], color="#c0392b", lw=2.2, ls="--", label=f"A: as downloaded ({row0['km']} km)")]
          + ([Line2D([0], [0], color=C_ROUTE, lw=3.4, label=f"D: OSM + checked bridges ({rowD['km']} km)")] if routeD is not None else []), loc="lower right", fontsize=8)
ax.set_aspect("equal"); ax.set_xlabel("easting (m)"); ax.set_ylabel("northing (m)")
d = route_by_muni.copy()                                                                 # 오른쪽 그림: 지자체별 통과 길이 막대
cols_ = [c for c in d.columns if c.endswith("_km")]
d = d[(d[cols_].sum(axis=1) > 0.05)].copy()                                              # 통과 길이가 0.05 km 넘는 지자체만
plot_cols = [cols_[0], cols_[-1]] if len(cols_) > 1 else [cols_[0]]                      # A와 마지막 변형(D)만 비교
d["_o"] = d[plot_cols[-1]]
d = d.sort_values("_o")
yy = np.arange(len(d)); h = 0.38
ax2.barh(yy + h / 2, d[cols_[0]], h, color="#c0392b", alpha=0.75, label="A: as downloaded")
if len(cols_) > 1:
    ax2.barh(yy - h / 2, d[plot_cols[-1]], h, color=C_ROUTE, label="D: OSM + checked bridges")
for i, r_ in enumerate(d.itertuples()):
    for j, c in enumerate(plot_cols):
        v = getattr(r_, c)
        if v > 0.05:
            ax2.text(v + 0.4, i + (h / 2 if j == 0 else -h / 2), f"{v:.1f}", va="center", fontsize=8)   # 막대 끝에 값(km)
ax2.set_yticks(yy)
ax2.set_yticklabels([f"{m} ({'✓' if st == 'confirmed' else 'hold' if st == 'hold' else '-'})" for m, st in zip(d.municipality, d.status)])
ax2.set_xlabel("route length inside municipality (km)"); ax2.set_title("Where the route runs (✓ = confirmed in week 1)")
ax2.legend(loc="lower right", fontsize=8)
fig.tight_layout(); fig.savefig(FIG / "fig2_route.png", dpi=170); plt.show()

# Fig 3: the two ends
# (한국어: 그림 3 — 양 끝(Rasuwagadhi, Devighat) 확대: 경계 안(진한 선), 경계에 걸침(주황), 경계 밖(빨강))
fig, axs = plt.subplots(1, 2, figsize=(13, 6.2))
for ax, name in zip(axs, ("Rasuwagadhi", "Devighat")):
    pt = anch_u[name]; R = 2200                                                           # 기준점 둘레 2.2 km 네모를 확대
    box = (pt.x - R, pt.y - R, pt.x + R, pt.y + R)
    z = edges_u.cx[box[0]:box[2], box[1]:box[3]]
    ins_, cut_, out_ = z[z.within(study_u)], z[z.intersects(study_u) & ~z.within(study_u)], z[~z.intersects(study_u)]   # 안 / 걸침 / 밖
    gpd.GeoSeries([study_u], crs=UTM).plot(ax=ax, facecolor="#d8efe9", edgecolor="#2a9d8f", linewidth=2.2)
    out_.plot(ax=ax, color="#c0392b", linewidth=1.4)
    ins_.plot(ax=ax, color=C_ROAD, linewidth=1.4)
    cut_.plot(ax=ax, color="#e67e22", linewidth=2.4)
    zb = z[z.is_bridge].geometry.centroid
    ax.scatter(zb.x, zb.y, s=40, c=C_BRIDGE, zorder=5, edgecolor="white")
    ax.plot(pt.x, pt.y, "D", color="#6a4c93", ms=9, mec="white", zorder=6)
    ax.set_xlim(box[0], box[2]); ax.set_ylim(box[1], box[3]); ax.set_aspect("equal")
    ax.set_title(f"{name}: {zone.loc[name, 'cut_by_boundary']} edges cut, {zone.loc[name, 'fully_outside']} outside (within 1 km)")
    ax.set_xlabel("easting (m)"); ax.set_ylabel("northing (m)")
axs[0].legend(handles=[Line2D([0], [0], color=C_ROAD, lw=2, label="edge inside polygon"), Line2D([0], [0], color="#e67e22", lw=3, label="edge crossing the boundary"),
                       Line2D([0], [0], color="#c0392b", lw=2, label="edge outside polygon"), Line2D([0], [0], marker="o", color="w", mfc=C_BRIDGE, ms=8, label="bridge"),
                       Line2D([0], [0], marker="D", color="w", mfc="#6a4c93", ms=8, label="anchor point")], loc="lower left", fontsize=8)
fig.tight_layout(); fig.savefig(FIG / "fig3_ends.png", dpi=170); plt.show()
print("figures saved to", FIG)


# Fig 4: the connectivity gaps in the north
# (한국어: 그림 4 — Dhunche와 Rasuwagadhi 사이의 끊긴 덩어리들. 진한 선이 주 덩어리, 파란 선이 강, 주황 선이 틈)
fig, ax = plt.subplots(figsize=(9, 9.5))
box = (anch_u["Dhunche"].x - 9000, anch_u["Dhunche"].y - 2000, anch_u["Rasuwagadhi"].x + 9000, anch_u["Rasuwagadhi"].y + 5500)   # 그릴 범위
z = edges_u.cx[box[0]:box[2], box[1]:box[3]].copy()
z["piece"] = z.u.map(cid)                                                                # 선마다 덩어리 번호
gpd.GeoSeries([study_u], crs=UTM).boundary.plot(ax=ax, color="#2a9d8f", linewidth=2)
rivers_u.cx[box[0]:box[2], box[1]:box[3]].plot(ax=ax, color="#7fb2e5", linewidth=3, zorder=1)
palette = {0: "#12343b"}                                                                  # 주 덩어리는 진한 색
others = [i for i in z.piece.unique() if i != 0]
cols = ["#d62828", "#1d6fb8", "#e67e22", "#7b4fa3", "#2a9d8f", "#a0522d"]
for j, i in enumerate(sorted(others, key=lambda i: -len(comps[i]))):
    palette[i] = cols[j % len(cols)] if len(comps[i]) >= 9 else "#c9d1d3"               # 점 9개 이상인 섬은 색을 달리하고, 더 작은 섬은 연한 회색
for i, sub in z.groupby("piece"):
    sub.plot(ax=ax, color=palette[i], linewidth=1.8 if i == 0 or len(comps[i]) >= 9 else 0.6)
for r in gaps.itertuples():
    if r.piece_nodes < 9:
        continue
    a_ = gpd.GeoSeries([Point(r.main_side_lonlat), Point(r.piece_side_lonlat)], crs=4326).to_crs(UTM)
    ax.plot([a_.iloc[0].x, a_.iloc[1].x], [a_.iloc[0].y, a_.iloc[1].y], "-", color="#f4a261", linewidth=4, zorder=8)   # 틈을 주황 선으로
    ax.annotate(f"gap {r.gap_m:,} m\n(piece of {r.piece_of}, {r.piece_nodes} nodes)", ((a_.iloc[0].x + a_.iloc[1].x) / 2, (a_.iloc[0].y + a_.iloc[1].y) / 2),
                xytext=(18, 8), textcoords="offset points", fontsize=8.5, fontweight="bold", bbox=dict(fc="white", ec="#f4a261", alpha=0.9), zorder=9)
for n in ("Rasuwagadhi", "Dhunche"):
    ax.plot(anch_u[n].x, anch_u[n].y, "D", color="#6a4c93", ms=8, mec="white", zorder=10)
    ax.annotate(n, (anch_u[n].x, anch_u[n].y), xytext={"Rasuwagadhi": (-78, 10)}.get(n, (7, -12)), textcoords="offset points", fontsize=9, color="#6a4c93", fontweight="bold", zorder=10,
                bbox=dict(fc="white", ec="none", alpha=0.7, pad=1))
ax.set_xlim(box[0], box[2]); ax.set_ylim(box[1], box[3]); ax.set_aspect("equal")
ax.set_title("Disconnected pieces of the OSM network between Dhunche and Rasuwagadhi (dark = main piece, blue = river)")
ax.set_xlabel("easting (m)"); ax.set_ylabel("northing (m)")
fig.tight_layout(); fig.savefig(FIG / "fig4_gaps.png", dpi=170); plt.show()

# %% [markdown]
# ## 10. Save the results
#
# Colab files disappear when the runtime is recycled — **the downloaded OSM pieces too (about 20 minutes of work)**. Switch on one or both options.

# %%
# [한국어 설명]  10. 결과 저장(온라인 노트북용): 만든 파일 목록을 보여 주고, 켜 두면 구글 드라이브에 복사하거나 zip으로 내려받습니다. 내 컴퓨터에서 돌릴 때는 이 셀이 필요 없습니다.
import shutil

SAVE_TO_DRIVE = False   # copy breaking-point/ (without the national boundary download) to Google Drive
DOWNLOAD_ZIP = False    # download a zip to your computer

for f in sorted(p_ for sub in ("data", "docs", "notebooks") if (WORK / sub).exists() for p_ in (WORK / sub).rglob("*")):
    if f.is_file() and "source" not in f.parts and "chunks" not in f.parts:
        print(f"{f.stat().st_size / 1024:9.0f} KB  {f}")

if SAVE_TO_DRIVE:
    from google.colab import drive
    drive.mount("/content/drive")
    dst = Path("/content/drive/MyDrive/breaking-point")
    shutil.copytree(WORK, dst, dirs_exist_ok=True, ignore=shutil.ignore_patterns("source"))
    print("copied to", dst)

if DOWNLOAD_ZIP:
    from google.colab import files
    tmp = Path("breaking-point-week2")
    shutil.copytree(WORK, tmp, dirs_exist_ok=True, ignore=shutil.ignore_patterns("source"))
    files.download(shutil.make_archive("breaking-point-week2", "zip", tmp))
