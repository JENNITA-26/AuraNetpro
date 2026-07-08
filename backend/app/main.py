import os
import logging
from datetime import datetime, timedelta
from typing import List

from fastapi import FastAPI, Depends, HTTPException, Form, Request
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session

from .database import engine, Base, get_db, SessionLocal
from .models import Patient, Prescription, Case, ReasoningCard, SystemConfig
from .schemas import PatientSchema, CaseSchema, SystemConfigSchema, SimulateReplyRequest, PatientCreate
from .agents.orchestrator import (
    run_orchestrator_pipeline,
    get_simulated_date,
    parse_date,
    generate_patient_message,
    send_whatsapp_message
)

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Initialize FastAPI
app = FastAPI(title="NeverMissed - Autonomous Refill Backend")

# Allow CORS for React frontend (usually runs on port 5173)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Ensure database tables exist
Base.metadata.create_all(bind=engine)

# DB SEEDING FUNCTION
def seed_database(db: Session):
    # Check if we already have patients
    if db.query(Patient).count() > 0:
        logger.info("Database already seeded. Skipping.")
        return

    logger.info("Seeding database with default patient personas...")

    # Seed system clock configuration
    sim_date = SystemConfig(key="simulated_today", value="2026-07-08")
    db.add(sim_date)

    # 1. Suresh Kumar (Diabetes, Low Literacy) - Standard Successful Flow
    suresh = Patient(
        name="Suresh Kumar",
        age=68,
        phone_number="+15550199",
        condition="Diabetes",
        literacy_level="low"
    )
    db.add(suresh)
    db.flush()

    suresh_rx = Prescription(
        patient_id=suresh.id,
        medicine_name="Metformin 500mg",
        days_supply=30,
        last_refill_date="2026-06-05",  # Refill due 2026-07-05, it is 2026-07-08 (Missed by 3 days)
        cadence_days=30,
        tablet_level=0,
        tablets_per_day=1
    )
    db.add(suresh_rx)

    # 2. Maria Lopez (Hypertension, Medium Literacy) - Requires Doctor Auth -> Approved instantly
    maria = Patient(
        name="Maria Lopez",
        age=72,
        phone_number="+15550198",
        condition="Hypertension",
        literacy_level="medium"
    )
    db.add(maria)
    db.flush()

    maria_rx = Prescription(
        patient_id=maria.id,
        medicine_name="Lisinopril 10mg",
        days_supply=30,
        last_refill_date="2026-06-05",  # Refill due 2026-07-05 (Missed by 3 days)
        cadence_days=30,
        tablet_level=0,
        tablets_per_day=1
    )
    db.add(maria_rx)

    # 3. James Smith (Heart Condition, High Literacy) - CVS Approved -> Patient declines (NO)
    james = Patient(
        name="James Smith",
        age=65,
        phone_number="+15550197",
        condition="Heart Condition",
        literacy_level="high"
    )
    db.add(james)
    db.flush()

    james_rx = Prescription(
        patient_id=james.id,
        medicine_name="Atorvastatin 20mg",
        days_supply=30,
        last_refill_date="2026-06-05",  # Refill due 2026-07-05 (Missed by 3 days)
        cadence_days=30,
        tablet_level=0,
        tablets_per_day=1
    )
    db.add(james_rx)

    # 4. Betty Davis (Osteoporosis, Low Literacy) - Needs Auth -> Doctor Pending -> Escapes to Timeout
    betty = Patient(
        name="Betty Davis",
        age=80,
        phone_number="+15550196",
        condition="Osteoporosis",
        literacy_level="low"
    )
    db.add(betty)
    db.flush()

    betty_rx = Prescription(
        patient_id=betty.id,
        medicine_name="Alendronate 70mg",
        days_supply=30,
        last_refill_date="2026-06-05",  # Refill due 2026-07-05 (Missed by 3 days)
        cadence_days=30,
        tablet_level=0,
        tablets_per_day=1
    )
    db.add(betty_rx)

    # 5. David Chen (Asthma, Medium Literacy) - Insurance Denial Flow
    david = Patient(
        name="David Chen",
        age=55,
        phone_number="+15550195",
        condition="Asthma",
        literacy_level="medium"
    )
    db.add(david)
    db.flush()

    david_rx = Prescription(
        patient_id=david.id,
        medicine_name="Albuterol Inhaler",
        days_supply=30,
        last_refill_date="2026-06-05",  # Refill due 2026-07-05 (Missed by 3 days)
        cadence_days=30,
        tablet_level=0,
        tablets_per_day=1
    )
    db.add(david_rx)

    # 6. Elena Rostova (Diabetes, High Literacy) - On Track (no active case triggered yet)
    elena = Patient(
        name="Elena Rostova",
        age=45,
        phone_number="+15550194",
        condition="Diabetes",
        literacy_level="high"
    )
    db.add(elena)
    db.flush()

    elena_rx = Prescription(
        patient_id=elena.id,
        medicine_name="Insulin Glargine 100U",
        days_supply=30,
        last_refill_date="2026-07-01",  # Refill due 2026-07-31, On track
        cadence_days=30,
        tablet_level=23,
        tablets_per_day=1
    )
    db.add(elena_rx)

    db.commit()
    logger.info("Database successfully seeded.")

# Run seeding on startup
db = SessionLocal()
try:
    seed_database(db)
finally:
    db.close()


# --- DASHBOARD API ENDPOINTS ---

@app.get("/api/patients", response_model=List[PatientSchema])
def get_patients(db: Session = Depends(get_db)):
    """Fetch all patients and their prescriptions / cases."""
    return db.query(Patient).all()

@app.post("/api/patients", response_model=PatientSchema)
def create_patient(payload: PatientCreate, db: Session = Depends(get_db)):
    """Register a new patient and their initial prescription."""
    patient = Patient(
        name=payload.name,
        age=payload.age,
        phone_number=payload.phone_number,
        condition=payload.condition,
        literacy_level=payload.literacy_level
    )
    db.add(patient)
    db.flush()

    rx = Prescription(
        patient_id=patient.id,
        medicine_name=payload.medicine_name,
        days_supply=payload.days_supply,
        last_refill_date=payload.last_refill_date,
        cadence_days=payload.cadence_days,
        tablet_level=payload.tablet_level,
        tablets_per_day=payload.tablets_per_day
    )
    db.add(rx)
    db.commit()
    db.refresh(patient)
    return patient

@app.delete("/api/patients/{patient_id}")
def delete_patient(patient_id: int, db: Session = Depends(get_db)):
    """Delete a patient record along with their prescriptions and cases."""
    patient = db.query(Patient).filter(Patient.id == patient_id).first()
    if not patient:
        raise HTTPException(status_code=404, detail="Patient not found")
    db.delete(patient)
    db.commit()
    return {"success": True, "message": f"Patient {patient_id} deleted successfully"}

@app.get("/api/cases", response_model=List[CaseSchema])
def get_cases(db: Session = Depends(get_db)):
    """Fetch all medication refill cases, sorted by creation date."""
    return db.query(Case).order_by(Case.id.desc()).all()

@app.get("/api/config", response_model=SystemConfigSchema)
def get_config(db: Session = Depends(get_db)):
    """Fetch current simulated date config."""
    config = db.query(SystemConfig).filter(SystemConfig.key == "simulated_today").first()
    if not config:
        config = SystemConfig(key="simulated_today", value="2026-07-08")
        db.add(config)
        db.commit()
    return config

# --- SIMULATION & BUSINESS LOGIC ---

@app.post("/api/simulate/next-day")
def simulate_next_day(db: Session = Depends(get_db)):
    """
    Increments the simulated system date by 1 day, then triggers the 4-agent orchestrator.
    """
    config = db.query(SystemConfig).filter(SystemConfig.key == "simulated_today").first()
    current_date = parse_date(config.value)
    next_date = current_date + timedelta(days=1)
    config.value = next_date.strftime("%Y-%m-%d")
    
    # REDUCE TABLET LEVEL FOR ALL PRESCRIPTIONS
    prescriptions = db.query(Prescription).all()
    for rx in prescriptions:
        rx.tablet_level = max(0, rx.tablet_level - rx.tablets_per_day)
        
    db.commit()

    # Trigger the agent pipeline for the new day
    run_orchestrator_pipeline(db)

    return {
        "success": True,
        "new_date": config.value,
        "message": f"Time advanced to {config.value} and agent pipeline executed."
    }

@app.post("/api/simulate/patient-reply")
def simulate_patient_reply(req: SimulateReplyRequest, db: Session = Depends(get_db)):
    """
    Simulates receiving a WhatsApp YES/NO response from a patient.
    Allows testing/demoing the final human-in-the-loop validation without Twilio live config.
    """
    case = db.query(Case).filter(Case.id == req.case_id).first()
    if not case:
        raise HTTPException(status_code=404, detail="Case not found")

    if case.current_state != "AWAITING_PATIENT_RESPONSE":
        raise HTTPException(
            status_code=400,
            detail=f"Cannot reply to case in state: {case.current_state}"
        )

    # Process response
    process_patient_response(db, case, req.reply.upper())
    return {"success": True, "new_state": case.current_state}

@app.post("/api/simulate/doctor-approve/{case_id}")
def simulate_doctor_approve(case_id: int, db: Session = Depends(get_db)):
    """
    Simulates a doctor approving a pending or escalated request.
    Allows manual override/resolution of stalled doctor requests.
    """
    case = db.query(Case).filter(Case.id == case_id).first()
    if not case:
        raise HTTPException(status_code=404, detail="Case not found")

    if case.current_state not in ("DOCTOR_AUTH_PENDING", "DOCTOR_TIMEOUT_ESCALATED"):
        raise HTTPException(
            status_code=400,
            detail=f"Cannot manually authorize doctor for state: {case.current_state}"
        )

    simulated_today = get_simulated_date(db)

    # Transition state to doctor approved
    case.current_state = "DOCTOR_APPROVED"
    reason = (
        f"Dr. Bennett (EHR API) approved request after manual caregiver check-in. "
        f"Authorization code AUTH-M9930 issued. Transitioning to notification step."
    )
    card = ReasoningCard(
        case_id=case.id,
        agent_step="doctor_auth",
        decision="approved",
        reason=reason,
        timestamp=f"{simulated_today} 10:00:00"
    )
    db.add(card)
    db.commit()

    # Immediately run Patient Notifier Agent to send WhatsApp
    from .agents.orchestrator import run_patient_notifier_agent
    run_patient_notifier_agent(db, simulated_today)

    return {"success": True, "message": "Doctor request approved and notifier triggered."}


# --- PATIENT REPLY WEBHOOK BUSINESS LOGIC ---

def process_patient_response(db: Session, case: Case, reply: str):
    """
    Updates the case and sends confirmation WhatsApp based on YES/NO reply.
    """
    simulated_today = get_simulated_date(db)
    patient = case.patient
    rx = case.prescription
    first_name = patient.name.split()[0] if patient.name else "there"

    if "YES" in reply:
        case.current_state = "CONFIRMED"
        case.resolved_at = f"{simulated_today} 15:00:00"
        
        # Update last refill date for prescription to simulated today to show they got refilled!
        rx.last_refill_date = simulated_today
        rx.tablet_level = rx.days_supply  # Reset tablet level to full supply upon refill!

        # Send warm confirmation message
        msg_body = f"Thank you {first_name}! Your medicine will be ready at CVS Pharmacy on {simulated_today}. No need to call anyone. ❤️"
        send_whatsapp_message(patient.phone_number, msg_body)

        # Log reasoning card
        reason = (
            f"Patient replied YES via WhatsApp. Completed Human-In-The-Loop check. "
            f"Prescription for {rx.medicine_name} submitted to CVS Pharmacy for fulfillment. "
            f"Last refill date updated to {simulated_today}. Case successfully resolved."
        )
        card = ReasoningCard(
            case_id=case.id,
            agent_step="patient_reply",
            decision="confirmed",
            reason=reason,
            timestamp=f"{simulated_today} 15:00:00"
        )
        db.add(card)

    elif "NO" in reply:
        case.current_state = "CANCELLED_BY_PATIENT"
        case.resolved_at = f"{simulated_today} 15:00:00"

        # Update last refill date for prescription to simulated today to prevent daily pestering
        rx.last_refill_date = simulated_today

        # Send polite cancellation acknowledgement
        msg_body = f"Thank you {first_name}. We have cancelled this request. We will check in again next month. Have a great day! 😊"
        send_whatsapp_message(patient.phone_number, msg_body)

        # Log reasoning card
        reason = (
            f"Patient replied NO via WhatsApp. Cancelled refill process per patient request. "
            f"No further messages will be sent for this cycle. Case resolved as cancelled."
        )
        card = ReasoningCard(
            case_id=case.id,
            agent_step="patient_reply",
            decision="cancelled",
            reason=reason,
            timestamp=f"{simulated_today} 15:00:00"
        )
        db.add(card)
    else:
        # User replied with something else - request YES/NO
        msg_body = f"Hi {first_name}, please reply YES to get your medicine, or NO if you don't need it yet. Thank you!"
        send_whatsapp_message(patient.phone_number, msg_body)
        
        reason = (
            f"Patient replied with unrecognized text: '{reply}'. "
            f"Responded asking for YES or NO confirmation. Case remains in AWAITING_RESPONSE."
        )
        card = ReasoningCard(
            case_id=case.id,
            agent_step="patient_reply",
            decision="invalid_reply",
            reason=reason,
            timestamp=f"{simulated_today} 15:00:00"
        )
        db.add(card)

    db.commit()


# --- TWILIO WHATSAPP WEBHOOK ---

@app.post("/webhook/patient-reply")
async def twilio_webhook(
    request: Request,
    db: Session = Depends(get_db)
):
    """
    Twilio WhatsApp Sandbox webhook.
    Endpoint: /webhook/patient-reply
    Receives incoming form-data from Twilio, parses From and Body, matches the active patient,
    and updates their case state.
    """
    form_data = await request.form()
    from_number = form_data.get("From", "")
    body = form_data.get("Body", "").strip()

    logger.info(f"Received webhook from Twilio: From={from_number}, Body={body}")

    # Twilio's From format is "whatsapp:+15550199"
    # Clean the numbers to find a match
    cleaned_from = from_number.replace("whatsapp:", "").strip()

    # Search for patient matching this phone number (or partial matching)
    patient = None
    all_patients = db.query(Patient).all()
    for p in all_patients:
        # Check if the number matches or if one contains the other
        p_phone = p.phone_number.strip()
        if p_phone in cleaned_from or cleaned_from in p_phone:
            patient = p
            break

    if not patient:
        logger.warning(f"No patient found matching phone number: {cleaned_from}")
        return {"status": "ignored", "reason": "Patient number not found"}

    # Find the active case awaiting response
    case = db.query(Case).filter(
        Case.patient_id == patient.id,
        Case.current_state == "AWAITING_PATIENT_RESPONSE"
    ).first()

    if not case:
        logger.warning(f"No active case awaiting response found for patient {patient.name}")
        return {"status": "ignored", "reason": "No active case awaiting reply"}

    process_patient_response(db, case, body.upper())
    return {"status": "success", "new_state": case.current_state}


# --- MOCK OUTSIDE API ENDPOINTS FOR DEMO / TEST PURPOSES ---

@app.get("/mock/pharmacy/check-refill")
def mock_pharmacy_check(patient_name: str, medicine_name: str):
    """
    Simulated CVS/Surescripts API.
    In production, this would integrate with Surescripts RxHub or FHIR pharmacy portal APIs.
    """
    from .agents.orchestrator import mock_pharmacy_refill_check
    return mock_pharmacy_refill_check(patient_name, medicine_name)

@app.get("/mock/doctor/request-auth")
def mock_doctor_auth(patient_name: str, medicine_name: str):
    """
    Simulated Electronic Health Record (EHR) auth endpoint.
    In production, this would submit a FHIR MedicationRequest or Surescripts Refill Renewal message.
    """
    from .agents.orchestrator import mock_doctor_auth_request
    return mock_doctor_auth_request(patient_name, medicine_name)

@app.get("/mock/insurance/check")
def mock_insurance_api(patient_name: str):
    """
    Simulated Real-Time Eligibility (RTE) / Benefit Check API.
    In production, this would be a HIPAA 270/271 transaction or Real-Time Benefit Check (RTBC) API.
    """
    from .agents.orchestrator import mock_insurance_check
    return {"insurance_ok": mock_insurance_check(patient_name)}
