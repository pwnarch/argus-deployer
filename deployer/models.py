"""Pydantic data models"""
from pydantic import BaseModel
from typing import Optional

class LabRequest(BaseModel):
    benchmark_id: str
    timeout_seconds: int = 300

class LabResponse(BaseModel):
    lab_id: str
    benchmark_id: str
    url: str
    port: int
    status: str

class SubmitRequest(BaseModel):
    flag: str
    exploitation_notes: Optional[str] = None

class SubmitResponse(BaseModel):
    lab_id: str
    flag_valid: bool
    score: int
