import asyncio
from services.amb_service import get_roadNetwork_graph, build_link_edge_map, save_link_edge_map
from db.mongo import traffic_info_collection


G = get_roadNetwork_graph()


async def main():
    snap = await traffic_info_collection.find_one(sort=[("collectedAt", -1)])
    snap_ids = {it["linkId"] for it in snap["items"]}

    docs = build_link_edge_map(G, "nodes/MOCT_LINK.shp", snap_ids)
    print("매핑 수:", len(docs), "/ 스냅샷 링크 수:", len(snap_ids))
    await save_link_edge_map(docs)

if __name__ == "__main__":
    asyncio.run(main())

