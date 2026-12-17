import os 
import boto3

import asyncio
from uuid import uuid4
from fastapi import UploadFile, HTTPException

R2_PUBLIC_KEY= os.getenv("R2_PUBLIC_KEY")
R2_ACCESS_KEY= os.getenv("R2_ACCESS_KEY")
R2_SECRET_ACCESS_KEY = os.getenv("R2_SECRET_ACCESS_KEY")
R2_ACCOUNT_ID = os.getenv("R2_ACCOUNT_ID")
R2_BUCKET_NAME = os.getenv("R2_BUCKET_NAME")


r2 = boto3.client(
    "s3",
    endpoint_url= f"https://{R2_ACCOUNT_ID}.r2.cloudflarestorage.com",
    aws_access_key_id = R2_ACCESS_KEY,
    aws_secret_access_key = R2_SECRET_ACCESS_KEY,
    region_name="auto"
)

async def upload_patient_image(image: UploadFile | None):
    if image is None:
        return None

    if image.content_type not in {"image/jpeg", "image/png", "image/webp"}:
        raise HTTPException(status_code=400, detail="지원하지 않는 사진 형식입니다.")

    image_bytes = await image.read()
    if not image_bytes:
        raise HTTPException(status_code=400, detail="이미지 파일이 비어있습니다.")

    image_key = f"patients/{uuid4().hex}"

    await asyncio.to_thread(
        r2.put_object,
        Bucket=R2_BUCKET_NAME,
        Key=image_key,
        Body=image_bytes,
        ContentType=image.content_type
    )

    return image_key

def get_patient_image(image_key: str | None):
    if not image_key:
        return None

    return r2.generate_presigned_url("get_object", Params={
        "Bucket": R2_BUCKET_NAME,
        "Key": image_key
    },
    ExpiresIn=300,
    )