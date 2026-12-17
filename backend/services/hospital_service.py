from fastapi import HTTPException
from datetime import datetime, timezone, timedelta
import asyncio
import networkx as nx
import json
from services.sse_service import send_hospital_sse, send_amb_sse
from services.image_service import get_patient_image
from cache.traffic_cache import hospital_ambs
from db.mongo import patients_collection, emergency_request_collection, hospitals_collection, hospital_all_collection
from bson import ObjectId

async def get_hospital_info(hospital):
    return{
        "hospitalid": hospital["hospitalid"],
        "name": hospital["name"],
        "er_status": hospital.get("er_status"),
        "or_status": hospital.get("or_status")    
    }

async def get_er_info(hospital):
    result = await hospital_all_collection.find_one({"hospitalid": hospital["hospitalid"]},{
        "_id": 0,
        "er_count": 1, 
        "er1_count": 1,   
        "er2_count": 1,
        "er3_count": 1,
        "er4_count": 1,
        "er5_count": 1,
        "or_count": 1,
        "updated_at": 1
    })

    return result

async def get_patient_requests(hospital):
    hospitalid = hospital["hospitalid"]

    cursor = emergency_request_collection.find({
        "hospitalid": hospitalid,"request_status":"pending"
        }).sort([("severity",1), ("created_at", -1)])

    requests = await cursor.to_list(length=100)

    for item in requests:
        item["id"] = str(item.pop("_id"))
        item["patientid"] = str(item["patientid"])
        item["image"] = get_patient_image(item.get("image_key"))

    return requests

async def get_accepted_patients(hospital):
    cursor = patients_collection.find({
        "hospitalid": hospital["hospitalid"], "request_status": "accepted"
                                       }).sort("handled_at",-1)

    patients = await cursor.to_list(length=100)

    for patient in patients:
        patient["id"] = str(patient.pop("_id"))

    return patients

async def get_requests_list(hospital):
    cursor = emergency_request_collection.find({
        "hospitalid": hospital["hospitalid"], "request_status": {
            "$in": ["accepted","rejected","arrived","arrived"]
            }
        }).sort("handled_at",-1)

    items = await cursor.to_list(length=50)

    for item in items:
        item["id"] = str(item.pop("_id"))
        item["patientid"] = str(item["patientid"])

    return items

async def get_hospital_map(hospital):
    hospital_location = hospital.get("location")

    if not hospital_location:
        raise HTTPException(status_code=409,detail="병원 좌표가 등록되지 않았습니다.")

    return {
        "hospitalid": hospital["hospitalid"],
        "name": hospital.get("name"),
        "location": hospital_location
    }

async def execute_decision_request(patientid, body, hospital):
    now = datetime.now(timezone(timedelta(hours=9)))
    mongoid = ObjectId(patientid)

    result = await emergency_request_collection.find_one({
        "patientid": mongoid,
        "hospitalid": hospital["hospitalid"],
        "request_status": "pending"
    })

    if result is None:
        raise HTTPException(status_code=404, detail="요청을 찾을 수 없습니다.")

    if body.decision == "accepted":
        updated = await emergency_request_collection.update_one({"patientid": mongoid, "request_status": "pending", "hospitalid": hospital["hospitalid"]},
                                                {
                                                    "$set":{
                                                        "request_status": "offered",
                                                        "handled_at":now
                                                    }
                                                })

        if updated.modified_count != 1:
            raise HTTPException(status_code=409, detail="이미 처리된 요청입니다.")

        

        patient = await patients_collection.find_one({"_id": result["patientid"]})
        
        ambid = result.get("ambid")
        if ambid is not None:
            start_lat = float(patient["first_location"]["lat"])
            start_lon = float(patient["first_location"]["lon"])
            h_lat = float(hospital["location"]["lat"])
            h_lon = float(hospital["location"]["lon"])
            await send_amb_sse(ambid, "accepted", {
                "patientid": patientid,
                "hospitalid": hospital["hospitalid"],
            })

        await send_hospital_sse(hospital["hospitalid"], "request_changed", "offered")
        

    else:
        await emergency_request_collection.update_one({"patientid": mongoid, "request_status": "pending", "hospitalid": hospital["hospitalid"]},
                                                        {
                                                            "$set":{
                                                                "request_status": body.decision,
                                                                "rejection_reason": body.rejection_reason,
                                                                "handled_at":now
                                                            }
                                                        })
        await send_hospital_sse(hospital["hospitalid"], "request_changed", "rejected")

        ambid = result.get("amblid")
        if ambid is not None:
            await send_amb_sse(ambid, "rejected", {
                "patientid": patientid,
                "hospitalid": hospital["hospitalid"],
            })

    return {
        "message": "요청 처리 완료",
        "patientid": patientid,
        "request_status": body.decision
    }

async def update_hospital_er_or(body, hospital):
    updates = body.model_dump(exclude_unset=True)
    
    await hospitals_collection.update_one({"hospitalid": hospital["hospitalid"]},{
        "$set": updates
    })
    updated = await hospitals_collection.find_one({"hospitalid": hospital["hospitalid"]},{
        "_id": 0,
        "er_status": 1,
        "or_status": 1
    })

    return updated
    
async def get_equipment_info(hospital):
    equipments = await hospital_all_collection.find_one({"hospitalid": hospital["hospitalid"]},{
        "_id": 0,
        "equipment": 1
    })

    return equipments

async def get_stats_info(hospital):
    stats = await emergency_request_collection.find({"hospitalid": hospital["hospitalid"]}).to_list(None)

    symptom_count = {}
    accepted_count = sum(1 for s in stats if s.get("request_status") in ("accepted", "arrived"))
    rejected_count = sum(1 for s in stats if s.get("request_status") == "rejected")
    total_count = len(stats)

    for item in stats:
        symptom = item.get("symptom") or "미입력"
        symptom_count[symptom] = symptom_count.get(symptom,0) + 1

    duration = []
    for time in stats:
        handled_at = time.get("handled_at")
        created_at = time.get("created_at")

        if handled_at and created_at:
            duration.append((handled_at - created_at).total_seconds())

    average_seconds = (sum(duration)/len(duration) if duration else 0)

    transport = []
    for s in stats:
        if s.get("request_status") == "arrived" and s.get("handled_at") and s.get("arrived_at"):
            transport.append((s["arrived_at"] - s["handled_at"]).total_seconds())
    average_transport_seconds = sum(transport) / len(transport) if transport else 0
        
    return{
        "accepted_count": accepted_count,
        "rejected_count": rejected_count,
        "total_count": total_count,
        "symptom_count": symptom_count,
        "average_seconds": average_seconds,
        "average_transport_seconds": average_transport_seconds
    }

async def get_amb_location(hospital):
    ambs = hospital_ambs.get(hospital["hospitalid"], {})
    return [{"ambid": aid, "lat": loc["lat"], "lon": loc["lon"]} for aid, loc in ambs.items()]
