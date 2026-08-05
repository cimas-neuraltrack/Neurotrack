# services.py
from django.utils import timezone
from Neurotrack.models import DoseLog, Prescription, RefillOrder, SymptomDiary


def log_patient_dose(
    prescription_id: int,
    was_taken: bool = True,
    schedule_id: int = None,
    notes: str = None,
) -> dict:
    """Logs a dose (taken or missed), updates inventory, and checks Cimas refill/alert thresholds."""
    try:
        prescription = Prescription.objects.get(
            id=prescription_id, is_active=True
        )
    except Prescription.DoesNotExist:
        return {"error": "Active prescription not found."}

    # 1. Record the dose event
    DoseLog.objects.create(
        prescription=prescription,
        schedule_id=schedule_id,
        timestamp=timezone.now(),
        was_taken=was_taken,
        notes=notes,
    )

    refill_created = False
    critical_alert = False
    alert_message = None

    # 2. If dose taken -> decrement pill count
    if was_taken:
        if prescription.current_pill_count >= prescription.pills_per_dose:
            prescription.current_pill_count -= prescription.pills_per_dose
        else:
            prescription.current_pill_count = 0
        prescription.save()
    else:
        # Missed dose alert for Cimas Administrators
        critical_alert = True
        alert_message = f"MISSED DOSE ALERT: Patient missed a scheduled dose for {prescription.medication_name}."

    days_left = prescription.days_supply_remaining

    # 3. Check Auto-Refill Trigger (Supply <= 5 Days)
    if (
        days_left <= prescription.refill_threshold_days
        and not prescription.auto_refill_triggered
    ):
        RefillOrder.objects.create(
            prescription=prescription,
            status=RefillOrder.Status.AUTO_GENERATED,
            days_left_at_trigger=days_left,
            notes=f"Automated trigger: Supply hit {days_left} days remaining.",
        )
        prescription.auto_refill_triggered = True
        prescription.save()
        refill_created = True

    # 4. Check Shortage Alert (Supply <= 2 Days)
    if days_left <= 2.0 and not critical_alert:
        critical_alert = True
        alert_message = f"CRITICAL SHORTAGE: Patient has only {days_left} days of {prescription.medication_name} left!"

    return {
        "prescription_id": prescription.id,
        "medication": prescription.medication_name,
        "was_taken": was_taken,
        "current_pill_count": prescription.current_pill_count,
        "days_supply_remaining": days_left,
        "auto_refill_order_generated": refill_created,
        "cimas_alert_flagged": critical_alert,
        "alert_message": alert_message,
    }


def record_symptom_entry(patient_id: int, data: dict) -> dict:
    """Logs patient symptom diary and checks for emergency Tier-1 triggers (e.g. Accidental Falls)."""
    entry = SymptomDiary.objects.create(
        patient_id=patient_id,
        tremor_severity=data.get("tremor_severity", 1),
        muscle_stiffness=data.get("muscle_stiffness", 1),
        slowness_of_movement=data.get("slowness_of_movement", 1),
        had_accidental_fall=data.get("had_accidental_fall", False),
        wearing_off_episode=data.get("wearing_off_episode", False),
        patient_notes=data.get("patient_notes", ""),
    )

    tier_1_escalation = False
    escalation_reason = None

    # Emergency escalation check
    if entry.had_accidental_fall:
        tier_1_escalation = True
        escalation_reason = (
            "CRITICAL: Accidental Fall reported in Symptom Diary!"
        )
    elif entry.tremor_severity >= 4 and entry.muscle_stiffness >= 4:
        tier_1_escalation = True
        escalation_reason = (
            "HIGH RISK: Severe Tremor & Stiffness combination logged."
        )

    return {
        "diary_id": entry.id,
        "timestamp": entry.timestamp,
        "tier_1_escalation_triggered": tier_1_escalation,
        "escalation_reason": escalation_reason,
    }