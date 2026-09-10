from django.urls import path
from . import views

app_name = 'consultations'

urlpatterns = [
    # Doctor Directory & Patient Flow
    path('doctors/', views.doctor_directory, name='doctor_directory'),
    path('book/<int:doctor_id>/', views.book_appointment, name='book_appointment'),
    path('doctor/book/', views.doctor_book_appointment, name='doctor_book_appointment'),
    path('appointment/<int:appointment_id>/detail/', views.patient_appointment_detail, name='patient_appointment_detail'),
    path('appointment/<int:appointment_id>/attachment/upload/', views.upload_appointment_attachment, name='upload_appointment_attachment'),
    path('attachment/<int:attachment_id>/download/', views.download_attachment, name='download_attachment'),
    path('reschedule/<int:appointment_id>/', views.reschedule_appointment, name='reschedule_appointment'),

    # Unified Doctor Workspace & Telehealth Portal
    path('dashboard/', views.doctor_dashboard, name='doctor_dashboard'),
    path('portal/telehealth/<int:appointment_id>/', views.doctor_telehealth_portal, name='doctor_portal'),
    path('profile/edit/', views.edit_doctor_profile, name='edit_doctor_profile'),
    path('availability/toggle/', views.toggle_doctor_availability, name='toggle_doctor_availability'),
    path('appointment/<int:appointment_id>/status/<str:new_status>/', views.update_appointment_status, name='update_appointment_status'),
    path('refer/<int:patient_id>/', views.create_referral, name='create_referral'),
    path('referrals/', views.doctor_referrals, name='doctor_referrals'),

    # Consultations & Patient Prescriptions
    path('appointment/<int:appointment_id>/prescription/add/', views.add_prescription, name='add_prescription'),
    path('prescription/<int:prescription_id>/', views.prescription_detail, name='prescription_detail'),
    path('my-prescriptions/', views.my_prescriptions, name='my_prescriptions'),
    path('appointment/<int:appointment_id>/vitals/record/', views.record_patient_vitals, name='record_patient_vitals'),
]