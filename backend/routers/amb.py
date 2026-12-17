from fastapi import APIRouter, HTTPException, status, Depends, Form, File, UploadFile
from bson import ObjectId
import httpx
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
import os

from db.mongo import amb_collection
from routers.auth import get_current_user
from models.amb import LocationReq

from services.amb_service import get_recommend_hospital, create_patient_status, get_transported_patient, execute_nearby_incidents, update_amb_location, execute_amb_arrived, execute_confirm_request,get_request_status, execute_cancel_transport
from services.sse_service import execute_amb_sse
from services.image_service import upload_patient_image

from models.amb import EmergencyCallPatientRequests, ConfirmBody

router = APIRouter()

ER_API_KEY = os.getenv("ER_API_KEY")

#amb id 가져오기
async def get_current_amb(user=Depends(get_current_user),):
    ambid = user.get("ambid")

    if user.get("role") != "amb":
        raise HTTPException(status_code=403, detail="구급대원 계정만 접근 가능합니다.")

    if ambid is None:
        raise HTTPException(status_code=403, detail="구급대원과의 연결이 되어있지 않습니다. 관리자에게 문의해주세요.")

    amb = await amb_collection.find_one({"ambid": ambid})

    if not amb:
        raise HTTPException(status_code=404, detail="구급대원 정보가 없습니다.")

    return amb

#amb sse
@router.get("/sse", summary="sse 접속유지")
async def amb_sse(amb = Depends(get_current_amb)):
    return await execute_amb_sse(amb)

#중증도 예측 모델 임시
async def severity_model(image_file: bytes | None):
    if image_file is None:
        return 5
    severity = 5
    return severity

#emergency-call
@router.post("/emergency/call",summary="모바일 응급구조 콜(모바일에 hospital_recommend 반환)")
async def get_emergency_call(name: str = Form(...),
                            age: str = Form(...),
                            symptom: str = Form(...),
                            lat: float = Form(...),
                            lon: float = Form(...),
                            image_file: UploadFile | None = File(None),
                            amb = Depends(get_current_amb)
                        ):

    req = EmergencyCallPatientRequests(
        name=name,
        age=age,
        symptom=symptom,
        lat=lat,
        lon=lon,
    )
    image_bytes = None
    image_key = None

    if image_file is not None:
        image_bytes = await image_file.read()
        image_file.file.seek(0)
        image_key = await upload_patient_image(image_file)
    #중증도 예측 모델
    severity = await severity_model(image_bytes)

    
    ambid = amb["ambid"]

    #플러터(모바일 앱)에서 환자 정보 입력
    result = await create_patient_status(req, ambid, severity, image_key)
    patientid = result.inserted_id

    #추천 병원 탐색(hospital_all 으로 전체 좌표 조회) =>   
    hospital_recommend = await get_recommend_hospital(req ,req.lat, req.lon, severity, patientid,image_key,amb)

    return hospital_recommend

#수행한 환자 list
@router.get("/patient/list", summary="수행한 환자 리스트")
async def get_patient_list(amb = Depends(get_current_amb)):
    patients = await get_transported_patient(amb)

    return patients

#돌발정보 10km 라우터
@router.get("/incidents/nearby")
async def nearby_incidents(lat, lon, amb=Depends(get_current_amb)):
    return await execute_nearby_incidents(lat,lon)

@router.post("/location")
async def amb_location(body: LocationReq, amb=Depends(get_current_amb)):
    return await update_amb_location(body,amb)

@router.post("/arrived")
async def amb_arrvied(amb=Depends(get_current_amb)):
    return await execute_amb_arrived(amb)

@router.post("/requests/{patientid}/confirm")
async def confirm_hospital(patientid: str, body:ConfirmBody, amb=Depends(get_current_amb)):
    return await execute_confirm_request(patientid, body.hospitalid, amb["ambid"])

@router.get("/requests/{patientid}/statuses")
async def request_statuses(patientid: str, amb=Depends(get_current_amb)):
    return await get_request_status(patientid, amb)

@router.post("/calcel")
async def cancel_transport(amb=Depends(get_current_amb)):
    return await execute_cancel_transport(amb)