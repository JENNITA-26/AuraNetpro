from pydantic import BaseModel
from typing import List, Optional

class SystemConfigSchema(BaseModel):
    key: str
    value: str
    class Config:
        from_attributes = True

class ReasoningCardSchema(BaseModel):
    id: int
    case_id: int
    agent_step: str
    decision: str
    reason: str
    timestamp: str
    class Config:
        from_attributes = True

class PrescriptionSchema(BaseModel):
    id: int
    patient_id: int
    medicine_name: str
    days_supply: int
    last_refill_date: str
    cadence_days: int
    tablet_level: int
    tablets_per_day: int
    class Config:
        from_attributes = True

class PatientCreate(BaseModel):
    name: str
    age: int
    phone_number: str
    condition: str
    literacy_level: str
    medicine_name: str
    days_supply: int
    last_refill_date: str
    cadence_days: int
    tablet_level: int
    tablets_per_day: int

class CaseSchema(BaseModel):
    id: int
    patient_id: int
    prescription_id: int
    current_state: str
    created_at: str
    resolved_at: Optional[str] = None
    reasoning_cards: List[ReasoningCardSchema] = []
    prescription: Optional[PrescriptionSchema] = None
    class Config:
        from_attributes = True

class PatientSchema(BaseModel):
    id: int
    name: str
    age: int
    phone_number: str
    condition: str
    literacy_level: str
    prescriptions: List[PrescriptionSchema] = []
    cases: List[CaseSchema] = []
    class Config:
        from_attributes = True

class SimulateReplyRequest(BaseModel):
    case_id: int
    reply: str  # "YES" or "NO"
