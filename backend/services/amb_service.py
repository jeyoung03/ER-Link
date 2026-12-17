from db.mongo import hospital_all_collection, patients_collection, emergency_request_collection, link_edge_map_collection, hospitals_collection
from services.sse_service import send_hospital_sse


import json

import geopandas as gpd
from math import radians, sin, cos, sqrt, asin
import os
import osmnx as ox
import networkx as nx
from datetime import datetime,timezone, timedelta
from cache.traffic_cache import incident_cache, amb_target, hospital_ambs
import asyncio
from fastapi import HTTPException
from bson import ObjectId

#distance 계산식
def haversine(lat: float, lon: float, hospital_lat: float, hospital_lon: float):
    R = 6371

    lat = float(lat)
    lon = float(lon)
    hospital_lat = float(hospital_lat)
    hospital_lon = float(hospital_lon)

    lat1 = radians(lat)
    lon1 = radians(lon)
    lat2 = radians(hospital_lat)
    lon2 = radians(hospital_lon)

    deltalat = lat2 - lat1
    deltalon = lon2 - lon1

    sindeltalat = sin(deltalat / 2)
    sindeltalon = sin(deltalon / 2)
    squareRoot = sqrt(sindeltalat * sindeltalat + cos(lat1) * cos(lat2) * sindeltalon **2)

    distance = 2 * R * asin(squareRoot)

    return distance
    

PLACES = [
    "Chungju-si, South Korea",
    "Eumseong-gun, South Korea", 
    "Jincheon-gun, South Korea",
    "Cheongju-si, South Korea",
    "Goesan-gun, South Korea",
]
MAP_FILE_PATH = "map/road_network.graphml"

def get_roadNetwork_graph():
    if os.path.exists(MAP_FILE_PATH):
        print("캐시에서  지도 데이터를 불러오는 중")
        G = ox.load_graphml(MAP_FILE_PATH)
        nodes = ox.graph_to_gdfs(G,edges=False)
        min_x, min_y, max_x, max_y = nodes.total_bounds
        print(min_x,max_x,min_y,max_y)
    else:
        print("OSM 서버에서 지도 데이터를 다운로드 중")
        G = ox.graph_from_place(PLACES, network_type="drive")
        

        ox.save_graphml(G, MAP_FILE_PATH)
        print("지도 데이터 다운로드 및 저장")

    G = ox.add_edge_speeds(G)
    G = ox.add_edge_travel_times(G)
    return G

G = get_roadNetwork_graph()

#링크 shp 읽기
BOUNDS = (127.6573228, 128.0958263, 36.8152479, 37.2025815) 
def build_link_edge_map(G, shp_path:str, link_ids=None, max_dist_m = 30):
    min_x, max_x, min_y, max_y = BOUNDS

    gdf = gpd.read_file(shp_path, encoding="cp949")
    if gdf.crs is None:
        gdf = gdf.set_crs(epsg=5186)
    gdf = gdf.to_crs(epsg=4326)
    gdf = gdf.cx[min_x:max_x, min_y:max_y].copy()

    gdf["LINK_ID"] = gdf["LINK_ID"].astype(str)
    if link_ids is not None:
        gdf = gdf[gdf["LINK_ID"].isin(link_ids)].copy()

    Gp = ox.project_graph(G)
    mid = gpd.GeoSeries(gdf.geometry.interpolate(0.5, normalized=True), crs=4326).to_crs(Gp.graph["crs"])

    edges, dists = ox.nearest_edges(Gp, X=mid.x.values, Y=mid.y.values, return_dist=True)

    docs = []
    for lid, (u, v, k), d in zip(gdf["LINK_ID"], edges, dists):
        if d > max_dist_m:          # 30m 넘게 떨어지면 버림 (임시값)
            continue
        docs.append({"linkId": lid, "u": int(u), "v": int(v), "key": int(k)})
    return docs

async def save_link_edge_map(docs: list):
    await link_edge_map_collection.delete_many({})
    await link_edge_map_collection.insert_many(docs)
    await link_edge_map_collection.create_index("linkId", unique=True)

#속도 간선 붙이기
def apply_realtime(G, link_to_edge, items):
    for _,_,_, d in G.edges(keys=True, data=True):
        d.pop("realtime_time", None)

    applied = 0
    for it in items:
        try:
            speed = float(it["speed"])
        except(ValueError, KeyError):
            continue
        if speed <= 0:
            continue

        edge = link_to_edge.get(str(it["linkId"]))
        if edge and G.has_edge(*edge):
            u,v,k = edge
            length = G[u][v][k]["length"]
            G[u][v][k]["realtime_time"] = length / (speed/3.6)
            applied += 1
    return applied

# 실시간 돌발정보 가중치
EVENT_PENALTY = {
    "교통사고": 180,
    "공사": 45,
    "기상": 30,
    "재난": 300,
    "기타돌발": 30,
    "기타": 30
}

def incident_weight(it):
    return EVENT_PENALTY.get(it.get("eventType", ""), 60)


#사고 간선 붙이기
def apply_incident(G, link_to_edge, items):
    for _,_,_, d in G.edges(keys=True, data=True):
        d.pop("incident_penalty", None)

    applied = 0
    for it in items:
        edge = link_to_edge.get(str(it.get("linkId")))
        if not edge:
            try:
                edge = ox.nearest_edges(G, X=float(it["lon"]), Y=float(it["lat"]))
            except(ValueError, KeyError):
                continue

        if G.has_edge(*edge):
            u,v,k = edge
            G[u][v][k]["incident_penalty"] = incident_weight(it)
            applied += 1
    return applied

# 실시간 소통정보 가중치
def emergency_weight(u,v,data):
    best = float("inf")
    for edge in data.values():
        time = edge.get("realtime_time", edge.get("travel_time" ,edge["length"]/10))
        time += edge.get("incident_penalty",0)
        best = min(best,time)
    return best

def get_dijkstra(G,lat,lon,hospital_lat,hospital_lon):

    start = ox.nearest_nodes(G,X=lon, Y=lat,)
    end = ox.nearest_nodes(G,X=hospital_lon, Y=hospital_lat )

    seconds = nx.dijkstra_path_length(G, start, end, weight=emergency_weight)
    return seconds

def get_route(G, lat, lon, hospital_lat, hospital_lon):
    start = ox.nearest_nodes(G, X=lon, Y=lat)
    end = ox.nearest_nodes(G, X=hospital_lon, Y=hospital_lat)
    seconds, route = nx.single_source_dijkstra(G, start, end, weight=emergency_weight)
    paths = [{"lat": G.nodes[n]["y"], "lon": G.nodes[n]["x"]} for n in route]
    return seconds, paths

#distance 값 
async def get_nearest_hospital(lat,lon):
    hospitals = await hospital_all_collection.find().to_list(None)

    for hospital in hospitals:
        hospital_lat = float(hospital["location"]["lat"])
        hospital_lon = float(hospital["location"]["lon"])

        hospital["distance"] = haversine(lat,lon,hospital_lat,hospital_lon)

    hospitals.sort(key=lambda h:h["distance"])

    top10 =  hospitals[:10]
    for h in top10:
        try:
            seconds =  get_dijkstra(G,lat,lon,float(h["location"]["lat"]),float(h["location"]["lon"]))
            h["eta_seconds"] = seconds
        except nx.NetworkXNoPath:
            h["eta_seconds"] = 0
            h["paths"] = None
    return top10


#recommend_hospital
async def get_recommend_hospital(req,lat: float, lon: float, severity: int, patientid,image_key ,amb):
    hospitals = await get_nearest_hospital(lat, lon)
    hospital_recommend = []

    for h in hospitals:
        if h["eta_seconds"] == 0:
            continue
        eta_minutes = float(h["eta_seconds"]) / 60
        score = 0
        score += 100.0 / (eta_minutes + 1.0)
        hospital_recommend.append({
            "hpid": h["hpid"],
            "hospitalid": h["hospitalid"],
            "addr": h["addr"],
            "name": h["name"],
            "severity": severity,
            "is_member": h["is_member"],
            "er_count": h.get("er_count",0),
            "er1_count": h.get("er1_count",0),
            "er2_count": h.get("er2_count",0),
            "er3_count": h.get("er3_count",0),
            "er4_count": h.get("er4_count",0),
            "or_count": h.get("or_count",0),
            "location":{
                "lat": float(h["location"]["lat"]),
                "lon": float(h["location"]["lon"])
            },
            "score": score,
            "eta_seconds": h["eta_seconds"]
        })
    hospital_recommend = sorted(hospital_recommend, key=lambda x: x["score"],reverse=True)[:5]

    for hospital_r in hospital_recommend:
        if hospital_r["is_member"]:
            await emergency_request_collection.insert_one({
                "patientid": patientid,
                "name": req.name,
                "image_key": image_key,
                "severity": severity,
                "age": req.age,
                "hospitalid": hospital_r["hospitalid"],
                "ambid": amb["ambid"],
                "request_status": "pending",
                "symptom": req.symptom,
                "is_member": hospital_r["is_member"],
                "created_at": datetime.now(timezone(timedelta(hours=9)))
            })

            await send_hospital_sse(hospital_r["hospitalid"],"request","Amb:emergency_call")

        else:
            continue


    return hospital_recommend



async def create_patient_status(req, ambid, severity, image_key):
    result = await patients_collection.insert_one({
        "name": req.name,
        "age": req.age,
        "severity": severity,
        "symptom": req.symptom,
        "image_key": image_key,
        "request_status": "pending",
        "ambid": ambid,
        "hospitalid": None,
        "first_location": {
            "lat": req.lat,
            "lon": req.lon
        },
        "created_at": datetime.now(timezone(timedelta(hours=9))),
        "handled_at": None
    })

    return result

async def get_transported_patient(amb):
    cursor = patients_collection.find({
        "ambid": amb["ambid"],
        "request_status": {"$in": ["accepted", "arrived"]}
    }).sort('handled_at',-1)

    patients = await cursor.to_list(length = 100)

    for patient in patients:
        patient["id"] = str(patient.pop("_id"))


async def execute_nearby_incidents(lat: float, lon:float, radius_km:float= 10):
    out = []
    for it in incident_cache["items"]:
        d = haversine(lat,lon,it["lat"], it["lon"])
        if d<= radius_km:
            out.append({
                "eventType": it.get("eventType"),
                "eventDetailType": it.get("eventDetailType"),
                "message": it.get("message"),
                "roadName": it.get("roadName"),
                "startDate": it.get("startDate"),
                "endDate": it.get("endDate"),
                "lat": it["lat"], "lon": it["lon"],
                "distance_km": round(d, 2),
            })
    return {"updatedAt": incident_cache["updatedAt"], "items": out}

#amb start를 받으면 시작
async def update_amb_location(body,amb):
    ambid = amb["ambid"]
    hid = amb_target.get(ambid)
    if hid is None:
        return {"ok": False, "reason": "목적 병원 없음"}

    now = datetime.now(timezone(timedelta(hours=9)))
    hospital_ambs.setdefault(hid, {})[ambid] = {"lat": body.lat, "lon": body.lon, "updatedAt": now.isoformat()}
    await send_hospital_sse(hid, "amb_location",json.dumps({"ambid":ambid, "lat": body.lat, "lon":body.lon}))

    return {"ok": True}

def clear_amb(amb):
    ambid = amb["ambid"]
    hid = amb_target.pop(ambid,None)
    if hid is not None:
        hospital_ambs.get(hid, {}).pop(ambid,None)
        if not hospital_ambs.get(hid):
            hospital_ambs.pop(hid,None)
    return hid


#hospitalid도 받아야하나 아니면 실제 운영에선 어차피 하나일것이다?
async def execute_amb_arrived(amb):
    ambid = amb["ambid"]
    now = datetime.now(timezone(timedelta(hours=9)))

    req = await emergency_request_collection.find_one({"ambid": ambid, "request_status": "accepted"})

    if req is None:
        return {"message": "진행 중인 이송이 없습니다."}

    res = await patients_collection.update_one({"_id": req["patientid"], "request_status": "accepted"},{
        "$set":{
            "request_status": "arrived",
            "arrived_at": now
        }
    })
    if res.modified_count != 1:
        return {"message": "이미 처리된 요청입니다."}

    await emergency_request_collection.update_one({"_id": req["_id"]},{
        "$set":{
            "request_status": "arrived",
            "arrived_at": now
        }
    })

    await emergency_request_collection.update_many({"patientid": req["patientid"], "request_status": {"$in": ["pending", "offered"]}},{
        "$set": {
            "request_status": "closed", "handled_at": now
            }
    })

    hid = clear_amb(amb)
    target_hid = hid if hid is not None else req["hospitalid"]
    await send_hospital_sse(target_hid, "amb_arrived", json.dumps({"ambid": ambid}))
    hospitalids = await emergency_request_collection.distinct(
        "hospitalid", {"patientid": req["patientid"]}
    )
    await asyncio.gather(*(
        send_hospital_sse(h, "request_changed", "emergency_request_changed")
        for h in hospitalids
    ))

    return {"message": "도착 처리 완료"}


async def execute_confirm_request(patientid, hospitalid, ambid):
    now = datetime.now(timezone(timedelta(hours=9)))
    mongoid = ObjectId(patientid)

    offer = await emergency_request_collection.find_one({
        "patientid": mongoid,
        "hospitalid": hospitalid,
        "request_status": "offered"
    })

    if offer is None:
        raise HTTPException(status_code=404, detail="수락한 병원이 아닙니다.")

    if offer.get("ambid") != ambid:
        raise HTTPException(status_code=403, detail="권한이 없습니.")

    updated = await patients_collection.update_one({
        "_id": mongoid, "hospitalid": None, "request_status": "pending"
    },{
        "$set":{
            "hospitalid": hospitalid,
            "request_status": "accepted",
            "handled_at": now
        }
    })

    if updated.modified_count != 1:
        raise HTTPException(status_code=409, detail="병원이 이미 확정되었습니다.")

    await emergency_request_collection.update_one({
        "patientid": mongoid, "hospitalid": hospitalid, "request_status": "offered"
    },{
        "$set": {
            "request_status": "accepted",
            "handled_at": now
        }
    })

    hospitalids = await emergency_request_collection.distinct(
        "hospitalid", {"patientid": mongoid}
    )
    await asyncio.gather(*(
        send_hospital_sse(hid, "request_changed", "emergency_request_changed")
        for hid in hospitalids
    ))

    patient = await patients_collection.find_one({"_id": mongoid})
    hospital = await hospitals_collection.find_one({"hospitalid": hospitalid})

    start_lat = float(patient["first_location"]["lat"])
    start_lon = float(patient["first_location"]["lon"])
    h_lat = float(hospital["location"]["lat"])
    h_lon = float(hospital["location"]["lon"])
    seconds, paths = await asyncio.to_thread(
        get_route, G, start_lat, start_lon, h_lat, h_lon
    )

    amb_target[ambid] = hospitalid
    hospital_ambs.setdefault(hospitalid, {})[ambid] = {
        "lat": start_lat, "lon": start_lon, "updatedAt": now.isoformat(),
    }


    await send_hospital_sse(hospitalid, "amb_location", json.dumps({"ambid": ambid, "lat": start_lat, "lon": start_lon}))
    return {
        "message": "병원 확정 완료",
        "patientid": patientid,
        "hospitalid": hospitalid,
        "lat": h_lat,
        "lon": h_lon,
        "paths": paths,
        "eta": seconds,
    }

async def get_request_status(patientid, amb):
    mongoid = ObjectId(patientid)

    items = await emergency_request_collection.find({
        "paitentid": mongoid,
        "ambid": amb["ambid"]
    }).to_list(None)

    hospitalids = [i["hospitalid"] for i in items]
    hospitals = await hospital_all_collection.find(
        {"hospitalid": {"$in": hospitalids}},
        {"_id": 0, "hospitalid": 1, "name": 1},
    ).to_list(None)
    name_map = {h["hospitalid"]: h.get("name") for h in hospitals}

    return [
        {
            "hospitalid": i["hospitalid"],
            "name": name_map.get(i["hospitalid"]),
            "status": i["request_status"],
            "eta_seconds": i.get("eta_seconds"),   
        }
        for i in items
    ]

async def execute_cancel_transport(amb):
    ambid = amb["ambid"]

    req = await emergency_request_collection.find_one({"ambid": ambid, "request_status": "accepted"})
    if req is None:
        raise HTTPException(status_code=404, detail="진행 중인 이송이 없습니다.")

    res = await patients_collection.update_one({"_id": req["patientid"]},{
        "$set":{
            "request_status": "pending",
            "hospitalid": None,
            "handled_at": None
        }
    })
    if res.modified_count != 1:
        raise HTTPException(status_code=409, detail="이미 처리된 요청입니다.")
    
    await emergency_request_collection.update_one(
        {"_id": req["_id"]},
        {"$set": {"request_status": "offered"}},
    )

    hid = clear_amb(amb)
    target_hid = hid if hid is not None else req["hospitalid"]
    await send_hospital_sse(target_hid, "amb_arrived", json.dumps({"ambid": ambid}))

    hospitalids = await emergency_request_collection.distinct("hospitalid", {"patientid": req["patientid"]})
    await asyncio.gather(*(
        send_hospital_sse(h, "request_changed", "emergency_request_changed") for h in hospitalids
    ))

    return {"message": "운행 취소 완료", "patientid": str(req["patientid"])}