from datetime import datetime
from django.utils import timezone
from .models import Notification, Prescription, RefillOrder


def generate_daily_slot_notifications(patient_id: int):
    """Generates Morning, Day (Afternoon), and Evening notification items for a patient's active prescriptions."""
    today = timezone.now().date()
    prescriptions = Prescription.objects.filter(patient_id=patient_id, is_active=True)

    for rx in prescriptions:
        slots = []
        if rx.take_morning:
            slots.append(("Morning", rx.morning_time))
        if rx.take_afternoon:
            slots.append(("Afternoon", rx.afternoon_time))
        if rx.take_evening:
            slots.append(("Evening", rx.evening_time))

        for slot_label, slot_time in slots:
            scheduled_datetime = datetime.combine(
                today, slot_time, tzinfo=timezone.get_current_timezone()
            )

            already_exists = Notification.objects.filter(
                patient_id=patient_id,
                category=Notification.CategoryChoices.DOSE_REMINDER,
                title__icontains=f"{slot_label} Dose",
                scheduled_for__date=today,
            ).exists()

            if not already_exists:
                Notification.objects.create(
                    patient_id=patient_id,
                    title=f"{slot_label} Dose Reminder: {rx.medication_name}",
                    message=f"It's time for your {slot_label.lower()} dose of {rx.medication_name} ({rx.dosage_mg}). Please take {rx.pills_per_dose} pill(s).",
                    category=Notification.CategoryChoices.DOSE_REMINDER,
                    priority=Notification.PriorityChoices.MEDIUM,
                    scheduled_for=scheduled_datetime,
                )


def check_and_trigger_auto_refill(prescription: Prescription):
    """Evaluates remaining days supply and creates low-supply notifications + RefillOrder if needed."""
    days_left = prescription.days_supply_remaining

    if days_left <= prescription.refill_threshold_days and not prescription.auto_refill_triggered:
        RefillOrder.objects.create(
            prescription=prescription,
            status=RefillOrder.Status.AUTO_GENERATED,
            days_left_at_trigger=days_left,
            notes=f"Auto-generated. Patient has {days_left} days of supply left.",
        )

        prescription.auto_refill_triggered = True
        prescription.save()

        Notification.objects.create(
            patient_id=prescription.patient_id,
            title=f"Low Stock Alert: {prescription.medication_name}",
            message=f"You have {days_left} days of supply remaining. An automatic refill request has been dispatched to Cimas Medical Aid.",
            category=Notification.CategoryChoices.LOW_SUPPLY_ALERT,
            priority=Notification.PriorityChoices.HIGH,
            scheduled_for=timezone.now(),
        )


def create_escalation_notification(patient_id: int, category: str, title: str, message: str, priority: str = "CRITICAL"):
    """Helper to dispatch urgent notifications."""
    return Notification.objects.create(
        patient_id=patient_id,
        title=title,
        message=message,
        category=category,
        priority=priority,
        scheduled_for=timezone.now(),
    )