import os
import json
import logging
from datetime import datetime, timedelta
import google.generativeai as genai

logger = logging.getLogger(__name__)

# Initialize the Gemini API if key is available
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
use_gemini = False

if GEMINI_API_KEY:
    try:
        genai.configure(api_key=GEMINI_API_KEY)
        use_gemini = True
        logger.info("Gemini API initialized successfully.")
    except Exception as e:
        logger.error(f"Error configuring Gemini API: {e}. Falling back to rule-based generation.")

def generate_patient_message(
    patient_name: str,
    medicine_name: str,
    condition: str,
    pharmacy_name: str,
    literacy_level: str,
    state: str
) -> str:
    """
    Generates a personalized, warm, and simple message to the patient using Gemini API,
    falling back to a clean rule-based template engine if the API key is not present or fails.
    """
    if not use_gemini:
        return get_fallback_message(patient_name, medicine_name, condition, pharmacy_name, literacy_level, state)

    # State descriptions for prompt matching
    state_context = ""
    if state in ("PHARMACY_APPROVED", "DOCTOR_APPROVED"):
        state_context = f"The pharmacy/doctor has approved the refill. We need the patient to say YES to confirm or NO to cancel."
    elif state == "INSURANCE_DENIED":
        state_context = f"The insurance check was denied. We must explain this calmly without using scary terms, letting them know we are working on it, and asking them to reply YES if they want us to look into it or NO if they want to wait."
    elif state == "DOCTOR_TIMEOUT_ESCALATED":
        state_context = f"The doctor is taking too long to approve. Tell the patient we are still trying to contact their doctor for their medicine and we will message them again soon."
    else:
        state_context = f"We are checking on their medicine. Ask them to confirm if they need a refill soon."

    system_instruction = (
        "You are an empathetic, clear, and reassuring virtual health assistant named 'NeverMissed'. "
        "Your task is to write a message to an elderly or low-literacy patient regarding their medicine. "
        "You must strictly adhere to the following rules:\n"
        "1. Warm, calm, and reassuring tone. Make the patient feel cared for, never pressured or alarmed.\n"
        "2. One idea per message. Keep it under 3 lines maximum.\n"
        "3. Short sentences and everyday words. NEVER use medical jargon or administrative abbreviations. Do NOT say 'Rx', 'auth', 'co-pay', 'physician approval pending', or 'insurance claim denied'.\n"
        "   - Instead of 'Rx' or 'refill', say 'your medicine'.\n"
        "   - Instead of 'physician approved', say 'your doctor is all set'.\n"
        "   - Instead of 'insurance denied', say 'your insurance is having a small issue'.\n"
        "4. Include the patient's name to make it personal.\n"
        "5. Clearly state what to do next at the end of the message: 'Reply YES to get it. Reply NO if you do not need it.'\n"
        "6. Do not use emojis at all, or use at most ONE very clear emoji (like a heart ❤️ or a smiley face 😊).\n"
        "7. Tailor the message to their literacy level. "
        f"The patient's literacy level is: {literacy_level}."
    )

    prompt = (
        f"Patient details:\n"
        f"- Name: {patient_name}\n"
        f"- Medicine: {medicine_name}\n"
        f"- Condition: {condition}\n"
        f"- Pharmacy: {pharmacy_name}\n"
        f"- Current context: {state_context}\n\n"
        "Generate ONLY the message body to be sent via WhatsApp. No explanations, no subject line, no extra text."
    )

    try:
        model = genai.GenerativeModel(
            model_name="gemini-2.5-flash",
            system_instruction=system_instruction
        )
        response = model.generate_content(prompt)
        text = response.text.strip()
        if text:
            # Strip quotes if the model wrapped the response in quotes
            if text.startswith('"') and text.endswith('"'):
                text = text[1:-1].strip()
            return text
    except Exception as e:
        logger.error(f"Error generating message with Gemini: {e}. Falling back to rule-based.")
        
    return get_fallback_message(patient_name, medicine_name, condition, pharmacy_name, literacy_level, state)

def get_fallback_message(patient_name: str, medicine_name: str, condition: str, pharmacy_name: str, literacy_level: str, state: str) -> str:
    """
    Rule-based backup that meets all the UX and tone guidelines for the presentation demo.
    """
    first_name = patient_name.split()[0] if patient_name else "there"
    
    if state in ("PHARMACY_APPROVED", "DOCTOR_APPROVED"):
        if literacy_level == "low":
            return f"Hi {first_name}, it's time for your {medicine_name}. All set at {pharmacy_name}. Reply YES to get it, or reply NO if you don't need it. ❤️"
        elif literacy_level == "medium":
            return f"Hi {patient_name}, it's time for your {medicine_name}. We checked with the pharmacy and it is all ready for you. Reply YES and we will get it ready, or reply NO if you do not need it yet. ❤️"
        else:
            return f"Hi {patient_name}, it is time to refill your {medicine_name} for your {condition}. We have confirmed with {pharmacy_name} that it is ready for renewal. Reply YES and we will handle the rest, or reply NO if you don't need it yet."
            
    elif state == "INSURANCE_DENIED":
        if literacy_level == "low":
            return f"Hi {first_name}, we are checking on your {medicine_name}. Your insurance is having a small issue. Reply YES if you want us to help fix this. ❤️"
        elif literacy_level == "medium":
            return f"Hi {patient_name}, we tried to get your {medicine_name} ready, but your insurance is having a small issue. We are working to fix it. Reply YES if you want us to help, or NO if you want to wait. ❤️"
        else:
            return f"Hi {patient_name}, we wanted to get your {medicine_name} ready, but we found a small issue with your insurance coverage. We are currently working on resolving this. Reply YES if you want us to keep working on it, or NO to cancel."
            
    elif state == "DOCTOR_TIMEOUT_ESCALATED":
        if literacy_level == "low":
            return f"Hi {first_name}, we are waiting for your doctor to approve your {medicine_name}. We will text you again soon. 😊"
        else:
            return f"Hi {patient_name}, we are still waiting for your doctor's office to approve your {medicine_name}. We will follow up with them and let you know when it is ready."
            
    else:
        return f"Hi {first_name}, we are checking on your {medicine_name}. Reply YES if you need it refilled soon, or NO if you have plenty left."

def ai_predict_refill_due(
    medicine_name: str,
    days_supply: int,
    last_refill_date: str,
    simulated_today: str
) -> dict:
    """
    Refill Predictor Agent: Uses the Gemini API to analyze the cycle depletion date based on medicine name
    and supply days, checking if simulated_today is at least 2 days past exhaustion.
    """
    # Parse dates locally for fallback logic
    last_date = datetime.strptime(last_refill_date, "%Y-%m-%d").date()
    exhaustion_date = last_date + timedelta(days=days_supply)
    today = datetime.strptime(simulated_today, "%Y-%m-%d").date()
    buffer_date = exhaustion_date + timedelta(days=2)
    is_due_fallback = today >= buffer_date

    due_date_str = exhaustion_date.strftime("%Y-%m-%d")
    fallback_reason = (
        f"Exhaustion cycle of {days_supply} days ended on {due_date_str}. "
        f"Today ({simulated_today}) is { (today - exhaustion_date).days } days past exhaustion. "
        f"Refill is due and flagged as missed." if is_due_fallback else 
        f"Exhaustion cycle ends on {due_date_str}. Today is {simulated_today}. Refill is not due yet."
    )

    if not use_gemini:
        return {
            "is_due_or_missed": is_due_fallback,
            "reason": f"Rule-based Refill Predictor: {fallback_reason}"
        }

    system_instruction = (
        "You are the Refill Predictor Agent, a clinical scheduling algorithm. "
        "Your task is to calculate if a patient's medicine is overdue for a refill. "
        "Strictly calculate as follows:\n"
        "1. Exhaustion Date: last_refill_date + days_supply.\n"
        "2. Overdue Trigger: If today's simulated date is >= (Exhaustion Date + 2 days), the refill is overdue/missed. "
        "For example, if exhaustion date is 2026-07-05, it is overdue starting 2026-07-07.\n"
        "3. You must respond ONLY with a raw JSON object containing exactly two keys:\n"
        "   - 'is_due_or_missed' (boolean)\n"
        "   - 'reason' (string explanation, detail your math and calculation, referencing specific dates).\n"
        "Do not include any Markdown blocks, backticks, or comments."
    )

    prompt = (
        f"Prescription data:\n"
        f"- Medicine: {medicine_name}\n"
        f"- Days Supply: {days_supply}\n"
        f"- Last Refill Date: {last_refill_date}\n"
        f"- Today's Simulated Date: {simulated_today}\n"
    )

    try:
        model = genai.GenerativeModel(
            model_name="gemini-2.5-flash",
            system_instruction=system_instruction
        )
        response = model.generate_content(prompt)
        text = response.text.strip()
        
        # Strip code block decorators if the model outputs them
        if text.startswith("```json"):
            text = text[7:]
        if text.endswith("```"):
            text = text[:-3]
        text = text.strip()

        data = json.loads(text)
        return {
            "is_due_or_missed": bool(data.get("is_due_or_missed")),
            "reason": f"AI Refill Predictor: {data.get('reason')}"
        }
    except Exception as e:
        logger.error(f"Error in Gemini Refill Predictor: {e}. Falling back to calculations.")
        return {
            "is_due_or_missed": is_due_fallback,
            "reason": f"AI Refill Predictor Fallback: {fallback_reason}"
        }
