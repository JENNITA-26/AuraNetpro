import os
import logging
from twilio.rest import Client

logger = logging.getLogger(__name__)

# Load Twilio credentials from environment variables
TWILIO_ACCOUNT_SID = os.getenv("TWILIO_ACCOUNT_SID")
TWILIO_AUTH_TOKEN = os.getenv("TWILIO_AUTH_TOKEN")
TWILIO_WHATSAPP_NUMBER = os.getenv("TWILIO_WHATSAPP_NUMBER", "whatsapp:+14155238886") # Default Twilio Sandbox number

def send_whatsapp_message(to_number: str, message_body: str) -> bool:
    """
    Sends a WhatsApp message via Twilio Sandbox.
    If Twilio credentials are missing or fail, it runs in a simulated dry-run mode.
    """
    # Clean up phone number format if it's not already prefixed
    target_number = to_number
    if not target_number.startswith("whatsapp:"):
        # If it doesn't start with +, add + for Twilio compatibility
        if not target_number.startswith("+"):
            target_number = "+" + target_number
        target_number = f"whatsapp:{target_number}"

    # Dry-run check
    if not TWILIO_ACCOUNT_SID or not TWILIO_AUTH_TOKEN:
        logger.warning("--------------------------------------------------")
        logger.warning("TWILIO DRY-RUN MODE: Credentials not set in environment.")
        logger.warning(f"TO: {target_number}")
        logger.warning(f"BODY: {message_body}")
        logger.warning("--------------------------------------------------")
        return True

    try:
        client = Client(TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN)
        message = client.messages.create(
            body=message_body,
            from_=TWILIO_WHATSAPP_NUMBER,
            to=target_number
        )
        logger.info(f"WhatsApp message sent successfully via Twilio. SID: {message.sid}")
        return True
    except Exception as e:
        logger.error(f"Failed to send WhatsApp message via Twilio: {e}")
        # Return True anyway for demo robustness, but log the error
        return False
