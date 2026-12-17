from fastapi import FastAPI,Depends
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from routers import auth, hospital, control,admin, amb
from contextlib import asynccontextmanager
from db.mongo import link_edge_map_collection, traffic_info_collection, incident_info_collection

from services.amb_service import apply_realtime, G, apply_incident
from cache.traffic_cache import link_to_edge , incident_cache


@asynccontextmanager
#테스트 용 한번만 실행
async def lifespan(app: FastAPI):
    rows = await link_edge_map_collection.find().to_list(None)
    link_to_edge.update({r["linkId"]: (r["u"], r["v"], r["key"]) for r in rows})
    print("링크 매핑 로드:", len(link_to_edge))

    snap = await traffic_info_collection.find_one(sort=[("collectedAt", -1)])
    applied = apply_realtime(G, link_to_edge, snap["items"])
    print("반영된 간선 수:", applied)



    inc = await incident_info_collection.find_one(sort=[("collectedAt", -1)])
    if inc:
        items = []
        for it in inc["items"]:
            try:
                items.append({**it, "lat": float(it["coordY"]), "lon": float(it["coordX"])})
            except (ValueError, KeyError):
                continue                      # 좌표 없는 항목은 제외
        incident_cache["items"] = items
        incident_cache["updatedAt"] = inc["collectedAt"].isoformat()
    print("돌발정보 로드:", len(incident_cache["items"]))

    applied_inc = apply_incident(G, link_to_edge, incident_cache["items"])
    print("사고 페널티 적용 간선:", applied_inc)    
    match = total = 0
    for it in snap["items"]:
        e = link_to_edge.get(str(it["linkId"]))
        if not e:
            continue
        name = G[e[0]][e[1]][e[2]].get("name")
        name = name[0] if isinstance(name, list) else name
        if name:
            total += 1
            if name == it["roadName"]:
                match += 1
    print("도로명 일치:", match, "/", total)
    yield



app = FastAPI(title="응급실 관제 시스템", lifespan=lifespan)

app.include_router(auth.router, prefix="/auth", tags=["Auth"])
app.include_router(hospital.router, prefix="/hospital", tags=["Hospital"], dependencies=[Depends(auth.get_current_user)])
app.include_router(control.router, prefix="/control", tags=["Control"])
app.include_router(admin.router, prefix="/admin", tags=["Admin"], dependencies=[Depends(auth.get_current_user)])
app.include_router(amb.router, prefix="/amb", tags=["Amb"], dependencies=[Depends(auth.get_current_user)])

app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5173","http://localhost:8000", "https://er-capstone-g.onrender.com"],
                   allow_credentials=True, allow_methods=["GET","POST","PUT","PATCH","DELETE","OPTIONS"], allow_headers=["*"])