from pydantic import BaseModel, ConfigDict, EmailStr, Field

class AmbCreate(BaseModel):
    ambid: int
    name: str = Field(min_length=1, max_length=100)

class AmbLink(BaseModel):
    ambid: int

class EmergencyCallPatientRequests(BaseModel):
    name: str
    age: str
    symptom: str
    lat: float 
    lon: float 


class HospitalRecommendResponse(BaseModel):
    hpid: str
    hospitalid: int | None
    name: str
    severity: int | None
    is_member: bool
    eta_seconds: float | None
    er1_count: int
    er2_count: int
    er3_count: int
    er4_count: int
    location: dict
    score: float

class LocationReq(BaseModel):
    lat: float
    lon: float

class ConfirmBody(BaseModel):
    hospitalid: int