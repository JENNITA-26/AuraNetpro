# NeverMissed — Autonomous Medication Refill Agent System

**"The agent that remembers your medicine so a missed pill never becomes an ER visit."**

**NeverMissed** is an autonomous multi-agent pipeline designed for chronic-illness patients (diabetes, hypertension, post-transplant) who face administrative hurdles refilling their critical prescriptions. It tracks renewal schedules, checks pharmacy inventory, requests doctor authorization automatically, and messages patients with clear, low-literacy, jargon-free messages requiring only a simple tap (YES/NO) to fulfill.

---

## Technical Architecture

```
                                            [ Gemini API ]
                                                  │ (Tone Optimizer)
                                                  ▼
[ Refill Predictor ] ──► [ Pharmacy Outreach ] ──► [ Patient Notifier ] ──► [ Patient WhatsApp ]
                                │                 (Twilio Webhook)              │
                                ├─► (Needs Auth)                                 ▼
                                ▼                                         [ Human YES / NO ]
                       [ Doctor Auth Agent ]                                     │
                                │ (EHR API)                                      ▼
                                └────────────────────────────────────────► [ CVS Fulfillment ]
```

---

## Mocked vs. Real Integrations

In this prototype:
1. **Gemini API (Real)**: Used to draft contextual, warm, and low-literacy message templates on-the-fly based on the patient's demographics, medication details, and current case state. If no API key is provided, a rule-based fallback template engine is used.
2. **Twilio WhatsApp Sandbox (Real)**: Dispatches real-time outbound messages to registered WhatsApp numbers and receives replies via incoming webhooks. If Twilio keys are not set, it runs in dry-run logging mode.
3. **Pharmacy API (Simulated)**: Simulates inventory check and pre-authorization.
   - *Production integration path*: Integrate with **Surescripts RxHub** or **NCPDP SCRIPT Standard** portals to query real-time pharmacy benefit networks.
4. **Doctor/EHR API (Simulated)**: Simulates submitting electronic renewal requests.
   - *Production integration path*: Connect via **HL7 FHIR API (MedicationRequest resources)** to major EHR providers like Epic (App Orchard), Cerner, or Athenahealth.
5. **Insurance Benefit Check (Simulated)**: Simulates Real-Time Benefit Check (RTBC) checks.
   - *Production integration path*: Implement **HIPAA 270/271 Real-Time Eligibility** transactions or integrate with RTBC brokers like CoverMyMeds.

---

## Setup & Running the Prototype

### Prerequisites
- [Node.js](https://nodejs.org/) (v18+)
- [Python](https://www.python.org/) (v3.10+)
- `uv` package manager (optional, but highly recommended for fast setup)

### 1. Backend Setup & Start
Navigate to the root directory and activate the virtual environment:
```bash
# Set up virtual environment and install packages
uv venv --python 3.12
.venv\Scripts\activate      # On Windows
source .venv/bin/activate    # On macOS/Linux

# Install requirements
uv pip install -r backend/requirements.txt

# Start the FastAPI Server
uv run uvicorn backend.app.main:app --reload --port 8000
```
The backend API documentation will be available at `http://localhost:8000/docs`.

### 2. Frontend Setup & Start
In a new terminal window:
```bash
cd frontend
npm install
npm run dev
```
Open your browser to `http://localhost:5173`.

### 3. Twilio Sandbox Webhook Setup (Optional for Live WhatsApp Demo)
1. Run ngrok to expose your backend port:
   ```bash
   ngrok http 8000
   ```
2. Copy your forwarding HTTPS address (e.g. `https://xxxx.ngrok-free.app`).
3. Set your Twilio WhatsApp Sandbox webhook URL to:
   `https://xxxx.ngrok-free.app/webhook/patient-reply` (using HTTP POST).
4. Send `join <sandbox-word>` to your Twilio Sandbox number, then click "Simulate Next Day" on the dashboard!

---

## Core Demo Scenarios Covered

Seeded database records cover several distinct medical and administrative paths:
1. **Suresh Kumar** (Diabetes, Low Literacy): Standard flow. Predictor flags missed refill -> CVS pre-approves -> Notifier generates simple, warm WhatsApp message -> Patient replies YES -> CVS fills the prescription.
2. **Maria Lopez** (Hypertension, Medium Literacy): Rejection path. CVS says no refills left -> Doctor requested -> Doctor approves instantly -> Notifier sends message -> Awaiting reply.
3. **James Smith** (Heart Condition, High Literacy): Patient cancellation. CVS pre-approves -> Patient is notified -> Patient replies NO -> Case cancels cleanly without pestering.
4. **Betty Davis** (Osteoporosis, Low Literacy): Clinic delay/Timeout. CVS says needs auth -> Doctor requested -> Doctor doesn't respond -> System automatically transitions to **DOCTOR_TIMEOUT_ESCALATED** on "Simulate Next Day", letting the caregiver intervene.
5. **David Chen** (Asthma, Medium Literacy): Insurance Denial. Insurance eligibility fails -> System notifies David with a supportive, clear message explaining the coverage issue without using scary jargon.
6. **Elena Rostova** (Diabetes, High Literacy): Patient is currently on track. No cases are triggered.
