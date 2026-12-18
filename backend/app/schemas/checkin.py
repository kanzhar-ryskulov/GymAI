from datetime import datetime

from pydantic import BaseModel, Field


class CheckInCodeRead(BaseModel):
    code: str
    expires_at: datetime


class CheckInRequest(BaseModel):
    code: str = Field(min_length=20, max_length=64)
