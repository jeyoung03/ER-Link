import httpx
import xml.etree.ElementTree as ET
import os
from datetime import datetime, timezone, timedelta
from fastapi import HTTPException
from db.mongo import traffic_info_collection, incident_info_collection
import asyncio

TRAFFIC_API_KEY = os.getenv("TRAFFIC_API_KEY")
TRAFFIC_URL = "https://openapi.its.go.kr:9443/trafficInfo"
EVENT_URL = "https://openapi.its.go.kr:9443/eventInfo"

#ITS 교통소통정보
async def get_traffic_snapshot(min_x: float, max_x: float, min_y:float, max_y: float):
    params ={
        "apiKey": TRAFFIC_API_KEY,
        "type" : "all",
        "drcType": "all",
        "minX": min_x, "maxX": max_x,
        "minY": min_y, "maxY": max_y,
        "getType": "xml",
    }
    try:
        async with httpx.AsyncClient(timeout=15) as client:
            response = await client.get(TRAFFIC_URL, params = params)
            response.raise_for_status()
    except httpx.HTTPError as exc:
        print(exc)
        raise HTTPException(status_code=502, detail="교통 API 오류")

    root = ET.fromstring(response.text)

    code = root.findtext("header/resultCode")
    if code != "0":
        raise HTTPException(status_code=502, detail="응답 실패")

    items = [
        {child.tag: (child.text or "") for child in item}
        for item in root.findall("body/items/item")
    ]

    return {
        "totalCount": root.findtext("body/totalCount"),
        "items": items
    }



async def execute_traffic_snapshot(label: str, bounds: dict):
    data = await get_traffic_snapshot(**bounds)
    await traffic_info_collection.insert_one({
        "collectedAt": datetime.now(timezone(timedelta(hours=9))),
        "label": label,
        "bounds": bounds,
        "totalCount": data["totalCount"],
        "itemCount": len(data["items"]),
        "items": data["items"]
    })

    return len(data["items"])

#ITS 돌발정보
async def get_incident_snapshot(min_x, max_x, min_y, max_y):
    params ={
        "apiKey": TRAFFIC_API_KEY,
        "type" : "all",
        "eventType": "all",
        "minX": min_x, "maxX": max_x,
        "minY": min_y, "maxY": max_y,
        "getType": "xml",
    }
    try:
        async with httpx.AsyncClient(timeout=15) as client:
            response = await client.get(EVENT_URL, params = params)
            response.raise_for_status()
    except httpx.HTTPError as exc:
        print(exc)
        raise HTTPException(status_code=502, detail="돌발정보 API 오류")

    root = ET.fromstring(response.text)

    code = root.findtext("header/resultCode")
    if code != "0":
        raise HTTPException(status_code=502, detail="응답 실패")

    items = [
        {child.tag: (child.text or "") for child in item}
        for item in root.findall("body/items/item")
    ]

    return {
        "totalCount": root.findtext("body/totalCount"),
        "items": items
    }

async def execute_incident_snapshot(label: str, bounds:dict):
    data = await get_incident_snapshot(**bounds)
    await incident_info_collection.insert_one({
        "collectedAt": datetime.now(timezone(timedelta(hours=9))),
        "label": label,
        "bounds": bounds,
        "totalCount": data["totalCount"],
        "itemCount": len(data["items"]),
        "items": data["items"]
    })

    return len(data["items"])