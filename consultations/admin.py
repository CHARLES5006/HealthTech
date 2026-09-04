# consultations/admin.py
from django.contrib import admin
from .models import Speciality, DoctorProfile, Appointment, Referral


@admin.register(Speciality)
class SpecialityAdmin(admin.ModelAdmin):
    list_display = ('name', 'description')
    search_fields = ('name',)


@admin.register(DoctorProfile)
class DoctorProfileAdmin(admin.ModelAdmin):
    list_display = ('user', 'speciality', 'license_number', 'consultation_fee', 'is_available')
    list_filter = ('speciality', 'is_available')
    search_fields = ('user__username', 'user__first_name', 'user__last_name', 'license_number')


@admin.register(Appointment)
class AppointmentAdmin(admin.ModelAdmin):
    list_display = ('patient', 'doctor', 'appointment_date', 'appointment_time', 'status', 'created_at')
    list_filter = ('status', 'appointment_date')
    # FIXED: doctor__user__username instead of doctor__username
    search_fields = ('patient__username', 'doctor__user__username', 'doctor__user__first_name', 'doctor__user__last_name', 'symptoms')
@admin.register(Referral)
class ReferralAdmin(admin.ModelAdmin):
    list_display = ('id', 'referring_doctor', 'target_doctor', 'patient', 'status', 'created_at')
    list_filter = ('status', 'created_at')