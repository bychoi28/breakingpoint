# =====================================================================================================================
# 05_network_shape.py  (수업 자료)  우리 도로망이 얼마나 "나뭇가지 모양"인지 잽니다
# =====================================================================================================================
# 무엇을 하나요
#   3·4주차에 쓴 네트워크(지도 A)의 가장 큰 덩어리(주 덩어리)에서, 길 조각 하나만 끊어도 덩어리가 둘로 갈라지는 조각이 얼마나 되는지,
#   막다른 점(조각이 하나만 이어진 점)이 얼마나 되는지를 셉니다. 이 숫자는 "길을 끊으면 S자로 무너진다"는 4주차 결과를
#   설명하는 가설(가지 모양이 많아서 한 곳이 끊기면 한꺼번에 고립된다)의 근거로 수업 자료에 쓰입니다. 가설을 검정한 것은 아닙니다.
#
# 용어 하나: 여기서 "갈라지는 조각"은 그 조각을 지우면 연결된 덩어리가 둘로 나뉘는 조각입니다.
#   그래프 이론에서는 이것을 bridge(브리지)라고 부르지만 물리적인 다리와는 무관합니다.
#
# 입력   data/processed/network_study_area.gpkg 의 edges 층 (2주차 네트워크)
# 출력   data/processed/class_tables/network_shape.csv
# 실행   저장소 맨 위 폴더에서  python analysis/05_network_shape.py   (먼저 2주차 01_build_network.py를 실행해야 합니다)
# =====================================================================================================================
import geopandas as gpd, networkx as nx, numpy as np, pandas as pd   # 지도 표, 그래프, 배열, 표
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]                           # 저장소 맨 위 폴더
e = gpd.read_file(ROOT / "data/processed/network_study_area.gpkg", layer="edges")   # 2주차에 만든 길 조각(선) 표

# ---- 길 조각을 networkx 그래프로 옮기기 ----------------------------------------------------------------------------
# 03_simulation.py와 같은 정리를 합니다: 자기 자신으로 돌아오는 조각은 버리고, 같은 두 점 사이의 여러 조각은 하나로 봅니다(nx.Graph는 중복 선을 합칩니다).
G = nx.Graph()
for r in e.itertuples():
    if r.u != r.v:                       # u, v = 조각 양 끝의 점 번호. 같으면 제자리로 돌아오는 고리라 길이 아니므로 건너뜁니다
        G.add_edge(r.u, r.v)

# ---- 가장 큰 덩어리(주 덩어리)만 떼어 내기 -----------------------------------------------------------------------
comps = sorted(nx.connected_components(G), key=len, reverse=True)   # 서로 이어진 점 덩어리(섬)를 큰 것부터 나열
H = G.subgraph(comps[0]).copy()                                      # 가장 큰 섬만 새 그래프로 복사
n, m = H.number_of_nodes(), H.number_of_edges()                      # n = 점 수, m = 선(길 조각) 수
cut = len(list(nx.bridges(H)))                                       # 지우면 덩어리가 갈라지는 조각의 수
deg = np.array([d for _, d in H.degree()])                           # 점마다 이어진 조각 수(차수)

rows = {
    "segments_all": G.number_of_edges(), "nodes_all": G.number_of_nodes(), "pieces": len(comps),          # 전체 네트워크: 조각·점·섬의 수
    "main_nodes": n, "main_segments": m,                                                                    # 주 덩어리의 점·조각 수
    "main_independent_loops": m - n + 1,                              # 독립된 고리(우회로)의 수 = 조각 − 점 + 1 (나무라면 0)
    "main_cut_segments": cut,                                         # 갈라지는 조각 수
    "main_cut_share_pct": round(100 * cut / m, 1),                    # 그 비율(%)
    "main_mean_degree": round(float(deg.mean()), 2),                  # 점 하나에 평균 몇 개의 조각이 이어지는가
    "main_dead_end_nodes": int((deg == 1).sum()),                     # 막다른 점(차수 1)의 수
    "main_dead_end_share_pct": round(100 * float((deg == 1).mean()), 1),   # 그 비율(%)
}
out = ROOT / "data/processed/class_tables"
out.mkdir(parents=True, exist_ok=True)                               # 결과 폴더가 없으면 만듭니다
pd.Series(rows, name="value").to_csv(out / "network_shape.csv", header=True)   # 항목 이름과 값을 한 열짜리 표로 저장
print(rows)
