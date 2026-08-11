import requests
from django.conf import settings
from rest_framework import status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from .models import Notification, Prescription, RefillOrder, SymptomDiary
from .services import log_patient_dose, record_symptom_entry
from .utils import (
    check_and_trigger_auto_refill,
    create_escalation_notification,
    generate_daily_slot_notifications,
)

# URL of the FastAPI voice biomarker microservice, configurable via the
# VOICE_SERVICE_URL env var (see settings.py).
FASTAPI_VOICE_URL = settings.VOICE_SERVICE_URL


# ==========================================
# 1. VOICE BIOMARKER MODULE
# ==========================================
@api_view(["POST"])
@permission_classes([AllowAny])
def upload_voice_sample(request):
    """Accepts audio upload, forwards to FastAPI ML service, and logs notification if risk >= 0.75."""
    if "audio" not in request.FILES:
        return Response(
            {"error": "No audio file provided in request.FILES['audio']"},
            status=status.HTTP_400_BAD_REQUEST,
        )

    patient_id = request.data.get("patient_id", 1)
    audio_file = request.FILES["audio"]

    try:
        files = {
            "file": (
                audio_file.name,
                audio_file.read(),
                audio_file.content_type or "audio/wav",
            )
        }
        response = requests.post(FASTAPI_VOICE_URL, files=files, timeout=10)

        if response.status_code != 200:
            return Response(
                {
                    "error": "FastAPI ML Service failed to process audio.",
                    "details": response.text,
                },
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

        ml_result = response.json()
        risk_score = ml_result.get("probabilities", {}).get("at_risk", 0.0)
        is_deteriorated = ml_result.get("prediction") == 1

        tier_1_escalation_triggered = False
        escalation_reason = None

        if is_deteriorated and risk_score >= 0.75:
            tier_1_escalation_triggered = True
            escalation_reason = f"CRITICAL: Sharp Voice Biomarker Deterioration (Risk Score: {round(risk_score * 100, 1)}%)"

            create_escalation_notification(
                patient_id=patient_id,
                category=Notification.CategoryChoices.VOICE_DETERIORATION,
                title="Vocal Biomarker Risk Escalation Detected",
                message=f"Voice analysis indicated significant acoustic instability (Risk Score: {round(risk_score, 2)}). Your clinical care team has been notified.",
                priority=Notification.PriorityChoices.CRITICAL,
            )

        return Response(
            {
                "status": "success",
                "filename": audio_file.name,
                "classification": "DETERIORATION_DETECTED" if is_deteriorated else "STABLE",
                "risk_score": round(risk_score, 4),
                "confidence": round(ml_result.get("confidence", 0.0), 4),
                "tier_1_escalation_triggered": tier_1_escalation_triggered,
                "escalation_reason": escalation_reason,
            },
            status=status.HTTP_200_OK,
        )

    except requests.exceptions.RequestException as e:
        return Response(
            {
                "error": f"Could not reach FastAPI microservice at {FASTAPI_VOICE_URL}.",
                "details": str(e),
            },
            status=status.HTTP_503_SERVICE_UNAVAILABLE,
        )


# ==========================================
# 2. MEDICATION & REFILL ENGINE MODULE
# ==========================================
@api_view(["GET", "POST"])
@permission_classes([AllowAny])
def manage_prescriptions(request):
    """GET: List active prescriptions & generate daily morning/day/evening dose schedules.
    POST: Create a new prescription record.
    """
    if request.method == "GET":
        patient_id = request.query_params.get("patient_id", 1)
        generate_daily_slot_notifications(patient_id=patient_id)

        prescriptions = Prescription.objects.filter(patient_id=patient_id, is_active=True)
        data = []
        for p in prescriptions:
            data.append(
                {
                    "id": p.id,
                    "patient_id": p.patient_id,
                    "medication_name": p.medication_name,
                    "dosage_mg": p.dosage_mg,
                    "current_pill_count": p.current_pill_count,
                    "daily_dose_rate": p.daily_dose_rate,
                    "days_supply_remaining": p.days_supply_remaining,
                    "auto_refill_triggered": p.auto_refill_triggered,
                    "schedules": {
                        "morning": {"active": p.take_morning, "time": str(p.morning_time)},
                        "afternoon": {"active": p.take_afternoon, "time": str(p.afternoon_time)},
                        "evening": {"active": p.take_evening, "time": str(p.evening_time)},
                    },
                }
            )
        return Response(data, status=status.HTTP_200_OK)

    elif request.method == "POST":
        p = Prescription.objects.create(
            patient_id=request.data.get("patient_id", 1),
            medication_name=request.data.get("medication_name"),
            dosage_mg=request.data.get("dosage_mg", "25mg/100mg"),
            total_dispensed_pills=request.data.get("total_dispensed_pills", 90),
            current_pill_count=request.data.get("current_pill_count", 90),
            pills_per_dose=request.data.get("pills_per_dose", 1),
            doses_per_day=request.data.get("doses_per_day", 3),
            take_morning=request.data.get("take_morning", True),
            morning_time=request.data.get("morning_time", "08:00:00"),
            take_afternoon=request.data.get("take_afternoon", True),
            afternoon_time=request.data.get("afternoon_time", "13:00:00"),
            take_evening=request.data.get("take_evening", True),
            evening_time=request.data.get("evening_time", "19:00:00"),
            refill_threshold_days=request.data.get("refill_threshold_days", 5),
        )
        return Response(
            {
                "message": "Prescription created successfully",
                "id": p.id,
                "days_supply": p.days_supply_remaining,
            },
            status=status.HTTP_201_CREATED,
        )


@api_view(["POST"])
@permission_classes([AllowAny])
def log_dose_compliance(request, prescription_id):
    """POST: Logs dose taken/missed, updates pill count, and checks for auto-refill triggers."""
    was_taken = request.data.get("was_taken", True)
    schedule_id = request.data.get("schedule_id", None)
    notes = request.data.get("notes", "")

    result = log_patient_dose(
        prescription_id=prescription_id,
        was_taken=was_taken,
        schedule_id=schedule_id,
        notes=notes,
    )

    if "error" in result:
        return Response(result, status=status.HTTP_404_NOT_FOUND)

    try:
        p = Prescription.objects.get(id=prescription_id)
        check_and_trigger_auto_refill(p)
    except Prescription.DoesNotExist:
        pass

    return Response(result, status=status.HTTP_200_OK)


@api_view(["GET"])
@permission_classes([AllowAny])
def list_cimas_refills(request):
    """GET: View all auto-triggered refills for the clinician dashboard."""
    refills = RefillOrder.objects.all().order_by("-requested_at")
    data = [
        {
            "refill_id": r.id,
            "prescription_id": r.prescription.id,
            "medication_name": r.prescription.medication_name,
            "status": r.status,
            "days_left_at_trigger": r.days_left_at_trigger,
            "requested_at": r.requested_at,
            "notes": r.notes,
        }
        for r in refills
    ]
    return Response(data, status=status.HTTP_200_OK)


@api_view(["POST"])
@permission_classes([AllowAny])
def approve_cimas_refill(request, refill_id):
    """POST: Approves refill, resets prescription inventory to original total, and sends patient notification."""
    try:
        refill = RefillOrder.objects.get(id=refill_id)
        prescription = refill.prescription

        prescription.current_pill_count = prescription.total_dispensed_pills
        prescription.auto_refill_triggered = False
        prescription.save()

        refill.status = RefillOrder.Status.COMPLETED
        refill.save()

        Notification.objects.create(
            patient_id=prescription.patient_id,
            title=f"Refill Approved: {prescription.medication_name}",
            message=f"Your refill order has been approved by Cimas Medical Aid. Inventory reset to {prescription.total_dispensed_pills} pills.",
            category=Notification.CategoryChoices.REFILL_UPDATE,
            priority=Notification.PriorityChoices.MEDIUM,
        )

        return Response(
            {
                "message": f"Refill #{refill.id} completed. Inventory reset to {prescription.current_pill_count} pills.",
                "days_supply": prescription.days_supply_remaining,
            },
            status=status.HTTP_200_OK,
        )

    except RefillOrder.DoesNotExist:
        return Response(
            {"error": "Refill order not found."},
            status=status.HTTP_404_NOT_FOUND,
        )


# ==========================================
# 3. PATIENT SYMPTOM DIARY MODULE
# ==========================================
@api_view(["GET", "POST"])
@permission_classes([AllowAny])
def symptom_diary_api(request):
    """GET: View symptom logs. POST: Submit symptoms and trigger fall escalations if present."""
    if request.method == "GET":
        logs = SymptomDiary.objects.all()[:20]
        data = [
            {
                "id": l.id,
                "patient_id": l.patient_id,
                "timestamp": l.timestamp,
                "tremor_severity": l.tremor_severity,
                "muscle_stiffness": l.muscle_stiffness,
                "slowness": l.slowness_of_movement,
                "had_fall": l.had_accidental_fall,
                "wearing_off": l.wearing_off_episode,
                "notes": l.patient_notes,
            }
            for l in logs
        ]
        return Response(data, status=status.HTTP_200_OK)

    elif request.method == "POST":
        patient_id = request.data.get("patient_id", 1)
        had_fall = request.data.get("had_accidental_fall", False)

        result = record_symptom_entry(patient_id, request.data)

        if had_fall:
            create_escalation_notification(
                patient_id=patient_id,
                category=Notification.CategoryChoices.CRITICAL_FALL,
                title="EMERGENCY: Accidental Fall Incident Reported",
                message="An accidental fall was logged in your daily diary. Clinicians at Cimas Care Management have received an immediate emergency alert.",
                priority=Notification.PriorityChoices.CRITICAL,
            )

        return Response(result, status=status.HTTP_201_CREATED)


# ==========================================
# 4. NOTIFICATION CENTER MODULE
# ==========================================
@api_view(["GET"])
@permission_classes([AllowAny])
def get_patient_notifications(request, patient_id):
    """GET: Dynamic notifications feed for morning, day, evening reminders, refills, and falls."""
    generate_daily_slot_notifications(patient_id=patient_id)
    notifications = Notification.objects.filter(patient_id=patient_id)

    data = [
        {
            "id": n.id,
            "patient_id": n.patient_id,
            "title": n.title,
            "message": n.message,
            "category": n.category,
            "priority": n.priority,
            "is_read": n.is_read,
            "scheduled_for": n.scheduled_for.isoformat(),
        }
        for n in notifications
    ]
    return Response(data, status=status.HTTP_200_OK)


@api_view(["POST"])
@permission_classes([AllowAny])
def mark_notification_read(request, notification_id):
    """POST: Sets notification is_read = True."""
    try:
        n = Notification.objects.get(id=notification_id)
        n.is_read = True
        n.save()
        return Response({"status": "success", "message": "Notification marked as read"})
    except Notification.DoesNotExist:
        return Response(
            {"error": "Notification not found"}, status=status.HTTP_404_NOT_FOUND
        )


@api_view(["DELETE"])
@permission_classes([AllowAny])
def delete_notification(request, notification_id):
    """DELETE: Clears a notification from the user's feed."""
    try:
        n = Notification.objects.get(id=notification_id)
        n.delete()
        return Response({"status": "success", "message": "Notification deleted"})
    except Notification.DoesNotExist:
        return Response(
            {"error": "Notification not found"}, status=status.HTTP_404_NOT_FOUND
        )


# ==========================================
# 5. CIMAS MASTER DASHBOARD OVERVIEW
# ==========================================
@api_view(["GET"])
@permission_classes([AllowAny])
def cimas_admin_dashboard(request):
    """GET: Master endpoint powering the Cimas Care Team Dashboard."""
    pending_refills = RefillOrder.objects.filter(
        status=RefillOrder.Status.AUTO_GENERATED
    ).count()

    refill_list = [
        {
            "id": r.id,
            "refill_id": r.id,
            "patient_id": r.prescription.patient_id,
            "medication": r.prescription.medication_name,
            "days_left": r.days_left_at_trigger,
            "requested_at": r.requested_at,
            "status": r.status,
        }
        for r in RefillOrder.objects.order_by("-requested_at")[:10]
    ]

    recent_falls = SymptomDiary.objects.filter(had_accidental_fall=True)[:10]
    fall_alerts = [
        {
            "patient_id": f.patient_id,
            "timestamp": f.timestamp,
            "notes": f.patient_notes,
        }
        for f in recent_falls
    ]

    prescriptions = Prescription.objects.filter(is_active=True)
    prescriptions_summary = [
        {
            "id": p.id,
            "patient_id": p.patient_id,
            "medication": p.medication_name,
            "current_pills": p.current_pill_count,
            "days_left": p.days_supply_remaining,
            "needs_refill": p.days_supply_remaining <= 5,
        }
        for p in prescriptions
    ]

    critical_notifications = Notification.objects.filter(
        priority=Notification.PriorityChoices.CRITICAL, is_read=False
    )[:10]

    escalations = [
        {
            "id": cn.id,
            "patient_id": cn.patient_id,
            "title": cn.title,
            "message": cn.message,
            "category": cn.category,
            "time": cn.scheduled_for,
        }
        for cn in critical_notifications
    ]

    return Response(
        {
            "system_status": "ONLINE",
            "summary_metrics": {
                "active_prescriptions": prescriptions.count(),
                "pending_cimas_refills": pending_refills,
                "recent_fall_alerts": len(fall_alerts),
                "critical_escalations": len(escalations),
            },
            "alerts": {
                "critical_falls": fall_alerts,
                "escalations": escalations,
            },
            "refill_orders": refill_list,
            "prescriptions": prescriptions_summary,
        },
        status=status.HTTP_200_OK,
    )