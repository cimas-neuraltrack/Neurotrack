from django.contrib import admin
from django.urls import path

from . import views

urlpatterns = [
    path("admin/", admin.site.urls),
    path(
        "api/voice/analyze/",
        views.upload_voice_sample,
        name="analyze-voice-sample",
    ),
    path(
        "api/prescriptions/",
        views.manage_prescriptions,
        name="manage-prescriptions",
    ),
    path(
        "api/prescriptions/<int:prescription_id>/log-dose/",
        views.log_dose_compliance,
        name="log-dose",
    ),
    path("api/cimas/refills/", views.list_cimas_refills, name="cimas-refills"),
    path(
        "api/cimas/refills/<int:refill_id>/approve/",
        views.approve_cimas_refill,
        name="approve-refill",
    ),
    path("api/symptoms/", views.symptom_diary_api, name="symptom-diary"),
    path(
        "api/patients/<int:patient_id>/notifications/",
        views.get_patient_notifications,
        name="patient-notifications",
    ),
    path(
        "api/notifications/<int:notification_id>/read/",
        views.mark_notification_read,
        name="mark-notification-read",
    ),
    path(
        "api/notifications/<int:notification_id>/delete/",
        views.delete_notification,
        name="delete-notification",
    ),
    path(
        "api/cimas/dashboard/",
        views.cimas_admin_dashboard,
        name="cimas-admin-dashboard",
    ),
]