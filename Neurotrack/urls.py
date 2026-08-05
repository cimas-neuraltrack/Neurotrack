from django.contrib import admin
from django.urls import path

from . import views

urlpatterns = [
    # Django Admin Interface
    path("admin/", admin.site.urls),
    # Voice Biomarker Endpoint
    path(
        "api/voice/analyze/",
        views.upload_voice_sample,
        name="analyze-voice-sample",
    ),
    # Prescription & Medication Supply Endpoints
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
    # Symptom Diary Endpoint
    path("api/symptoms/", views.symptom_diary_api, name="symptom-diary"),
    # Master Cimas Administrative Overview Dashboard
    path(
        "api/cimas/dashboard/",
        views.cimas_admin_dashboard,
        name="cimas-admin-dashboard",
    ),

path(
    "api/cimas/refills/<int:refill_id>/approve/",
    views.approve_cimas_refill,
    name="approve-refill",
),
]