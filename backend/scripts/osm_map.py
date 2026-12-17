# scripts/download_map.py
import os, time
import networkx as nx
import osmnx as ox

PLACES = [
    "Chungju-si, South Korea",
    "Eumseong-gun, South Korea",
    "Jincheon-gun, South Korea",
    "Goesan-gun, South Korea",
    # "Cheongju-si, South Korea",   # 가장 무거우니 나중에 추가
]
os.makedirs("map", exist_ok=True)

def download_place(place, retries=6):
    path = f"map/{place.split(',')[0]}.graphml"
    if os.path.exists(path):
        print(place, "캐시 사용")
        return ox.load_graphml(path)
    for i in range(retries):
        try:
            g = ox.graph_from_place(place, network_type="drive")
            ox.save_graphml(g, path)
            print(place, "다운로드 완료")
            return g
        except Exception as e:
            wait = 30 * (2 ** i)    # 30, 60, 120... 초 (임시값)
            print(f"{place} 실패({e.__class__.__name__}), {wait}초 후 재시도")
            time.sleep(wait)
    raise RuntimeError(f"{place} 다운로드 실패")

if __name__ == "__main__":
    graphs = [download_place(p) for p in PLACES]
    G = nx.compose_all(graphs)
    ox.save_graphml(G, "map/road_network.graphml")
    print("합치기 완료:", len(G.nodes), "노드,", len(G.edges), "간선")