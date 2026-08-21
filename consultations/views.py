import os
import io
import base64
import qrcode

from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.views.decorators.http import require_POST
from django.contrib import messages
from django.db import transaction
from django.db.models import Q, Value
from django.db.models.functions import Concat
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme

from accounts.decorators import doctor_required, patient_required
from .models import (
    DoctorProfile, 
    Speciality, 
    Appointment, 
    AppointmentAttachment,
    AppointmentStatus, 
    ConsultationNote, 
    Prescription,
    Referral
)
from .forms import (
    AppointmentForm, 
    DoctorBookingForm,
    ReferralForm,
    PostBookingAttachmentForm,
    DoctorProfileForm, 
    ConsultationNoteForm, 
    PrescriptionForm, 
    PrescriptionItemFormSet
)


def _safe_referer_redirect(request, fallback_url_name='consultations:doctor_dashboard'):
    referer = request.META.get('HTTP_REFERER')
    if referer and url_has_allowed_host_and_scheme(url=referer, allowed_hosts={request.get_host()}):
        return redirect(referer)
    return redirect(fallback_url_name)


def doctor_directory(request):
    doctors = DoctorProfile.objects.filter(is_available=True).select_related('user', 'speciality')
    selected_speciality = request.GET.get('speciality', '').strip()
    search_query = (request.GET.get('search') or request.GET.get('q') or '').strip()

    if selected_speciality and selected_speciality.isdigit():
        doctors = doctors.filter(speciality_id=int(selected_speciality))

    if search_query:
        doctors = doctors.annotate(
            full_name=Concat('user__first_name', Value(' '), 'user__last_name')
        ).filter(
            Q(user__first_name__icontains=search_query) |
            Q(user__last_name__icontains=search_query) |
            Q(full_name__icontains=search_query) |
            Q(user__username__icontains=search_query) |
            Q(speciality__name__icontains=search_query) |
            Q(bio__icontains=search_query)
        )

    context = {
        'doctors': doctors,
        'specialties': Speciality.objects.all(),
        'selected_speciality': selected_speciality,
        'query': search_query,
        'search': search_query,
    }
    return render(request, 'consultations/doctor_directory.html', context)


@login_required
@patient_required
def book_appointment(request, doctor_id):
    doctor_profile = get_object_or_404(DoctorProfile, id=doctor_id)

    if request.user == doctor_profile.user:
        messages.warning(request, "You cannot book an appointment with yourself.")
        return redirect('consultations:doctor_directory')

    if request.method == 'POST':
        form = AppointmentForm(request.POST, doctor_profile=doctor_profile, patient=request.user)
        uploaded_files = request.FILES.getlist('attachments')

        if len(uploaded_files) > 5:
            messages.error(request, "You can upload a maximum of 5 complaint images/documents.")
        elif form.is_valid():
            with transaction.atomic():
                appointment = form.save(commit=False)
                appointment.patient = request.user
                appointment.doctor = doctor_profile  
                appointment.status = AppointmentStatus.PENDING
                appointment.save()

                for file_obj in uploaded_files:
                    AppointmentAttachment.objects.create(appointment=appointment, file=file_obj)

            messages.success(request, "Your appointment request has been submitted successfully!")
            return redirect('consultations:patient_appointment_detail', appointment_id=appointment.id)
        else:
            messages.error(request, "Please correct the errors in the form below.")
    else:
        form = AppointmentForm(doctor_profile=doctor_profile, patient=request.user)

    return render(request, 'consultations/book_appointment.html', {'form': form, 'doctor': doctor_profile})


@login_required
@doctor_required
def doctor_book_appointment(request):
    """Allows doctors to book direct consultations/follow-ups for patients."""
    doctor_profile = get_object_or_404(DoctorProfile, user=request.user)

    if request.method == 'POST':
        form = DoctorBookingForm(request.POST)
        if form.is_valid():
            appointment = form.save(commit=False)
            appointment.doctor = doctor_profile
            appointment.status = AppointmentStatus.APPROVED 
            appointment.save()
            messages.success(request, "Follow-up appointment scheduled successfully!")
            return redirect('consultations:doctor_dashboard')
        else:
            messages.error(request, "Please correct the errors below.")
    else:
        form = DoctorBookingForm()

    return render(request, 'consultations/doctor_book_appointment.html', {'form': form})


@login_required
@doctor_required
def create_referral(request, patient_id):
    doctor_profile = get_object_or_404(DoctorProfile, user=request.user)
    patient = get_object_or_404(User, id=patient_id)

    if request.method == 'POST':
        form = ReferralForm(request.POST, current_doctor=doctor_profile)
        if form.is_valid():
            referral = form.save(commit=False)
            referral.referring_doctor = doctor_profile
            referral.patient = patient
            referral.status = 'PENDING'
            referral.save()
            messages.success(request, "Patient successfully referred to specialist.")
            return redirect('consultations:doctor_referrals')
        else:
            messages.error(request, "Please correct the referral form errors.")
    else:
        form = ReferralForm(current_doctor=doctor_profile)

    return render(request, 'consultations/create_referral.html', {'form': form, 'patient': patient})


@login_required
@doctor_required
def doctor_referrals(request):
    """Hub for viewing both incoming specialist handovers and outgoing patient transfers."""
    doctor_profile = get_object_or_404(DoctorProfile, user=request.user)

    incoming_referrals = Referral.objects.filter(target_doctor=doctor_profile).select_related(
        'referring_doctor__user', 'referring_doctor__speciality', 'patient'
    ).order_by('-created_at')

    # Automatically mark pending incoming referrals as viewed/acknowledged when opened
    pending_incoming = incoming_referrals.filter(status='PENDING')
    if pending_incoming.exists():
        pending_incoming.update(status='VIEWED')

    outgoing_referrals = Referral.objects.filter(referring_doctor=doctor_profile).select_related(
        'target_doctor__user', 'target_doctor__speciality', 'patient'
    ).order_by('-created_at')

    context = {
        'incoming_referrals': incoming_referrals,
        'outgoing_referrals': outgoing_referrals,
    }
    return render(request, 'consultations/doctor_referrals.html', context)


@login_required
@patient_required
def patient_appointment_detail(request, appointment_id):
    appointment = get_object_or_404(
        Appointment.objects.prefetch_related('attachments'), 
        id=appointment_id, 
        patient=request.user
    )
    upload_form = PostBookingAttachmentForm()
    
    # Fetch active referrals for this patient to display a notification/notice
    patient_referrals = Referral.objects.filter(patient=request.user).select_related(
        'referring_doctor__user', 'referring_doctor__speciality', 
        'target_doctor__user', 'target_doctor__speciality'
    ).order_by('-created_at')

    context = {
        'appointment': appointment,
        'upload_form': upload_form,
        'remaining_file_slots': 5 - appointment.attachments.count(),
        'patient_referrals': patient_referrals,
    }
    return render(request, 'consultations/patient_appointment_detail.html', context)


@login_required
@patient_required
@require_POST
def upload_appointment_attachment(request, appointment_id):
    appointment = get_object_or_404(Appointment, id=appointment_id, patient=request.user)
    if appointment.attachments.count() >= 5:
        messages.error(request, "Maximum limit of 5 attachments reached.")
        return redirect('consultations:patient_appointment_detail', appointment_id=appointment.id)

    form = PostBookingAttachmentForm(request.POST, request.FILES)
    if form.is_valid():
        AppointmentAttachment.objects.create(appointment=appointment, file=form.cleaned_data['attachment'])
        messages.success(request, "Document uploaded successfully!")
    return redirect('consultations:patient_appointment_detail', appointment_id=appointment.id)


@login_required
@patient_required
def reschedule_appointment(request, appointment_id):
    appointment = get_object_or_404(Appointment, id=appointment_id, patient=request.user)
    if appointment.status not in [AppointmentStatus.PENDING, AppointmentStatus.APPROVED]:
        messages.error(request, "This appointment cannot be rescheduled.")
        return redirect('consultations:doctor_directory')

    if request.method == 'POST':
        form = AppointmentForm(request.POST, instance=appointment, doctor_profile=appointment.doctor, patient=request.user)
        if form.is_valid():
            rescheduled = form.save(commit=False)
            rescheduled.status = AppointmentStatus.PENDING
            rescheduled.save()
            messages.success(request, "Appointment rescheduled successfully.")
            return redirect('consultations:patient_appointment_detail', appointment_id=appointment.id)
    else:
        form = AppointmentForm(instance=appointment, doctor_profile=appointment.doctor, patient=request.user)

    return render(request, 'consultations/reschedule_appointment.html', {'form': form, 'appointment': appointment})


@login_required
@doctor_required
def edit_doctor_profile(request):
    doctor_profile = DoctorProfile.objects.filter(user=request.user).first()
    if request.method == 'POST':
        form = DoctorProfileForm(request.POST, request.FILES, instance=doctor_profile)
        if form.is_valid():
            profile = form.save(commit=False)
            profile.user = request.user
            profile.save()
            messages.success(request, "Profile updated successfully!")
            return redirect('consultations:doctor_dashboard')
    else:
        form = DoctorProfileForm(instance=doctor_profile)

    return render(request, 'consultations/edit_doctor_profile.html', {'form': form})


@login_required
@require_POST
def update_appointment_status(request, appointment_id, new_status):
    appointment = get_object_or_404(Appointment, id=appointment_id)
    new_status = new_status.upper()
    
    doctor_profile = DoctorProfile.objects.filter(user=request.user).first()
    is_doctor = doctor_profile is not None and appointment.doctor == doctor_profile
    is_patient = request.user == appointment.patient

    if not (is_doctor or is_patient):
        messages.error(request, "Unauthorized action.")
        return _safe_referer_redirect(request)

    current = appointment.status

    if is_doctor:
        if current == AppointmentStatus.PENDING and new_status in [AppointmentStatus.APPROVED, AppointmentStatus.REJECTED]:
            appointment.status = new_status
        elif current == AppointmentStatus.APPROVED and new_status in [AppointmentStatus.IN_CONSULTATION, AppointmentStatus.COMPLETED, AppointmentStatus.CANCELLED]:
            appointment.status = new_status
        elif current == AppointmentStatus.IN_CONSULTATION and new_status == AppointmentStatus.COMPLETED:
            appointment.status = new_status
        else:
            messages.error(request, f"Invalid status shift from {current} to {new_status}.")
            return _safe_referer_redirect(request)

    elif is_patient:
        if current in [AppointmentStatus.PENDING, AppointmentStatus.APPROVED] and new_status == AppointmentStatus.CANCELLED:
            appointment.status = AppointmentStatus.CANCELLED
        else:
            messages.error(request, "Cancellation not permitted at this stage.")
            return _safe_referer_redirect(request)

    appointment.save()
    messages.success(request, f"Status updated to {appointment.get_status_display()}.")
    return _safe_referer_redirect(request)


@login_required
@doctor_required
@require_POST
def toggle_doctor_availability(request):
    doctor_profile = get_object_or_404(DoctorProfile, user=request.user)
    doctor_profile.is_available = not doctor_profile.is_available
    doctor_profile.save()
    messages.success(request, f"Availability set to: {'Online' if doctor_profile.is_available else 'Offline'}")
    return _safe_referer_redirect(request)


@login_required
@doctor_required
def doctor_dashboard(request):
    doctor_profile = get_object_or_404(DoctorProfile, user=request.user)
    appointments = (
        Appointment.objects.filter(doctor=doctor_profile)
        .select_related('patient')
        .prefetch_related('attachments')
        .order_by('-appointment_date', '-appointment_time')
    )

    today = timezone.now().date()
    today_count = appointments.filter(appointment_date=today).count()    
    pending_count = appointments.filter(status=AppointmentStatus.PENDING).count()
    total_patients = appointments.values('patient').distinct().count()

    context = {
        'doctor': doctor_profile,
        'appointments': appointments,
        'today_count': today_count,
        'pending_count': pending_count,
        'total_patients': total_patients,
        # Fixed query to load all targeted incoming referrals for this doctor with necessary relationships
        'incoming_referrals': Referral.objects.filter(target_doctor=doctor_profile).select_related(
            'referring_doctor__user', 'referring_doctor__speciality', 'patient'
        ).order_by('-created_at')
    }
    return render(request, 'accounts/dashboards/doctor_dashboard.html', context)


@login_required
@doctor_required
def add_prescription(request, appointment_id):
    doctor_profile = get_object_or_404(DoctorProfile, user=request.user)
    appointment = get_object_or_404(
        Appointment.objects.prefetch_related('attachments'), 
        id=appointment_id, 
        doctor=doctor_profile
    )

    note_instance = getattr(appointment, 'consultation_note', None)
    prescription_instance = getattr(appointment, 'prescription', None)

    if request.method == 'POST':
        note_form = ConsultationNoteForm(request.POST, instance=note_instance)
        prescription_form = PrescriptionForm(request.POST, instance=prescription_instance)

        temp_prescription = prescription_instance or Prescription(
            appointment=appointment,
            patient=appointment.patient,
            doctor=doctor_profile
        )
        formset = PrescriptionItemFormSet(request.POST, instance=temp_prescription)

        if note_form.is_valid() and prescription_form.is_valid() and formset.is_valid():
            with transaction.atomic():
                note = note_form.save(commit=False)
                note.appointment = appointment
                note.save()

                prescription = prescription_form.save(commit=False)
                prescription.appointment = appointment
                prescription.patient = appointment.patient
                prescription.doctor = doctor_profile
                prescription.save()

                formset.instance = prescription
                formset.save()

                appointment.status = AppointmentStatus.COMPLETED
                appointment.save()

            messages.success(request, "Prescription saved and consultation completed.")
            return redirect('consultations:doctor_dashboard')
        else:
            messages.error(request, "Please check form entries and prescription items.")
    else:
        note_form = ConsultationNoteForm(instance=note_instance)
        prescription_form = PrescriptionForm(instance=prescription_instance)
        formset = PrescriptionItemFormSet(instance=prescription_instance)

    context = {
        'appointment': appointment,
        'note_form': note_form,
        'prescription_form': prescription_form,
        'formset': formset,
    }
    return render(request, 'consultations/add_prescription.html', context)


@login_required
@patient_required
def prescription_detail(request, prescription_id):
    prescription = get_object_or_404(
        Prescription.objects.select_related('appointment', 'patient', 'doctor__user').prefetch_related('items'),
        id=prescription_id,
        patient=request.user
    )

    rx_formatted_id = f"#RX-{prescription.id:05d}"
    qr_payload = (
        f"VERIFIED PRESCRIPTION\n"
        f"Rx ID: {rx_formatted_id}\n"
        f"Patient: {prescription.patient.get_full_name() or prescription.patient.username}\n"
        f"Doctor: Dr. {prescription.doctor.user.get_full_name() or prescription.doctor.user.username}\n"
        f"License: {prescription.doctor.license_number}\n"
        f"Date: {prescription.created_at.strftime('%Y-%m-%d')}"
    )

    qr_img = qrcode.make(qr_payload)
    buffer = io.BytesIO()
    qr_img.save(buffer, format='PNG')
    qr_code_base64 = base64.b64encode(buffer.getvalue()).decode('utf-8')

    context = {
        'prescription': prescription,
        'qr_code_base64': qr_code_base64,
    }
    return render(request, 'consultations/prescription_detail.html', context)


@login_required
@patient_required
def my_prescriptions(request):
    prescriptions = (
        Prescription.objects.filter(patient=request.user)
        .select_related('doctor__user', 'appointment')
        .order_by('-created_at')
    )
    return render(request, 'consultations/my_prescriptions.html', {'prescriptions': prescriptions})