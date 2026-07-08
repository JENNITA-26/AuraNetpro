import datetime
import json
import logging
from sqlalchemy.orm import Session
from ..database import engine
from ..models import Patient, Prescription, Case, ReasoningCard, SystemConfig
from ..gemini_client import generate_patient_message, ai_predict_refill_due
from ..twilio_client import send_whatsapp_message

logger = logging.getLogger(__name__)

# Helper to get the simulated system date
def get_simulated_date(db: Session) -> str:
    config = db.query(SystemConfig).filter(SystemConfig.key == "simulated_today").first()
    if not config:
        # Default to 2026-07-08
        config = SystemConfig(key="simulated_today", value="2026-07-08")
        db.add(config)
        db.commit()
    return config.value

def parse_date(date_str: str) -> datetime.date:
    return datetime.datetime.strptime(date_str, "%Y-%m-%d").date()

def add_days_to_date(date_str: str, days: int) -> str:
    d = parse_date(date_str)
    new_d = d + datetime.timedelta(days=days)
    return new_d.strftime("%Y-%m-%d")

# 1. REFILL PREDICTOR AGENT
def run_refill_predictor_agent(db: Session, simulated_today: str):
    """
    Reads active prescriptions, delegates cycle calculations to the AI Refill Predictor Agent,
    and flags missed refill cases.
    """
    logger.info("Running Refill Predictor Agent...")
    prescriptions = db.query(Prescription).all()

    for rx in prescriptions:
        # Check if there is an active/open case for this prescription
        active_case = db.query(Case).filter(
            Case.prescription_id == rx.id,
            Case.current_state.notin_(["CONFIRMED", "CANCELLED_BY_PATIENT"])
        ).first()

        if not active_case:
            # Delegate to AI cycle check
            ai_result = ai_predict_refill_due(
                medicine_name=rx.medicine_name,
                days_supply=rx.days_supply,
                last_refill_date=rx.last_refill_date,
                simulated_today=simulated_today
            )
            
            if ai_result["is_due_or_missed"]:
                # Create a new missed refill case
                new_case = Case(
                    patient_id=rx.patient_id,
                    prescription_id=rx.id,
                    current_state="PREDICTED_MISSED",
                    created_at=f"{simulated_today} 08:00:00"
                )
                db.add(new_case)
                db.flush() # get id

                # Log Reasoning Card
                card = ReasoningCard(
                    case_id=new_case.id,
                    agent_step="refill_predictor",
                    decision="missed",
                    reason=ai_result["reason"],
                    timestamp=f"{simulated_today} 08:01:00"
                )
                db.add(card)
                logger.info(f"Refill Predictor: Case {new_case.id} created for {rx.patient.name}")
        db.commit()

# 2. PHARMACY OUTREACH AGENT
def run_pharmacy_outreach_agent(db: Session, simulated_today: str):
    """
    Contacts the mock pharmacy and insurance system for cases in PREDICTED_MISSED.
    Determines if refill is pre-approved or requires doctor auth, or if insurance is denied.
    """
    logger.info("Running Pharmacy Outreach Agent...")
    cases = db.query(Case).filter(Case.current_state == "PREDICTED_MISSED").all()

    for case in cases:
        patient = case.patient
        rx = case.prescription
        
        # Call mock insurance check
        insurance_ok = mock_insurance_check(patient.name)
        if not insurance_ok:
            case.current_state = "INSURANCE_DENIED"
            reason = (
                f"Contacted BlueShield partner API. Patient's insurance coverage check returned DENIED. "
                f"Reason: Plan authorization code expired. Proceeding to notify patient with supportive message."
            )
            card = ReasoningCard(
                case_id=case.id,
                agent_step="pharmacy_outreach",
                decision="insurance_denied",
                reason=reason,
                timestamp=f"{simulated_today} 09:00:00"
            )
            db.add(card)
            logger.info(f"Pharmacy Outreach: Case {case.id} insurance check denied for {patient.name}")
            db.commit()
            continue

        # Call mock pharmacy check
        pharmacy_result = mock_pharmacy_refill_check(patient.name, rx.medicine_name)
        
        if pharmacy_result["pre_approved"]:
            case.current_state = "PHARMACY_APPROVED"
            reason = (
                f"Contacted CVS Pharmacy API for {rx.medicine_name}. Refill is PRE-APPROVED. "
                f"No doctor authorization needed as active renewals remain on file. "
                f"Insurance verification succeeded (Copay: $0.00)."
            )
            card = ReasoningCard(
                case_id=case.id,
                agent_step="pharmacy_outreach",
                decision="pre-approved",
                reason=reason,
                timestamp=f"{simulated_today} 09:15:00"
            )
            db.add(card)
            logger.info(f"Pharmacy Outreach: Case {case.id} pre-approved for {patient.name}")
        else:
            case.current_state = "PHARMACY_REJECTED_NEEDS_AUTH"
            reason = (
                f"Contacted CVS Pharmacy API for {rx.medicine_name}. Pharmacy returned REJECTED. "
                f"Reason: 0 refills remaining. New physician authorization required. "
                f"Escalating request to Doctor Authorization Agent."
            )
            card = ReasoningCard(
                case_id=case.id,
                agent_step="pharmacy_outreach",
                decision="needs_auth",
                reason=reason,
                timestamp=f"{simulated_today} 09:15:00"
            )
            db.add(card)
            logger.info(f"Pharmacy Outreach: Case {case.id} needs doctor auth for {patient.name}")
        
        db.commit()

# 3. DOCTOR AUTHORIZATION AGENT
def run_doctor_authorization_agent(db: Session, simulated_today: str):
    """
    Sends authorization requests to doctor for cases in PHARMACY_REJECTED_NEEDS_AUTH.
    Also checks pending doctor cases for timeouts.
    """
    logger.info("Running Doctor Authorization Agent...")
    
    # Process new doctor requests
    new_cases = db.query(Case).filter(Case.current_state == "PHARMACY_REJECTED_NEEDS_AUTH").all()
    for case in new_cases:
        patient = case.patient
        rx = case.prescription
        
        doctor_result = mock_doctor_auth_request(patient.name, rx.medicine_name)
        
        if doctor_result["approved"]:
            case.current_state = "DOCTOR_APPROVED"
            reason = (
                f"Submitted electronic refill request to Dr. Reynolds (EHR API). "
                f"Status: APPROVED. Authorization code AUTH-99281 issued. "
                f"Moving to patient notification step."
            )
            card = ReasoningCard(
                case_id=case.id,
                agent_step="doctor_auth",
                decision="approved",
                reason=reason,
                timestamp=f"{simulated_today} 11:30:00"
            )
            db.add(card)
            logger.info(f"Doctor Auth: Case {case.id} approved instantly for {patient.name}")
        else:
            # Stays pending
            case.current_state = "DOCTOR_AUTH_PENDING"
            reason = (
                f"Submitted renewal authorization request to Dr. Bennett (EHR API). "
                f"Status: PENDING. Clinic staff placed request in queue. "
                f"Orchestrator will poll for approval or escalate if timeout occurs."
            )
            card = ReasoningCard(
                case_id=case.id,
                agent_step="doctor_auth",
                decision="pending",
                reason=reason,
                timestamp=f"{simulated_today} 11:30:00"
            )
            db.add(card)
            logger.info(f"Doctor Auth: Case {case.id} pending doctor review for {patient.name}")
        db.commit()

    # Check pending doctor cases for escalation (if they have been pending for at least 1 simulated day)
    pending_cases = db.query(Case).filter(Case.current_state == "DOCTOR_AUTH_PENDING").all()
    for case in pending_cases:
        # Check if the case was created (or entered pending) on a previous date
        created_date_str = case.created_at.split()[0]
        if created_date_str != simulated_today:
            # We escalate because it has been pending for at least 1 simulated day
            case.current_state = "DOCTOR_TIMEOUT_ESCALATED"
            reason = (
                f"Doctor request has been PENDING for 24 hours with no response from clinic. "
                f"Orchestrator has automatically flagged this case as ESCALATED. "
                f"Caregiver has been notified on the dashboard to perform manual clinic outreach."
            )
            card = ReasoningCard(
                case_id=case.id,
                agent_step="doctor_auth",
                decision="escalated",
                reason=reason,
                timestamp=f"{simulated_today} 08:30:00"
            )
            db.add(card)
            logger.info(f"Doctor Auth: Case {case.id} timed out and escalated for {case.patient.name}")
            db.commit()

# 4. PATIENT NOTIFIER AGENT
def run_patient_notifier_agent(db: Session, simulated_today: str):
    """
    Sends WhatsApp message via Twilio client using Gemini generated tone-adjusted language.
    Applies to cases in PHARMACY_APPROVED, DOCTOR_APPROVED, or INSURANCE_DENIED.
    """
    logger.info("Running Patient Notifier Agent...")
    cases = db.query(Case).filter(
        Case.current_state.in_(["PHARMACY_APPROVED", "DOCTOR_APPROVED", "INSURANCE_DENIED"])
    ).all()

    for case in cases:
        patient = case.patient
        rx = case.prescription
        
        # Determine pharmacy name or fallback
        pharmacy_name = "CVS Pharmacy"
        
        # Generate the message text
        msg_body = generate_patient_message(
            patient_name=patient.name,
            medicine_name=rx.medicine_name,
            condition=patient.condition,
            pharmacy_name=pharmacy_name,
            literacy_level=patient.literacy_level,
            state=case.current_state
        )
        
        # Dispatch via Twilio WhatsApp Sandbox
        sent = send_whatsapp_message(patient.phone_number, msg_body)
        
        # Update case state
        case.current_state = "AWAITING_PATIENT_RESPONSE"
        
        # Log reasoning card
        reason = (
            f"Generated personalized, tone-optimized message matching patient's "
            f"literacy level ({patient.literacy_level.upper()}). "
            f"Dispatched message via Twilio WhatsApp Sandbox to {patient.phone_number}. "
            f"Message: \"{msg_body}\""
        )
        card = ReasoningCard(
            case_id=case.id,
            agent_step="patient_notifier",
            decision="notified",
            reason=reason,
            timestamp=f"{simulated_today} 14:00:00"
        )
        db.add(card)
        logger.info(f"Patient Notifier: Notified patient {patient.name} for Case {case.id}")
        db.commit()

# 5. PIPELINE ORCHESTRATOR
def run_orchestrator_pipeline(db: Session):
    """
    Runs all 4 agents in sequential order for the active simulated day.
    """
    simulated_today = get_simulated_date(db)
    logger.info(f"--- STARTING REFILL ORCHESTRATION PIPELINE FOR DATE: {simulated_today} ---")
    
    # 1. Predict refill misses
    run_refill_predictor_agent(db, simulated_today)
    
    # 2. Check pharmacy for missed cases
    run_pharmacy_outreach_agent(db, simulated_today)
    
    # 3. Request doctor authorization if needed
    run_doctor_authorization_agent(db, simulated_today)
    
    # 4. Notify patient once pharmacy/doctor steps resolve
    run_patient_notifier_agent(db, simulated_today)
    
    logger.info(f"--- COMPLETED REFILL ORCHESTRATION PIPELINE ---")


# MOCK REST OUTCOMES BASED ON DESIGNATED DEMO SCENARIOS
def mock_insurance_check(patient_name: str) -> bool:
    """
    Simulated insurance backend.
    Returns False (failed) specifically for David Chen to demonstrate insurance failure.
    """
    if "David Chen" in patient_name:
        return False
    return True

def mock_pharmacy_refill_check(patient_name: str, medicine_name: str) -> dict:
    """
    Simulated pharmacy inventory / refill history API.
    Returns needs approval for Maria Lopez and Betty Davis.
    """
    if "Maria Lopez" in patient_name or "Betty Davis" in patient_name:
        return {"pre_approved": False, "reason": "0 refills remaining on prescription"}
    return {"pre_approved": True, "message": "Pre-approved, active renewals found"}

def mock_doctor_auth_request(patient_name: str, medicine_name: str) -> dict:
    """
    Simulated EHR Doctor Approval endpoint.
    Approves instantly for Maria Lopez.
    Times out/returns pending for Betty Davis.
    """
    if "Maria Lopez" in patient_name:
        return {"approved": True, "auth_code": "AUTH-99281"}
    # Returns False (meaning pending/needs manual follow up) for Betty Davis
    return {"approved": False, "reason": "Doctor review required"}
