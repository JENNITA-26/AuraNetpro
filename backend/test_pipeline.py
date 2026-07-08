import os
import sys

# Add the parent folder to the system path so we can import the app
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from backend.app.database import engine, SessionLocal
from backend.app.models import Base, Patient, Prescription, Case, ReasoningCard, SystemConfig
from backend.app.main import seed_database
from backend.app.agents.orchestrator import (
    run_refill_predictor_agent,
    run_pharmacy_outreach_agent,
    run_doctor_authorization_agent,
    run_patient_notifier_agent,
    get_simulated_date
)

def run_tests():
    # Force UTF-8 stdout for Windows consoles to support printing emojis
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except Exception:
        pass
    print("==================================================")
    print("STARTING NEVERMISSED BACKEND AGENT PIPELINE TESTS")
    print("==================================================")

    # Drop all tables first for a clean state and recreate them
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)

    db = SessionLocal()
    try:
        # Seed the database
        seed_database(db)

        # Check seed patients
        patients = db.query(Patient).all()
        print(f"[*] Found {len(patients)} seeded patients in DB.")
        for p in patients:
            print(f"    - Patient: {p.name} (Literacy: {p.literacy_level}, Condition: {p.condition})")

        simulated_today = get_simulated_date(db)
        print(f"[*] Simulated Current Date: {simulated_today}")

        # 1. Run Refill Predictor
        print("\n[1] Running Refill Predictor Agent...")
        run_refill_predictor_agent(db, simulated_today)
        cases = db.query(Case).all()
        print(f"[*] Predictor completed. Created {len(cases)} cases.")
        
        # Verify specific case creation
        suresh = db.query(Patient).filter(Patient.name == "Suresh Kumar").first()
        suresh_case = db.query(Case).filter(Case.patient_id == suresh.id).first()
        assert suresh_case is not None, "Error: Suresh Kumar's missed refill should have triggered a Case."
        assert suresh_case.current_state == "PREDICTED_MISSED", "Error: Suresh's case should start in PREDICTED_MISSED."
        print("[OK] Refill Predictor test passed (Suresh Kumar flagged).")

        # 2. Run Pharmacy Outreach
        print("\n[2] Running Pharmacy Outreach Agent...")
        run_pharmacy_outreach_agent(db, simulated_today)
        
        db.refresh(suresh_case)
        print(f"[*] Suresh Kumar case state after pharmacy: {suresh_case.current_state}")
        # Suresh should be pre-approved
        assert suresh_case.current_state == "PHARMACY_APPROVED", "Error: Suresh's refill should be pre-approved by pharmacy."
        print("[OK] Pharmacy Outreach pre-approval test passed.")

        # Maria Lopez should need doctor auth
        maria = db.query(Patient).filter(Patient.name == "Maria Lopez").first()
        maria_case = db.query(Case).filter(Case.patient_id == maria.id).first()
        assert maria_case.current_state == "PHARMACY_REJECTED_NEEDS_AUTH", "Error: Maria's case should transition to NEEDS_AUTH."
        print("[OK] Pharmacy Outreach authorization rejection test passed.")

        # 3. Run Doctor Auth
        print("\n[3] Running Doctor Authorization Agent...")
        run_doctor_authorization_agent(db, simulated_today)
        
        db.refresh(maria_case)
        print(f"[*] Maria Lopez case state after doctor auth request: {maria_case.current_state}")
        assert maria_case.current_state == "DOCTOR_APPROVED", "Error: Maria's doctor should approve request instantly."
        
        betty = db.query(Patient).filter(Patient.name == "Betty Davis").first()
        betty_case = db.query(Case).filter(Case.patient_id == betty.id).first()
        assert betty_case.current_state == "DOCTOR_AUTH_PENDING", "Error: Betty's doctor request should be pending."
        print("[OK] Doctor Authorization logic test passed.")

        # 4. Run Patient Notifier
        print("\n[4] Running Patient Notifier Agent...")
        run_patient_notifier_agent(db, simulated_today)
        
        db.refresh(suresh_case)
        db.refresh(maria_case)
        print(f"[*] Suresh case state after notifier: {suresh_case.current_state}")
        assert suresh_case.current_state == "AWAITING_PATIENT_RESPONSE", "Error: Suresh should be waiting for reply."
        assert maria_case.current_state == "AWAITING_PATIENT_RESPONSE", "Error: Maria should be waiting for reply."
        
        # Check generated message body
        suresh_card = db.query(ReasoningCard).filter(
            ReasoningCard.case_id == suresh_case.id, 
            ReasoningCard.agent_step == "patient_notifier"
        ).first()
        print(f"[*] Suresh Generated Msg: {suresh_card.reason}")
        assert "Suresh" in suresh_card.reason, "Error: Message must use patient's name."
        assert "YES" in suresh_card.reason, "Error: Message must provide next instructions."
        print("[OK] Patient Notifier text generation test passed.")

        print("\n==================================================")
        print("ALL BACKEND PIPELINE TESTS COMPLETED SUCCESSFULLY!")
        print("==================================================")
        
    except Exception as e:
        print(f"\n[FAIL] TEST FAILURE: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
    finally:
        db.close()

if __name__ == "__main__":
    run_tests()
