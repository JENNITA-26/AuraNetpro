import React, { useState, useEffect } from 'react';
import {
  Activity,
  Calendar,
  CheckCircle,
  AlertTriangle,
  Clock,
  User,
  Phone,
  ShieldAlert,
  Send,
  RefreshCw,
  FileText,
  Check,
  X,
  AlertCircle,
  Play,
  Settings,
  ChevronRight,
  Sparkles,
  HelpCircle
} from 'lucide-react';

// API base URL is now managed in App state and localStorage

function App() {
  const [apiBase, setApiBase] = useState(() => {
    const saved = localStorage.getItem('NEVERMISSED_API_BASE');
    if (saved) return saved;
    return window.location.hostname === 'localhost' || window.location.hostname === '127.0.0.1'
      ? 'http://localhost:8000/api'
      : '/api';
  });
  const [patients, setPatients] = useState([]);
  const [cases, setCases] = useState([]);
  const [systemConfig, setSystemConfig] = useState({ key: 'simulated_today', value: '2026-07-08' });
  const [selectedPatientId, setSelectedPatientId] = useState(null);
  const [loading, setLoading] = useState(true);
  const [actionLoading, setActionLoading] = useState(false);
  const [showConfigInfo, setShowConfigInfo] = useState(false);
  const [showRegisterModal, setShowRegisterModal] = useState(false);
  const [newPatient, setNewPatient] = useState({
    name: '',
    age: '',
    phone_number: '',
    condition: '',
    literacy_level: 'medium',
    medicine_name: '',
    days_supply: 30,
    last_refill_date: '2026-07-08',
    cadence_days: 30,
    tablet_level: 30,
    tablets_per_day: 1
  });

  // Poll database state every 1.5 seconds for live simulation updates
  useEffect(() => {
    fetchData();
    const interval = setInterval(fetchData, 1500);
    return () => clearInterval(interval);
  }, []);

  // Auto-select first patient if none selected
  useEffect(() => {
    if (patients.length > 0 && selectedPatientId === null) {
      setSelectedPatientId(patients[0].id);
    }
  }, [patients, selectedPatientId]);

  const fetchData = async () => {
    try {
      const patientsRes = await fetch(`${apiBase}/patients`);
      const patientsData = await patientsRes.json();
      setPatients(patientsData);

      const casesRes = await fetch(`${apiBase}/cases`);
      const casesData = await casesRes.json();
      setCases(casesData);

      const configRes = await fetch(`${apiBase}/config`);
      const configData = await configRes.json();
      setSystemConfig(configData);

      setLoading(false);
    } catch (error) {
      console.error('Error fetching data:', error);
    }
  };

  const handleNextDay = async () => {
    setActionLoading(true);
    try {
      const res = await fetch(`${apiBase}/simulate/next-day`, { method: 'POST' });
      const data = await res.json();
      if (data.success) {
        await fetchData();
      }
    } catch (err) {
      console.error('Error simulating next day:', err);
    } finally {
      setActionLoading(false);
    }
  };

  const handlePatientReply = async (caseId, reply) => {
    setActionLoading(true);
    try {
      const res = await fetch(`${apiBase}/simulate/patient-reply`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ case_id: caseId, reply })
      });
      await res.json();
      await fetchData();
    } catch (err) {
      console.error('Error simulating patient reply:', err);
    } finally {
      setActionLoading(false);
    }
  };

  const handleDoctorApprove = async (caseId) => {
    setActionLoading(true);
    try {
      const res = await fetch(`${apiBase}/simulate/doctor-approve/${caseId}`, { method: 'POST' });
      await res.json();
      await fetchData();
    } catch (err) {
      console.error('Error simulating doctor approval:', err);
    } finally {
      setActionLoading(false);
    }
  };

  const handleRegisterPatient = async (e) => {
    e.preventDefault();
    setActionLoading(true);
    try {
      const res = await fetch(`${apiBase}/patients`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          ...newPatient,
          age: parseInt(newPatient.age) || 0,
          days_supply: parseInt(newPatient.days_supply) || 30,
          cadence_days: parseInt(newPatient.cadence_days) || 30,
          tablet_level: parseInt(newPatient.tablet_level) || 30,
          tablets_per_day: parseInt(newPatient.tablets_per_day) || 1
        })
      });
      if (res.ok) {
        const createdPatient = await res.json();
        setShowRegisterModal(false);
        setNewPatient({
          name: '',
          age: '',
          phone_number: '',
          condition: '',
          literacy_level: 'medium',
          medicine_name: '',
          days_supply: 30,
          last_refill_date: systemConfig.value,
          cadence_days: 30,
          tablet_level: 30,
          tablets_per_day: 1
        });
        await fetchData();
        setSelectedPatientId(createdPatient.id);
      } else {
        const errorText = await res.text();
        console.error('Failed to register patient:', errorText);
      }
    } catch (err) {
      console.error('Error registering patient:', err);
    } finally {
      setActionLoading(false);
    }
  };

  // Find currently selected patient details
  const selectedPatient = patients.find(p => p.id === selectedPatientId);
  
  // Find cases for the selected patient (active first)
  const patientCases = cases.filter(c => c.patient_id === selectedPatientId);
  const activeCase = patientCases.find(c => !['CONFIRMED', 'CANCELLED_BY_PATIENT'].includes(c.current_state)) || patientCases[0];

  // Helper to determine patient status based on their prescriptions
  const getPatientStatus = (patient) => {
    const rx = patient.prescriptions[0];
    if (!rx) return { label: 'No Rx', color: 'text-gray-400 bg-gray-900 border-gray-800', icon: HelpCircle };
    
    // Check if there is an active case in a warning/missed state
    const pCases = cases.filter(c => c.patient_id === patient.id);
    const pActiveCase = pCases.find(c => !['CONFIRMED', 'CANCELLED_BY_PATIENT'].includes(c.current_state));

    if (pActiveCase) {
      if (pActiveCase.current_state === 'INSURANCE_DENIED') {
        return { label: 'Insurance Issue', color: 'text-rose-400 bg-rose-950/40 border-rose-900/50', icon: ShieldAlert };
      }
      if (pActiveCase.current_state === 'DOCTOR_TIMEOUT_ESCALATED') {
        return { label: 'Escalated', color: 'text-purple-400 bg-purple-950/40 border-purple-900/50', icon: AlertTriangle };
      }
      if (pActiveCase.current_state === 'AWAITING_PATIENT_RESPONSE') {
        return { label: 'Awaiting Msg', color: 'text-sky-400 bg-sky-950/40 border-sky-900/50', icon: Send };
      }
      return { label: 'Outreach Active', color: 'text-amber-400 bg-amber-950/40 border-amber-900/50', icon: RefreshCw };
    }

    // Determine by date logic if no active case
    const today = new Date(systemConfig.value);
    const expectedRefill = new Date(rx.last_refill_date);
    expectedRefill.setDate(expectedRefill.getDate() + rx.days_supply);

    const diffTime = expectedRefill - today;
    const diffDays = Math.ceil(diffTime / (1000 * 60 * 60 * 24));

    if (diffDays < 0) {
      return { label: `Missed (${Math.abs(diffDays)}d)`, color: 'text-red-400 bg-red-950/40 border-red-900/50', icon: AlertCircle };
    } else if (diffDays <= 5) {
      return { label: `Due in ${diffDays}d`, color: 'text-yellow-400 bg-yellow-950/40 border-yellow-900/50', icon: Clock };
    } else {
      return { label: 'On Track', color: 'text-emerald-400 bg-emerald-950/40 border-emerald-900/50', icon: CheckCircle };
    }
  };

  const getTimelineStepStatus = (stepName, caseState) => {
    // Return: 'completed' | 'active' | 'pending' | 'failed' | 'skipped' | 'cancelled'
    switch (stepName) {
      case 'agent_auto':
        if (caseState === 'PREDICTED_MISSED') return 'active';
        if (caseState === 'INSURANCE_DENIED') return 'failed';
        if (['PHARMACY_APPROVED', 'PHARMACY_REJECTED_NEEDS_AUTH', 'DOCTOR_AUTH_PENDING', 'DOCTOR_APPROVED', 'DOCTOR_TIMEOUT_ESCALATED', 'AWAITING_PATIENT_RESPONSE', 'CONFIRMED', 'CANCELLED_BY_PATIENT'].includes(caseState)) {
          return 'completed';
        }
        return 'pending';

      case 'doctor_auth':
        if (['PHARMACY_REJECTED_NEEDS_AUTH', 'DOCTOR_AUTH_PENDING'].includes(caseState)) return 'active';
        if (caseState === 'DOCTOR_TIMEOUT_ESCALATED') return 'failed';
        if (['PHARMACY_APPROVED', 'INSURANCE_DENIED'].includes(caseState)) return 'skipped';
        if (['DOCTOR_APPROVED', 'AWAITING_PATIENT_RESPONSE', 'CONFIRMED', 'CANCELLED_BY_PATIENT'].includes(caseState)) {
          return 'completed';
        }
        return 'pending';

      case 'agent_human_cycle':
        if (caseState === 'AWAITING_PATIENT_RESPONSE') return 'active';
        if (caseState === 'CONFIRMED') return 'completed';
        if (caseState === 'CANCELLED_BY_PATIENT') return 'cancelled';
        return 'pending';

      default:
        return 'pending';
    }
  };

  const getStepChip = (step) => {
    switch (step) {
      case 'refill_predictor':
        return { label: 'Predictor Agent', bg: 'bg-indigo-950 text-indigo-300 border-indigo-900/50' };
      case 'pharmacy_outreach':
        return { label: 'Pharmacy Outreach', bg: 'bg-emerald-950 text-emerald-300 border-emerald-900/50' };
      case 'doctor_auth':
        return { label: 'Doctor Auth Agent', bg: 'bg-purple-950 text-purple-300 border-purple-900/50' };
      case 'patient_notifier':
        return { label: 'Patient Notifier', bg: 'bg-sky-950 text-sky-300 border-sky-900/50' };
      case 'patient_reply':
        return { label: 'Patient Reply', bg: 'bg-amber-950 text-amber-300 border-amber-900/50' };
      default:
        return { label: 'System Agent', bg: 'bg-slate-800 text-slate-300 border-slate-700' };
    }
  };

  return (
    <div className="min-h-screen bg-[#0b0f19] text-gray-100 flex flex-col antialiased">
      {/* HEADER */}
      <header className="bg-slate-900/60 border-b border-slate-800/80 px-6 py-4 backdrop-blur-md sticky top-0 z-10 flex flex-wrap items-center justify-between gap-4">
        <div className="flex items-center gap-3">
          <div className="p-2.5 bg-blue-600/10 rounded-xl border border-blue-500/20 text-blue-400">
            <Activity className="h-6 w-6" />
          </div>
          <div>
            <h1 className="text-xl font-bold tracking-tight text-white flex items-center gap-2">
              NeverMissed <span className="text-xs font-normal px-2.5 py-0.5 rounded-full bg-blue-500/10 text-blue-400 border border-blue-500/20">Refill Agent Core v1.0</span>
            </h1>
            <p className="text-xs text-gray-400 font-medium">The agent that remembers your medicine so a missed pill never becomes an ER visit</p>
          </div>
        </div>

        <div className="flex items-center gap-3">
          {/* SIMULATED CLOCK DISPLAY */}
          <div className="bg-slate-950 px-4 py-2 rounded-xl border border-slate-800 flex items-center gap-3">
            <Calendar className="h-4 w-4 text-orange-400" />
            <div className="text-left">
              <div className="text-[10px] text-gray-500 font-bold uppercase tracking-wider">Simulated Date</div>
              <div className="text-sm font-semibold text-gray-200">{systemConfig.value}</div>
            </div>
          </div>

          {/* SIMULATE NEXT DAY BUTTON */}
          <button
            onClick={handleNextDay}
            disabled={actionLoading}
            className="flex items-center gap-2 px-5 py-2.5 rounded-xl font-semibold bg-gradient-to-r from-orange-500 to-amber-500 text-white hover:from-orange-600 hover:to-amber-600 hover:shadow-lg hover:shadow-orange-500/10 border border-orange-400/20 transition-all duration-200 disabled:opacity-50 text-sm active:scale-95 cursor-pointer"
          >
            {actionLoading ? (
              <RefreshCw className="h-4 w-4 animate-spin" />
            ) : (
              <Play className="h-4 w-4 fill-white" />
            )}
            Simulate Next Day
          </button>

          <button
            onClick={() => setShowConfigInfo(!showConfigInfo)}
            className="p-2.5 bg-slate-800 hover:bg-slate-700 text-gray-400 hover:text-white rounded-xl border border-slate-700/60 transition-colors cursor-pointer"
            title="Setup Info"
          >
            <Settings className="h-4 w-4" />
          </button>
        </div>
      </header>

      {/* WEBHOOK/NGROK DETAILS DRAWER */}
      {showConfigInfo && (
        <div className="bg-slate-900 border-b border-slate-800 p-6 slide-in-card space-y-4">
          <div>
            <h3 className="text-sm font-bold text-white mb-2 flex items-center gap-2">
              <Sparkles className="h-4 w-4 text-blue-400" /> Twilio & Webhook Configuration
            </h3>
            <p className="text-xs text-gray-400 leading-relaxed max-w-4xl">
              This prototype is configured to listen for patient replies on Twilio's WhatsApp Sandbox.
              To link your local environment to Twilio:
              <br />
              1. Run <code className="bg-slate-950 px-1 py-0.5 rounded text-rose-400 font-mono">ngrok http 8000</code> in your terminal.
              <br />
              2. Copy your unique ngrok HTTPS URL (e.g. <code className="text-blue-400 font-mono">https://xxxx.ngrok-free.app</code>).
              <br />
              3. Paste it into your <strong>Twilio Console Sandbox Settings</strong> under the "When a message comes in" Webhook field, adding the path: 
              <code className="bg-slate-950 px-1 py-0.5 rounded text-emerald-400 font-mono">/webhook/patient-reply</code> (HTTP POST).
              <br />
              4. Text your Twilio sandbox number from your phone to interact live! Or use the dashboard fallback controls below.
            </p>
          </div>
          
          <div className="pt-2 border-t border-slate-805 max-w-2xl">
            <h4 className="text-xs font-bold uppercase tracking-wider text-gray-300 mb-2">Backend Connection Settings</h4>
            <div className="flex gap-2 items-center">
              <input
                type="text"
                value={apiBase}
                onChange={(e) => {
                  setApiBase(e.target.value);
                  localStorage.setItem('NEVERMISSED_API_BASE', e.target.value);
                }}
                placeholder="http://localhost:8000/api"
                className="flex-1 bg-slate-950 border border-slate-800 text-white rounded-xl px-3.5 py-2 text-xs focus:outline-none focus:border-blue-500/50"
              />
              <button
                onClick={() => {
                  const defaultUrl = window.location.hostname === 'localhost' || window.location.hostname === '127.0.0.1'
                    ? 'http://localhost:8000/api'
                    : '/api';
                  setApiBase(defaultUrl);
                  localStorage.removeItem('NEVERMISSED_API_BASE');
                }}
                className="px-3.5 py-2 bg-slate-800 hover:bg-slate-700 text-gray-300 rounded-xl text-xs font-semibold cursor-pointer transition-colors"
              >
                Reset Default
              </button>
            </div>
            <p className="text-[10px] text-gray-500 mt-1.5 leading-relaxed">
              If running the backend locally, use <code>http://localhost:8000/api</code>. When deploying or using ngrok, enter the HTTPS forwarding URL (e.g., <code>https://xxxx.ngrok-free.app/api</code>) so this hosted frontend can talk to your backend.
            </p>
          </div>
        </div>
      )}

      {/* CORE WORKSPACE */}
      <div className="flex-1 flex overflow-hidden">
        
        {/* SIDEBAR: PATIENTS LIST */}
        <aside className="w-80 border-r border-slate-800 bg-slate-950/40 flex flex-col shrink-0">
          <div className="p-4 border-b border-slate-800 bg-slate-950/20 flex items-center justify-between">
            <h2 className="text-xs font-bold uppercase tracking-wider text-gray-400">Patients</h2>
            <button
              onClick={() => {
                setNewPatient(prev => ({ ...prev, last_refill_date: systemConfig.value }));
                setShowRegisterModal(true);
              }}
              className="text-xs font-bold px-2.5 py-1 rounded bg-blue-600 hover:bg-blue-700 text-white cursor-pointer transition-colors"
            >
              + Register
            </button>
          </div>
          <div className="flex-1 overflow-y-auto divide-y divide-slate-900/60 p-2 space-y-1">
            {patients.map(p => {
              const isSelected = p.id === selectedPatientId;
              const status = getPatientStatus(p);
              const StatusIcon = status.icon;
              return (
                <button
                  key={p.id}
                  onClick={() => setSelectedPatientId(p.id)}
                  className={`w-full text-left p-3.5 rounded-xl border transition-all duration-150 flex flex-col gap-2.5 cursor-pointer ${
                    isSelected
                      ? 'bg-slate-800/70 border-slate-700/80 shadow-md'
                      : 'bg-transparent border-transparent hover:bg-slate-900/40 hover:border-slate-800/60'
                  }`}
                >
                  <div className="flex items-start justify-between w-full">
                    <div className="flex items-center gap-2.5">
                      <div className={`p-1.5 rounded-lg ${isSelected ? 'bg-slate-700 text-blue-400' : 'bg-slate-900 text-gray-500'}`}>
                        <User className="h-4.5 w-4.5" />
                      </div>
                      <span className="font-semibold text-sm text-gray-100">{p.name}</span>
                    </div>
                    <span className="text-[11px] text-gray-400 font-bold">{p.age} y/o</span>
                  </div>

                  <div className="flex items-center justify-between w-full gap-2">
                    <span className="text-xs text-gray-400 font-medium truncate max-w-[90px]">{p.condition}</span>
                    {p.prescriptions[0] && (
                      <span className="text-[10px] text-orange-400/90 font-semibold shrink-0">
                        {p.prescriptions[0].tablet_level} tabs left
                      </span>
                    )}
                    <span className={`inline-flex items-center gap-1 text-[10px] font-bold px-2 py-0.5 rounded-full border ${status.color} shrink-0`}>
                      <StatusIcon className="h-3 w-3" />
                      {status.label}
                    </span>
                  </div>
                </button>
              );
            })}
          </div>
        </aside>

        {/* MAIN PANEL */}
        {selectedPatient ? (
          <main className="flex-1 flex flex-col md:flex-row overflow-hidden bg-[#0d1222]">
            
            {/* TIMELINE & PATIENT PROFILE */}
            <section className="flex-1 p-6 overflow-y-auto space-y-6 flex flex-col">
              
              {/* PATIENT INFO CARD */}
              <div className="bg-slate-900/40 border border-slate-800/60 p-5 rounded-2xl flex flex-wrap gap-6 items-center justify-between">
                <div className="flex items-center gap-4">
                  <div className="h-14 w-14 rounded-2xl bg-slate-800 flex items-center justify-center text-blue-400 font-bold text-xl border border-slate-700/40 shadow-inner">
                    {selectedPatient.name.charAt(0)}
                  </div>
                  <div>
                    <h3 className="text-lg font-bold text-white flex items-center gap-2">{selectedPatient.name}</h3>
                    <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-gray-400 font-medium mt-1">
                      <span className="flex items-center gap-1"><Phone className="h-3 w-3 text-slate-500" /> {selectedPatient.phone_number}</span>
                      <span>•</span>
                      <span>Condition: <strong className="text-gray-300 font-semibold">{selectedPatient.condition}</strong></span>
                      <span>•</span>
                      <span className="flex items-center gap-1.5">
                        Literacy: 
                        <span className={`px-1.5 py-0.5 rounded-md text-[10px] font-bold uppercase ${
                          selectedPatient.literacy_level === 'low' ? 'bg-rose-950/40 text-rose-300 border border-rose-900/40' :
                          selectedPatient.literacy_level === 'medium' ? 'bg-amber-950/40 text-amber-300 border border-amber-900/40' :
                          'bg-emerald-950/40 text-emerald-300 border border-emerald-900/40'
                        }`}>
                          {selectedPatient.literacy_level}
                        </span>
                      </span>
                    </div>
                  </div>
                </div>

                <div className="text-right text-xs bg-slate-950/40 border border-slate-800/40 px-4 py-3 rounded-xl flex flex-col gap-1">
                  {selectedPatient.prescriptions[0] && (
                    <>
                      <div className="text-gray-400">Prescription: <strong className="text-gray-200">{selectedPatient.prescriptions[0].medicine_name}</strong></div>
                      <div className="text-gray-500">Supply: {selectedPatient.prescriptions[0].days_supply} Days | Last Refill: {selectedPatient.prescriptions[0].last_refill_date}</div>
                      <div className="text-gray-400 mt-1 flex justify-end gap-3 font-semibold">
                        <span className="text-orange-400">Tablet Level: {selectedPatient.prescriptions[0].tablet_level} tabs</span>
                        <span className="text-blue-400">Daily Dose: {selectedPatient.prescriptions[0].tablets_per_day} tab(s)/day</span>
                      </div>
                    </>
                  )}
                </div>
              </div>

              {/* REFILL TIMELINE TRACKER */}
              <div className="bg-slate-900/40 border border-slate-800/60 p-5 rounded-2xl flex-1 flex flex-col min-h-[300px]">
                <h3 className="text-xs font-bold uppercase tracking-wider text-gray-400 mb-6 flex items-center gap-1.5">
                  <Activity className="h-4 w-4 text-blue-500" /> Refill Case Timeline
                </h3>

                {activeCase ? (
                  <div className="flex-1 flex flex-col justify-center">
                                     {/* HORIZONTAL CASE TIMELINE NODES */}
                    <div className="grid grid-cols-3 gap-4 relative">
                      
                      {/* CONNECTOR LINE */}
                      <div className="absolute top-5 left-[16%] right-[16%] h-0.5 bg-slate-800 -z-0" />

                      {/* STEP 1: AGENT AUTOMATION */}
                      {(() => {
                        const status = getTimelineStepStatus('agent_auto', activeCase.current_state);
                        return (
                          <div className="flex flex-col items-center text-center z-10">
                            <div className={`h-10 w-10 rounded-full flex items-center justify-center font-bold text-xs border ${
                              status === 'completed' ? 'bg-emerald-950 text-emerald-400 border-emerald-800' :
                              status === 'active' ? 'bg-blue-950 text-blue-400 border-blue-600 pulse-animation' :
                              status === 'failed' ? 'bg-rose-950 text-rose-400 border-rose-800' :
                              'bg-slate-900 text-gray-600 border-slate-850'
                            }`}>
                              {status === 'completed' ? <Check className="h-4 w-4" /> : status === 'failed' ? <X className="h-4 w-4" /> : '1'}
                            </div>
                            <span className="text-xs font-semibold mt-2.5 text-gray-200">Agent Automation</span>
                            <span className="text-[10px] text-gray-400 mt-1">Predictor & Pharmacy Outreach</span>
                          </div>
                        );
                      })()}

                      {/* STEP 2: DOCTOR APPROVAL */}
                      {(() => {
                        const status = getTimelineStepStatus('doctor_auth', activeCase.current_state);
                        return (
                          <div className="flex flex-col items-center text-center z-10">
                            <div className={`h-10 w-10 rounded-full flex items-center justify-center font-bold text-xs border ${
                              status === 'completed' ? 'bg-emerald-950 text-emerald-400 border-emerald-800' :
                              status === 'active' ? 'bg-blue-950 text-blue-400 border-blue-600 pulse-animation' :
                              status === 'failed' ? 'bg-purple-950 text-purple-400 border-purple-800' :
                              status === 'skipped' ? 'bg-slate-900/60 text-gray-650 border-slate-800 border-dashed' :
                              'bg-slate-900 text-gray-650 border-slate-850'
                            }`}>
                              {status === 'completed' ? <Check className="h-4 w-4" /> : status === 'failed' ? <X className="h-4 w-4" /> : status === 'skipped' ? <span className="text-[9px] uppercase font-bold text-gray-500">Skip</span> : '2'}
                            </div>
                            <span className="text-xs font-semibold mt-2.5 text-gray-200">Doctor</span>
                            <span className="text-[10px] text-gray-400 mt-1">Physician Authorization</span>
                          </div>
                        );
                      })()}

                      {/* STEP 3: AGENT & HUMAN IN CYCLE */}
                      {(() => {
                        const status = getTimelineStepStatus('agent_human_cycle', activeCase.current_state);
                        return (
                          <div className="flex flex-col items-center text-center z-10">
                            <div className={`h-10 w-10 rounded-full flex items-center justify-center font-bold text-xs border ${
                              status === 'completed' ? 'bg-emerald-950 text-emerald-400 border-emerald-800' :
                              status === 'cancelled' ? 'bg-slate-850 text-amber-500 border-amber-900/60' :
                              status === 'active' ? 'bg-blue-950 text-blue-400 border-blue-600 pulse-animation' :
                              'bg-slate-900 text-gray-600 border-slate-850'
                            }`}>
                              {status === 'completed' ? <Check className="h-4 w-4" /> : status === 'cancelled' ? <X className="h-4 w-4" /> : '3'}
                            </div>
                            <span className="text-xs font-semibold mt-2.5 text-gray-200">Agent & Human in Cycle</span>
                            <span className="text-[10px] text-gray-400 mt-1">WhatsApp Notification & Response</span>
                          </div>
                        );
                      })()}

                    </div>

                    {/* DETAIL DESCRIPTIVE CARD */}
                    <div className="mt-8 bg-slate-950/60 border border-slate-850/50 p-4.5 rounded-xl text-center max-w-xl mx-auto flex flex-col items-center justify-center gap-1.5">
                      <div className="text-xs text-gray-500 font-bold uppercase tracking-widest">Pipeline State</div>
                      <div className="text-sm font-semibold text-white">
                        {activeCase.current_state.replace(/_/g, ' ')}
                      </div>
                      <div className="text-xs text-gray-400 mt-1 leading-relaxed max-w-md">
                        {activeCase.current_state === 'PREDICTED_MISSED' && 'Predictor has flagged the case. Pharmacy inventory check in progress.'}
                        {activeCase.current_state === 'INSURANCE_DENIED' && 'Insurance eligibility failed. Notifying patient with supportive assistance message.'}
                        {activeCase.current_state === 'PHARMACY_REJECTED_NEEDS_AUTH' && 'Refill history empty. Doctor authorization request triggered.'}
                        {activeCase.current_state === 'DOCTOR_AUTH_PENDING' && "Waiting for physician review. Clinic response pending."}
                        {activeCase.current_state === 'DOCTOR_TIMEOUT_ESCALATED' && 'Doctor did not respond within 24 hours. Escalated for manual caregiver check.'}
                        {activeCase.current_state === 'AWAITING_PATIENT_RESPONSE' && 'Message generated using Gemini and sent to patient. Awaiting YES or NO reply.'}
                        {activeCase.current_state === 'CONFIRMED' && 'Patient confirmed refill! Pharmacy filling process initiated successfully.'}
                        {activeCase.current_state === 'CANCELLED_BY_PATIENT' && 'Patient cancelled this renewal cycle.'}
                      </div>
                    </div>
                  </div>
                ) : (
                  <div className="flex-1 flex flex-col items-center justify-center text-slate-500">
                    <CheckCircle className="h-12 w-12 text-emerald-500/20 mb-3" />
                    <p className="text-sm font-medium">Patient is on track</p>
                    <p className="text-xs text-gray-500 mt-1">No active refill pipeline cases detected. Refill not due yet.</p>
                  </div>
                )}

              </div>

              {/* DEMO INTERACTIVE SIMULATION CONTROLS */}
              {activeCase && (
                <div className="bg-slate-900/40 border border-slate-800/60 p-5 rounded-2xl space-y-4">
                  <h3 className="text-xs font-bold uppercase tracking-wider text-gray-400 flex items-center gap-1.5">
                    <Settings className="h-4 w-4 text-orange-400" /> Sandbox Mock Controls
                  </h3>
                  
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                    
                    {/* DOCTOR RESOLUTION */}
                    <div className="bg-slate-950/40 border border-slate-850 p-4 rounded-xl flex flex-col justify-between gap-3">
                      <div>
                        <div className="text-xs font-bold text-gray-300">Mock Doctor Response</div>
                        <p className="text-[11px] text-gray-400 mt-1 leading-relaxed">
                          Manually approve the pending request. Simulates calling the clinic or securing the FHIR approval.
                        </p>
                      </div>
                      <button
                        onClick={() => handleDoctorApprove(activeCase.id)}
                        disabled={!['DOCTOR_AUTH_PENDING', 'DOCTOR_TIMEOUT_ESCALATED'].includes(activeCase.current_state) || actionLoading}
                        className="w-full py-2 px-3 rounded-lg font-semibold bg-purple-600 hover:bg-purple-700 text-white text-xs transition-colors disabled:opacity-30 disabled:cursor-not-allowed cursor-pointer"
                      >
                        Simulate Doctor Approval
                      </button>
                    </div>

                    {/* PATIENT REPLY */}
                    <div className="bg-slate-950/40 border border-slate-850 p-4 rounded-xl flex flex-col justify-between gap-3">
                      <div>
                        <div className="text-xs font-bold text-gray-300">Mock WhatsApp Reply</div>
                        <p className="text-[11px] text-gray-400 mt-1 leading-relaxed">
                          Trigger the Twilio patient reply webhook logic directly to simulate receiving a text from the patient.
                        </p>
                      </div>
                      <div className="flex gap-2">
                        <button
                          onClick={() => handlePatientReply(activeCase.id, 'YES')}
                          disabled={activeCase.current_state !== 'AWAITING_PATIENT_RESPONSE' || actionLoading}
                          className="flex-1 py-2 px-3 rounded-lg font-semibold bg-emerald-600 hover:bg-emerald-700 text-white text-xs transition-colors disabled:opacity-30 disabled:cursor-not-allowed flex items-center justify-center gap-1 cursor-pointer"
                        >
                          <Check className="h-3.5 w-3.5" /> Say YES
                        </button>
                        <button
                          onClick={() => handlePatientReply(activeCase.id, 'NO')}
                          disabled={activeCase.current_state !== 'AWAITING_PATIENT_RESPONSE' || actionLoading}
                          className="flex-1 py-2 px-3 rounded-lg font-semibold bg-rose-600 hover:bg-rose-700 text-white text-xs transition-colors disabled:opacity-30 disabled:cursor-not-allowed flex items-center justify-center gap-1 cursor-pointer"
                        >
                          <X className="h-3.5 w-3.5" /> Say NO
                        </button>
                      </div>
                    </div>

                  </div>
                </div>
              )}

            </section>

            {/* LIVE REASONING FEED COLUMN */}
            <section className="w-full md:w-96 border-t md:border-t-0 md:border-l border-slate-800/80 bg-slate-950/30 p-6 flex flex-col shrink-0 overflow-y-auto space-y-4">
              
              <div className="flex items-center justify-between">
                <h3 className="text-xs font-bold uppercase tracking-wider text-gray-400 flex items-center gap-1.5">
                  <FileText className="h-4 w-4 text-blue-400" /> Live Agent Reasoning Feed
                </h3>
                <span className="inline-flex h-2 w-2 rounded-full bg-emerald-500 animate-pulse" />
              </div>

              <div className="flex-1 space-y-3.5">
                {activeCase && activeCase.reasoning_cards && activeCase.reasoning_cards.length > 0 ? (
                  activeCase.reasoning_cards.map((card, idx) => {
                    const chip = getStepChip(card.agent_step);
                    return (
                      <div key={card.id} className="bg-slate-900/60 border border-slate-850 p-4 rounded-xl space-y-2.5 slide-in-card">
                        <div className="flex items-center justify-between w-full">
                          <span className={`text-[10px] font-bold px-2 py-0.5 rounded border uppercase ${chip.bg}`}>
                            {chip.label}
                          </span>
                          <span className="text-[10px] text-gray-500 font-medium">{card.timestamp.split(' ')[1]}</span>
                        </div>
                        
                        <div className="text-xs font-bold text-gray-200">
                          Decision: <span className={`px-1.5 py-0.5 rounded text-[10px] border ml-1 uppercase ${
                            ['pre-approved', 'approved', 'confirmed'].includes(card.decision) ? 'text-emerald-400 bg-emerald-950/20 border-emerald-900/50' :
                            ['needs_auth', 'pending'].includes(card.decision) ? 'text-yellow-400 bg-yellow-950/20 border-yellow-900/50' :
                            ['insurance_denied', 'escalated', 'cancelled'].includes(card.decision) ? 'text-rose-400 bg-rose-950/20 border-rose-900/50' :
                            'text-slate-400 bg-slate-850 border-slate-700'
                          }`}>{card.decision.replace(/_/g, ' ')}</span>
                        </div>

                        <p className="text-[11px] text-gray-400 leading-relaxed font-medium bg-slate-950/30 p-2 rounded-lg border border-slate-850/40">
                          {card.reason}
                        </p>
                      </div>
                    );
                  })
                ) : (
                  <div className="h-full flex flex-col items-center justify-center text-slate-600 text-center py-20">
                    <Activity className="h-10 w-10 text-slate-700 animate-pulse mb-3" />
                    <p className="text-xs font-medium">Monitoring active cases...</p>
                    <p className="text-[11px] text-gray-500 max-w-[180px] mt-1 leading-relaxed">Reasoning records appear here in real time as the pipeline processes.</p>
                  </div>
                )}
              </div>

            </section>

          </main>
        ) : (
          <div className="flex-1 flex items-center justify-center text-slate-500">
            <p className="text-sm font-medium">Select a patient to inspect status</p>
          </div>
        )}

      </div>
      
      {showRegisterModal && (
        <div className="fixed inset-0 bg-black/75 backdrop-blur-sm z-50 flex items-center justify-center p-4 animate-fade-in">
          <div className="bg-slate-900 border border-slate-800 rounded-2xl p-6 w-full max-w-lg shadow-2xl space-y-4 max-h-[90vh] overflow-y-auto slide-in-card">
            <div className="flex justify-between items-center border-b border-slate-850 pb-3">
              <h3 className="text-lg font-bold text-white flex items-center gap-2">
                <User className="h-5 w-5 text-blue-400" /> Register New Patient
              </h3>
              <button
                onClick={() => setShowRegisterModal(false)}
                className="text-gray-400 hover:text-white cursor-pointer"
              >
                <X className="h-5 w-5" />
              </button>
            </div>
            <form onSubmit={handleRegisterPatient} className="space-y-4">
              <div className="grid grid-cols-2 gap-4">
                <div>
                  <label className="block text-xs font-semibold text-gray-400 mb-1">Full Name</label>
                  <input
                    type="text"
                    required
                    value={newPatient.name}
                    onChange={e => setNewPatient({ ...newPatient, name: e.target.value })}
                    className="w-full bg-slate-950 border border-slate-800 rounded-lg px-3 py-2 text-sm text-white focus:outline-none focus:border-blue-500"
                    placeholder="Suresh Kumar"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-gray-400 mb-1">Age</label>
                  <input
                    type="number"
                    required
                    value={newPatient.age}
                    onChange={e => setNewPatient({ ...newPatient, age: e.target.value })}
                    className="w-full bg-slate-950 border border-slate-800 rounded-lg px-3 py-2 text-sm text-white focus:outline-none focus:border-blue-500"
                    placeholder="68"
                  />
                </div>
              </div>
              <div className="grid grid-cols-2 gap-4">
                <div>
                  <label className="block text-xs font-semibold text-gray-400 mb-1">Phone Number</label>
                  <input
                    type="text"
                    required
                    value={newPatient.phone_number}
                    onChange={e => setNewPatient({ ...newPatient, phone_number: e.target.value })}
                    className="w-full bg-slate-950 border border-slate-800 rounded-lg px-3 py-2 text-sm text-white focus:outline-none focus:border-blue-500"
                    placeholder="+15550199"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-gray-400 mb-1">Condition</label>
                  <input
                    type="text"
                    required
                    value={newPatient.condition}
                    onChange={e => setNewPatient({ ...newPatient, condition: e.target.value })}
                    className="w-full bg-slate-950 border border-slate-800 rounded-lg px-3 py-2 text-sm text-white focus:outline-none focus:border-blue-500"
                    placeholder="Diabetes"
                  />
                </div>
              </div>
              <div className="grid grid-cols-2 gap-4">
                <div>
                  <label className="block text-xs font-semibold text-gray-400 mb-1">Literacy Level</label>
                  <select
                    value={newPatient.literacy_level}
                    onChange={e => setNewPatient({ ...newPatient, literacy_level: e.target.value })}
                    className="w-full bg-slate-950 border border-slate-800 rounded-lg px-3 py-2 text-sm text-white focus:outline-none focus:border-blue-500"
                  >
                    <option value="low">Low</option>
                    <option value="medium">Medium</option>
                    <option value="high">High</option>
                  </select>
                </div>
                <div>
                  <label className="block text-xs font-semibold text-gray-400 mb-1">Medicine Name</label>
                  <input
                    type="text"
                    required
                    value={newPatient.medicine_name}
                    onChange={e => setNewPatient({ ...newPatient, medicine_name: e.target.value })}
                    className="w-full bg-slate-950 border border-slate-800 rounded-lg px-3 py-2 text-sm text-white focus:outline-none focus:border-blue-500"
                    placeholder="Metformin 500mg"
                  />
                </div>
              </div>
              <div className="grid grid-cols-2 gap-4">
                <div>
                  <label className="block text-xs font-semibold text-gray-400 mb-1">Days Supply</label>
                  <input
                    type="number"
                    required
                    value={newPatient.days_supply}
                    onChange={e => setNewPatient({ ...newPatient, days_supply: e.target.value })}
                    className="w-full bg-slate-950 border border-slate-800 rounded-lg px-3 py-2 text-sm text-white focus:outline-none focus:border-blue-500"
                    placeholder="30"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-gray-400 mb-1">Last Refill Date</label>
                  <input
                    type="date"
                    required
                    value={newPatient.last_refill_date}
                    onChange={e => setNewPatient({ ...newPatient, last_refill_date: e.target.value })}
                    className="w-full bg-slate-950 border border-slate-800 rounded-lg px-3 py-2 text-sm text-white focus:outline-none focus:border-blue-500"
                  />
                </div>
              </div>
              <div className="grid grid-cols-2 gap-4">
                <div>
                  <label className="block text-xs font-semibold text-gray-400 mb-1">Current Tablet Level</label>
                  <input
                    type="number"
                    required
                    value={newPatient.tablet_level}
                    onChange={e => setNewPatient({ ...newPatient, tablet_level: e.target.value })}
                    className="w-full bg-slate-950 border border-slate-800 rounded-lg px-3 py-2 text-sm text-white focus:outline-none focus:border-blue-500"
                    placeholder="30"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-gray-400 mb-1">Tablets Per Day (Reduce by)</label>
                  <input
                    type="number"
                    required
                    value={newPatient.tablets_per_day}
                    onChange={e => setNewPatient({ ...newPatient, tablets_per_day: e.target.value })}
                    className="w-full bg-slate-950 border border-slate-800 rounded-lg px-3 py-2 text-sm text-white focus:outline-none focus:border-blue-500"
                    placeholder="1"
                  />
                </div>
              </div>
              <div className="flex justify-end gap-3 pt-3 border-t border-slate-800">
                <button
                  type="button"
                  onClick={() => setShowRegisterModal(false)}
                  className="px-4 py-2 bg-slate-800 hover:bg-slate-700 text-white rounded-lg text-sm transition-colors cursor-pointer"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={actionLoading}
                  className="px-4 py-2 bg-blue-600 hover:bg-blue-700 text-white font-semibold rounded-lg text-sm transition-colors disabled:opacity-50 cursor-pointer"
                >
                  Register
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}

export default App;
