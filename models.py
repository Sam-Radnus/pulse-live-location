import re
from datetime import time

from pydantic import BaseModel, field_validator

US_PLATE_PATTERN = re.compile(r"^[A-Z0-9]{1,8}$")
MESSAGE_ID_PATTERN = re.compile(r"^[^:]+:\d+:\d+$")

class VehicleInfo(BaseModel):
    vehicle_id: str
    number_plate: str
    vehicle_name: str

    @field_validator("number_plate")
    @classmethod
    def validate_number_plate(cls, v: str) -> str:
        plate = v.strip().upper().replace(" ", "").replace("-", "")
        if not US_PLATE_PATTERN.match(plate):
            raise ValueError(
                "Invalid US number plate. Must be 1-8 alphanumeric characters."
            )
        return plate


class Message(BaseModel):
    message_id: str
    lat: float
    long: float
    time: time
    driver_id: str
    vehicle_info: VehicleInfo

    @field_validator("message_id")
    @classmethod
    def validate_message_id(cls, v: str) -> str:
        if not MESSAGE_ID_PATTERN.match(v):
            raise ValueError(
                "message_id must follow the format {vehicle_id}:{unix_timestamp_ms}:{sequence}"
            )
        return v

    @field_validator("lat")
    @classmethod
    def validate_lat(cls, v: float) -> float:
        if not -90 <= v <= 90:
            raise ValueError("Latitude must be between -90 and 90.")
        return v

    @field_validator("long")
    @classmethod
    def validate_long(cls, v: float) -> float:
        if not -180 <= v <= 180:
            raise ValueError("Longitude must be between -180 and 180.")
        return v
