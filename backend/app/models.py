import datetime
from sqlalchemy import Column, Integer, String, DateTime, ForeignKey, Text
from sqlalchemy.orm import relationship
from .database import Base

class SystemConfig(Base):
    __tablename__ = "system_configs"

    key = Column(String(50), primary_key=True, index=True)
    value = Column(String(255), nullable=False)

class Patient(Base):
    __tablename__ = "patients"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    name = Column(String(100), nullable=False)
    age = Column(Integer, nullable=False)
    phone_number = Column(String(20), nullable=False)
    condition = Column(String(100), nullable=False)
    literacy_level = Column(String(20), nullable=False)  # "low", "medium", "high"

    prescriptions = relationship("Prescription", back_populates="patient", cascade="all, delete-orphan", lazy="joined")
    cases = relationship("Case", back_populates="patient", cascade="all, delete-orphan", lazy="joined")

class Prescription(Base):
    __tablename__ = "prescriptions"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    patient_id = Column(Integer, ForeignKey("patients.id"), nullable=False)
    medicine_name = Column(String(100), nullable=False)
    days_supply = Column(Integer, nullable=False)
    last_refill_date = Column(String(10), nullable=False)  # YYYY-MM-DD
    cadence_days = Column(Integer, nullable=False)  # e.g., 30 days
    tablet_level = Column(Integer, nullable=False, default=30)
    tablets_per_day = Column(Integer, nullable=False, default=1)

    patient = relationship("Patient", back_populates="prescriptions")
    cases = relationship("Case", back_populates="prescription", cascade="all, delete-orphan", lazy="joined")

class Case(Base):
    __tablename__ = "cases"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    patient_id = Column(Integer, ForeignKey("patients.id"), nullable=False)
    prescription_id = Column(Integer, ForeignKey("prescriptions.id"), nullable=False)
    current_state = Column(String(50), nullable=False)  # state machine status
    created_at = Column(String(19), nullable=False)  # YYYY-MM-DD HH:MM:SS (simulated time)
    resolved_at = Column(String(19), nullable=True)  # YYYY-MM-DD HH:MM:SS (simulated time)

    patient = relationship("Patient", back_populates="cases")
    prescription = relationship("Prescription", back_populates="cases")
    reasoning_cards = relationship("ReasoningCard", back_populates="case", cascade="all, delete-orphan", lazy="joined")

class ReasoningCard(Base):
    __tablename__ = "reasoning_cards"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    case_id = Column(Integer, ForeignKey("cases.id"), nullable=False)
    agent_step = Column(String(50), nullable=False)  # e.g., "refill_predictor", "pharmacy_outreach", etc.
    decision = Column(String(50), nullable=False)  # e.g., "missed", "pre-approved", "approved", "notified", "confirmed"
    reason = Column(Text, nullable=False)
    timestamp = Column(String(19), nullable=False)  # YYYY-MM-DD HH:MM:SS (simulated time)

    case = relationship("Case", back_populates="reasoning_cards")
