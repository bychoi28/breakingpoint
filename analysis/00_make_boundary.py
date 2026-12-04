# =====================================================================================================================
# 00_make_boundary.py  (1주차)  연구 지역의 경계를 만듭니다
# =====================================================================================================================
# 무엇을 하나요
#   네팔 전체의 지자체(ADM3, 775개) 경계 자료에서 연구 지역으로 확정한 4개 지자체를 골라 하나의 도형으로 합치고(dissolve),
#   기준점 5곳(국경 마을~남쪽 끝)이 모두 그 안에 들어오는지 확인합니다.
#
# 입력
#   data/raw/boundary/source/npl_admin3.geojson   HDX cod-ab-npl (OCHA FIS), 2024년 연방제 기준 지자체 경계
# 출력
#   data/raw/boundary/corridor_municipalities.geojson   4개 지자체를 따로 담은 파일 (이름, 코드, 넓이)
#   data/raw/boundary/corridor_boundary.geojson         4개를 합친 연구 지역 경계 한 덩어리 (이후 모든 주차의 기준)
#   data/raw/boundary/corridor_boundary_check.json      합친 결과의 검사표 (도형이 유효한지, 구멍·조각이 없는지, 기준점이 안에 있는지)
#
# 실행: 저장소 맨 위 폴더에서  python analysis/00_make_boundary.py
# 근거와 결정 과정은 docs/method.md 의 "Study area" 절에 있습니다.
# =====================================================================================================================
import json                                   # 검사 결과를 JSON 파일로 저장할 때 씁니다
from pathlib import Path                      # 운영체제와 상관없이 경로를 다루는 도구

import geopandas as gpd                       # 지도 자료(점·선·면)를 표(DataFrame)처럼 다루는 도구
from shapely.geometry import Point            # 도형 한 점(경도, 위도)을 만드는 도구

# ---- 경로 설정 ----------------------------------------------------------------------------------------------------
ROOT = Path(__file__).resolve().parents[1]    # 이 파일(analysis/00_...py)의 한 단계 위 = 저장소 맨 위 폴더
SRC = ROOT / "data/raw/boundary/source/npl_admin3.geojson"  # 내려받은 네팔 지자체 경계 원본 (HDX cod-ab-npl, OCHA FIS). docs/method.md 참고
OUT = ROOT / "data/raw/boundary"              # 결과를 저장할 폴더

# ---- 연구 지역으로 확정한 지자체 4곳 --------------------------------------------------------------------------------
# 2026-10-07에 사용자가 확정했습니다. 이름 대신 코드(pcode)로 고르는 이유: 네팔 전체 자료에는 같은 이름이 두 번 나오는 지자체가 있어
# (예: "Shivapuri") 이름만으로 고르면 엉뚱한 곳이 섞일 수 있기 때문입니다.
CONFIRMED = {
    "NP0329402": "Gosaikunda",
    "NP0328301": "Bidur",
    "NP0329404": "Kalika",
    "NP0329403": "Uttargaya",
}
# ---- 기준점 5곳 (경도, 위도) ---------------------------------------------------------------------------------------
# OSM Nominatim(지명→좌표 검색)으로 한 건씩 조회한 값입니다. 합친 경계 안에 들어오는지 "검사"에만 쓰고, 분석 자료로는 쓰지 않습니다.
ANCHORS = {
    "Rasuwagadhi": (85.3778, 28.2778),        # 북쪽 끝 (티베트 국경 마을)
    "Dhunche": (85.2961, 28.1128),            # 중간 거점
    "Betrawati": (85.1860, 27.9731),          # 중간 거점
    "Trishuli Bazaar": (85.1480, 27.9232),    # 남쪽 끝
    "Devighat": (85.1101, 27.8600),           # 남쪽 끝
}
UTM = 32645  # WGS84 / UTM 45N 좌표계(EPSG:32645). 위도·경도 숫자로는 넓이와 거리를 미터 단위로 정확히 못 구해서, 넓이·거리 계산에만 이 좌표계를 씁니다.

# ---- 1. 네팔 전체 경계에서 4개 지자체만 고르기 ---------------------------------------------------------------------
g = gpd.read_file(SRC)                                        # 지자체 775개가 든 표를 읽습니다
sel = g[g.adm3_pcode.isin(CONFIRMED)].copy()                  # 코드가 확정 목록에 있는 행만 남깁니다
assert len(sel) == len(CONFIRMED), f"expected {len(CONFIRMED)} rows, got {len(sel)}"   # 4개가 아니면 즉시 멈춥니다(코드 오타·자료 변경 감지)
assert (sel.adm3_name.values == [CONFIRMED[p] for p in sel.adm3_pcode]).all(), "name/pcode mismatch"  # 코드와 이름이 서로 맞는지 이중 확인

# 필요한 열만 남기고 이해하기 쉬운 이름으로 바꿉니다
members = sel[["adm3_name", "adm3_pcode", "adm2_name", "geometry"]].rename(
    columns={"adm3_name": "municipality", "adm3_pcode": "pcode", "adm2_name": "district"})
members["area_km2"] = (members.to_crs(UTM).area / 1e6).round(2)   # 미터 좌표계로 바꿔 넓이(㎡)를 구하고 km²로 환산, 소수 둘째 자리까지

# ---- 2. 네 조각을 하나로 합치기 (dissolve) --------------------------------------------------------------------------
union = members.geometry.union_all()                          # 이웃한 지자체 사이의 경계선을 지워 하나의 도형으로 만듭니다
dissolved = gpd.GeoDataFrame(
    {
        "name": ["Bhote Koshi-Trishuli corridor study area"],
        "municipalities": [", ".join(sorted(CONFIRMED.values()))],   # 포함한 지자체 이름을 가나다(알파벳)순으로 이어 붙입니다
        "n_municipalities": [len(CONFIRMED)],
        "source": ["HDX cod-ab-npl (OCHA FIS / Survey Department of Nepal), ADM3, valid 2024-03-14"],   # 출처를 파일 안에도 남겨 둡니다
        "created": ["2026-10-07"],
    },
    geometry=[union], crs=members.crs,                       # 좌표계는 원본(경도·위도)을 그대로 유지합니다
)
dissolved["area_km2"] = (dissolved.to_crs(UTM).area / 1e6).round(2)   # 합친 도형의 넓이(km²)

# 결과 파일 저장 (GeoJSON: 지도 프로그램 어디서나 열리는 텍스트 형식)
members.to_file(OUT / "corridor_municipalities.geojson", driver="GeoJSON")
dissolved.to_file(OUT / "corridor_boundary.geojson", driver="GeoJSON")

# ---- 3. 검사 -------------------------------------------------------------------------------------------------------
poly_utm = dissolved.to_crs(UTM).geometry.iloc[0]            # 거리 계산용으로 미터 좌표계로 바꾼 연구 지역 도형
report = {
    "geom_type": union.geom_type,                                                   # Polygon(한 덩어리) 또는 MultiPolygon(여러 조각)
    "n_parts": len(union.geoms) if hasattr(union, "geoms") else 1,                  # 조각 수 (1이어야 이웃끼리 틈 없이 붙은 것)
    "n_holes": sum(len(p.interiors) for p in (union.geoms if hasattr(union, "geoms") else [union])),   # 구멍 수 (0이어야 함)
    "is_valid": bool(union.is_valid),                                               # 도형이 꼬이거나 겹치지 않았는지
    "area_km2_dissolved": float(dissolved.area_km2.iloc[0]),                        # 합친 넓이
    "area_km2_sum_of_members": float(members.area_km2.sum()),                       # 네 지자체 넓이의 합 (위와 거의 같아야 함, 차이는 반올림)
    "bounds_lonlat": [round(v, 4) for v in union.bounds],                           # 연구 지역을 감싸는 네모 (서, 남, 동, 북)
    "anchors": {},
}
# 기준점 5곳을 점 도형으로 만들고 같은 미터 좌표계로 바꿉니다
anc = gpd.GeoSeries([Point(v) for v in ANCHORS.values()], crs=4326).to_crs(UTM)
for (name, _), pt in zip(ANCHORS.items(), anc):
    report["anchors"][name] = {
        "inside": bool(poly_utm.contains(pt)),                                      # 경계 안에 있는가
        "dist_to_edge_m": round(float(poly_utm.exterior.distance(pt)) if poly_utm.geom_type == "Polygon"
                                else float(poly_utm.boundary.distance(pt)), 0),     # 경계선까지의 거리(m). 짧으면 길을 자를 때 끝이 잘릴 수 있음
        "in_municipality": next((m.municipality for m in members.itertuples() if m.geometry.contains(Point(ANCHORS[name]))), None),   # 어느 지자체 안에 있는가
    }
print(json.dumps(report, indent=2, ensure_ascii=False))                             # 화면에 검사표를 출력
(OUT / "corridor_boundary_check.json").write_text(json.dumps(report, indent=2, ensure_ascii=False))   # 같은 내용을 파일로도 저장
