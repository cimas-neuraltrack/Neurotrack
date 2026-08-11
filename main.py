# main.py (PyCharm)
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import Optional
import time

app = FastAPI(title="Neuro Care Link Backend")

# Enable CORS so your WebStorm frontend can communicate on localhost
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://localhost:3000",
        "http://127.0.0.1:5173"
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# In-Memory State Store
database = {
    "patient": {
        "id": "pat_cimas_9902",
        "name": "John Doe",
        "pillCount": 14,
        "pillsPerDose": 1,
        "dosesPerDay": 3,
        "refillThresholdDays": 5,
    },
    "doseLogs": [],
    "voiceLogs": [],
    "alerts": []
}

class DosePayload(BaseModel):
    slot: str  # "morning", "afternoon", or "evening"

class VoicePayload(BaseModel):
    score: float

class AlertPayload(BaseModel):
    type: str  # "FALL", "TREMOR", etc.

@app.get("/api/patient")
def get_patient():
    patient = database["patient"]
    daily_rate = patient["pillsPerDose"] * patient["dosesPerDay"]
    days_remaining = patient["pillCount"] // daily_rate if daily_rate > 0 else 0
    needs_refill = days_remaining <= patient["refillThresholdDays"]

    return {
        "id": patient["id"],
        "name": patient["name"],
        "pillCount": patient["pillCount"],
        "daysRemaining": days_remaining,
        "needsRefill": needs_refill,
        "doseLogs": database["doseLogs"],
        "voiceLogs": database["voiceLogs"],
        "alerts": database["alerts"],
    }

@app.post("/api/log-dose")
def log_dose(payload: DosePayload):
    patient = database["patient"]
    if patient["pillCount"] > 0:
        patient["pillCount"] -= patient["pillsPerDose"]

    log_entry = {
        "id": f"log_{int(time.time())}",
        "slot": payload.slot,
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "status": "taken"
    }
    database["doseLogs"].insert(0, log_entry)

    # Auto-check if stockout alert is needed
    daily_rate = patient["pillsPerDose"] * patient["dosesPerDay"]
    days_remaining = patient["pillCount"] // daily_rate
    if days_remaining <= patient["refillThresholdDays"]:
        database["alerts"].insert(0, {
            "id": f"alt_{int(time.time())}",
            "type": "STOCKOUT_RISK",
            "severity": "TIER_2",
            "message": "Auto-refill triggered: Under 5 days of supply remaining.",
            "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ")
        })

    return {"success": True, "remainingPills": patient["pillCount"], "log": log_entry}

@app.post("/api/voice-checkin")
def voice_checkin(payload: VoicePayload):
    entry = {
        "id": f"v_{int(time.time())}",
        "score": payload.score,
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ")
    }
    database["voiceLogs"].insert(0, entry)
    return {"success": True, "record": entry}

@app.post("/api/emergency-alert")
def trigger_emergency(payload: AlertPayload):
    alert = {
        "id": f"alt_{int(time.time())}",
        "type": payload.type,
        "severity": "TIER_1",
        "message": f"CRITICAL: {payload.type} detected by patient unit.",
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ")
    }
    database["alerts"].insert(0, alert)
    return {"success": True, "alert": alert}