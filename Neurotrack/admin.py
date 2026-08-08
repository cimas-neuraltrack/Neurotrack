from django.contrib import admin
from .models import (
    DoseLog,
    DoseReminderSchedule,
    Notification,
    Prescription,
    RefillOrder,
    SymptomDiary,
)


@admin.register(Prescription)
class PrescriptionAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "patient_id",
        "medication_name",
        "dosage_mg",
        "current_pill_count",
        "days_supply_remaining",
        "is_active",
    )
    list_filter = ("is_active", "auto_refill_triggered")
    search_fields = ("medication_name", "patient_id")


@admin.register(DoseReminderSchedule)
class DoseReminderScheduleAdmin(admin.ModelAdmin):
    list_display = ("id", "prescription", "scheduled_time", "label", "is_active")


@admin.register(DoseLog)
class DoseLogAdmin(admin.ModelAdmin):
    list_display = ("id", "prescription", "timestamp", "was_taken")
    list_filter = ("was_taken",)


@admin.register(RefillOrder)
class RefillOrderAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "prescription",
        "status",
        "days_left_at_trigger",
        "requested_at",
    )
    list_filter = ("status",)


@admin.register(SymptomDiary)
class SymptomDiaryAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "patient_id",
        "timestamp",
        "had_accidental_fall",
        "wearing_off_episode",
        "tremor_severity",
    )
    list_filter = ("had_accidental_fall", "wearing_off_episode")


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "patient_id",
        "title",
        "category",
        "priority",
        "is_read",
        "scheduled_for",
    )
    list_filter = ("category", "priority", "is_read")