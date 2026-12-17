from fastapi import HTTPException

from db.mongo import users_collection


async def add_allowed_ip(body, user):
    ip_str = str(body.ip)

    userid = user.get("userid")
    if userid is None:
        raise HTTPException(status_code=401, detail="사용자 정보를 확인할 수 없습니다.")

    result = await users_collection.update_one({"userid": userid},{
        "$addToSet": {"allowed_ip": ip_str}
    })

    if result.matched_count == 0:
        raise HTTPException(status_code=401, detail="사용자 정보를 확인할 수 없습니다.")

    return {"message" : "허용 IP를 추가했습니다.", "ip": ip_str}
