# =====================================================================================================================
# 00_plot_boundary.py  (1주차)  합친 연구 지역 경계를 눈으로 확인하는 그림을 그립니다
# =====================================================================================================================
# 무엇을 하나요
#   00_make_boundary.py가 만든 경계와 기준점 5곳을 지도에 그려서, 양 끝점이 정말 경계 안에 들어오는지 사람이 눈으로 확인합니다.
#   그림은 두 가지입니다: 그림 파일(PNG, 보고서·발표용)과 확대·이동이 되는 지도(HTML, folium).
#
# 입력   data/raw/boundary/ 의 corridor_municipalities.geojson, corridor_boundary.geojson, corridor_boundary_check.json,
#        source/npl_admin0.geojson(네팔 윤곽), source/npl_admin3.geojson(이웃 지자체, 배경용)
# 출력   docs/boundary_check.png, docs/boundary_check.html
# 실행   저장소 맨 위 폴더에서  python analysis/00_plot_boundary.py   (먼저 00_make_boundary.py를 실행해야 합니다)
# =====================================================================================================================
import json                                   # 검사표(JSON)를 읽을 때 씁니다
from pathlib import Path

import folium                                 # 웹 지도(HTML)를 만드는 도구
import geopandas as gpd
import matplotlib as mpl                      # 그림 전체 설정(글꼴 등)
import matplotlib.pyplot as plt               # 그림 그리기
from matplotlib import font_manager as fm     # 글꼴 등록
from matplotlib.patches import Patch          # 범례의 네모 표시
from matplotlib.lines import Line2D           # 범례의 선·점 표시

ROOT = Path(__file__).resolve().parents[1]    # 저장소 맨 위 폴더
B = ROOT / "data/raw/boundary"                # 경계 자료 폴더
OUT = ROOT / "docs"                           # 그림을 저장할 폴더

# 한글이 깨지지 않도록 컴퓨터에 깔린 Noto Sans CJK 글꼴을 찾아 등록합니다 (없으면 한글이 네모로 보일 수 있습니다)
for f in fm.findSystemFonts():
    if "NotoSansCJK" in f:
        fm.fontManager.addfont(f)
mpl.rcParams.update({"font.family": "Noto Sans CJK KR", "axes.unicode_minus": False})   # 기본 글꼴 지정, 음수 부호(−)가 깨지는 것 방지

# ---- 자료 읽기 -----------------------------------------------------------------------------------------------------
members = gpd.read_file(B / "corridor_municipalities.geojson")     # 4개 지자체 (색을 따로 칠하기 위해)
boundary = gpd.read_file(B / "corridor_boundary.geojson")          # 합친 연구 지역 경계
boundary["created"] = boundary["created"].astype(str)  # 날짜 열이 Timestamp로 읽히는데, folium은 JSON으로 바꿀 수 있는 문자열만 받으므로 문자열로 바꿉니다
check = json.loads((B / "corridor_boundary_check.json").read_text())   # 기준점이 경계에서 몇 m 떨어졌는지 등
nepal = gpd.read_file(B / "source/npl_admin0.geojson")             # 네팔 전체 윤곽 (작은 위치 지도용)
districts = gpd.read_file(B / "source/npl_admin3.geojson")[["adm3_name", "geometry"]]  # 이웃 지자체: 배경으로 보여 주려고 읽습니다

ANCHORS = {  # 경도, 위도, 역할 (OSM Nominatim 좌표)
    "Rasuwagadhi": (85.3778, 28.2778, "북쪽 끝"),
    "Dhunche": (85.2961, 28.1128, "중간"),
    "Betrawati": (85.1860, 27.9731, "중간"),
    "Trishuli Bazaar": (85.1480, 27.9232, "남쪽 끝"),
    "Devighat": (85.1101, 27.8600, "남쪽 끝"),
}
COLORS = {"Gosaikunda": "#2a9d8f", "Bidur": "#457b9d", "Kalika": "#e9c46a", "Uttargaya": "#e76f51"}   # 지자체별 색

# ---------- 1. 그림 파일(PNG) ----------
fig, ax = plt.subplots(figsize=(9, 8.2))
minx, miny, maxx, maxy = boundary.total_bounds                 # 연구 지역을 감싸는 네모의 범위
pad = 0.06                                                     # 가장자리 여백(도 단위)
ctx = districts.cx[minx - pad:maxx + pad, miny - pad:maxy + pad]   # 그림 범위 안에 걸치는 이웃 지자체만 잘라냅니다
ctx.plot(ax=ax, color="#eef1f2", edgecolor="#c9d1d3", linewidth=0.5)   # 배경(연한 회색)
for r in members.itertuples():                                  # 4개 지자체를 각자의 색으로 칠합니다
    gpd.GeoSeries([r.geometry], crs=4326).plot(ax=ax, color=COLORS[r.municipality], alpha=0.55, edgecolor="white", linewidth=0.8)
boundary.boundary.plot(ax=ax, color="#12343b", linewidth=2.4)   # 합친 경계선(진한 색)
LABEL_AT = {"Bidur": (85.145, 27.885)}                          # 이름표 위치를 직접 정해 줄 지자체 (기본 위치가 겹쳐서)
for r in members.itertuples():
    p = r.geometry.representative_point()                       # 도형 안쪽의 대표 점(이름표 기본 위치)
    x, y = LABEL_AT.get(r.municipality, (p.x, p.y))
    ax.annotate(r.municipality, (x, y), ha="center", fontsize=9, fontweight="bold", color="#12343b",
                bbox=dict(fc="white", ec="none", alpha=0.6, pad=1.2))
# 기준점 이름표가 서로 겹치지 않게 점마다 이동할 거리(점 단위)와 정렬 방향
OFF = {"Rasuwagadhi": (10, 12, "left"), "Dhunche": (10, 4, "left"), "Betrawati": (14, -26, "left"),
       "Trishuli Bazaar": (-12, -4, "right"), "Devighat": (10, -28, "left")}
LABEL_BOX = dict(fc="white", ec="none", alpha=0.8, pad=1.5)     # 이름표 뒤의 반투명 흰 바탕
for n, (x, y, role) in ANCHORS.items():
    d = check["anchors"][n]["dist_to_edge_m"]                    # 이 점에서 경계선까지 거리(m)
    ax.plot(x, y, "o", color="#d62828", ms=8, mec="white", mew=1.4, zorder=5)   # 빨간 점
    dx, dy, ha = OFF[n]
    ax.annotate(f"{n} ({role})\n경계까지 {d:,.0f} m", (x, y), xytext=(dx, dy), textcoords="offset points", ha=ha,
                fontsize=8.5, color="#a4161a", fontweight="bold", zorder=6, bbox=LABEL_BOX)
ax.set_xlim(minx - pad, maxx + pad)                              # 그림 범위를 경계 + 여백으로 고정
ax.set_ylim(miny - pad, maxy + pad)
ax.set_aspect(1 / 0.885)                                         # 위도 28도 부근에서 가로세로 비율이 실제와 비슷해 보이도록 보정(1/cos 28° ≈ 1/0.885)
ax.set_xlabel("경도 (°E)")
ax.set_ylabel("위도 (°N)")
ax.set_title(f"Corridor 경계 확인: 4개 municipality dissolve ({check['area_km2_dissolved']:,.0f} km²)", fontsize=12)
ax.legend(handles=[Patch(fc=COLORS[m], alpha=0.6, label=m) for m in COLORS]
          + [Line2D([0], [0], color="#12343b", lw=2.4, label="dissolve 경계"),
             Line2D([0], [0], marker="o", color="w", mfc="#d62828", ms=8, label="기준점 (모두 경계 안)")],
          loc="lower right", fontsize=8.5, framealpha=0.95)
# 왼쪽 위의 작은 상자(inset): 네팔 안에서 연구 지역이 어디인지
ins = fig.add_axes([0.085, 0.67, 0.22, 0.20])                   # [왼쪽, 아래, 너비, 높이] (그림 전체 대비 비율)
nepal.plot(ax=ins, color="#eef1f2", edgecolor="#8a9a9e", linewidth=0.6)
boundary.plot(ax=ins, color="#d62828", edgecolor="#d62828")
ins.set_xticks([]); ins.set_yticks([]); ins.set_xlabel(""); ins.set_ylabel(""); ins.set_title("네팔 내 위치", fontsize=8)   # 눈금·라벨은 지우고 제목만
fig.tight_layout()
fig.savefig(OUT / "boundary_check.png", dpi=170)                 # 해상도 170 dpi로 저장
plt.close(fig)                                                   # 메모리 정리

# ---------- 2. 확대·이동이 되는 지도(HTML) ----------
c = boundary.geometry.iloc[0].centroid                           # 지도를 처음 열 때의 중심 = 연구 지역의 중심점
# 배경 지도는 Esri 것을 씁니다. OpenStreetMap 기본 타일 서버는 일부 환경(예: Colab)에서 "403 Access blocked"로 막히기 때문입니다.
ESRI = "https://server.arcgisonline.com/ArcGIS/rest/services/{}/MapServer/tile/{{z}}/{{y}}/{{x}}"   # {}에는 서비스 이름, {{z}}{{y}}{{x}}는 타일 번호 자리표시
m = folium.Map(location=[c.y, c.x], zoom_start=10, tiles=None)   # tiles=None: 기본 배경 없이 시작하고 아래에서 직접 추가
for i, (name, svc) in enumerate([("Esri World Street Map", "World_Street_Map"),
                                 ("Esri World Topo Map", "World_Topo_Map"),
                                 ("Esri World Imagery (satellite)", "World_Imagery")]):
    folium.TileLayer(tiles=ESRI.format(svc), attr="Tiles © Esri", name=name, overlay=False, show=(i == 0), max_zoom=18).add_to(m)   # 첫 번째만 처음부터 보이고, 나머지는 오른쪽 위 메뉴로 전환
folium.GeoJson(members, name="구성 municipality",
               style_function=lambda f: {"fillColor": COLORS[f["properties"]["municipality"]], "color": "white", "weight": 1, "fillOpacity": 0.4},
               tooltip=folium.GeoJsonTooltip(fields=["municipality", "district", "pcode", "area_km2"])).add_to(m)   # 마우스를 올리면 이름·코드·넓이가 뜹니다
folium.GeoJson(boundary, name="dissolve 경계", style_function=lambda f: {"fill": False, "color": "#12343b", "weight": 3}).add_to(m)
for n, (x, y, role) in ANCHORS.items():
    a = check["anchors"][n]
    folium.CircleMarker([y, x], radius=7, color="white", weight=2, fill=True, fill_color="#d62828", fill_opacity=1,
                        tooltip=f"{n} ({role})",
                        popup=f"{n} ({role})<br>소속: {a['in_municipality']}<br>경계까지 {a['dist_to_edge_m']:,.0f} m").add_to(m)   # 클릭하면 소속·경계까지 거리가 뜹니다
folium.LayerControl().add_to(m)                                  # 배경·겹침 층을 켜고 끄는 메뉴
m.save(OUT / "boundary_check.html")
print("saved", OUT / "boundary_check.png", OUT / "boundary_check.html")
