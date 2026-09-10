import os
import io
import base64
import qrcode
import datetime

from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.views.decorators.http import require_POST
from django.contrib import messages
from django.db import transaction, IntegrityError
from django.core.exceptions import ValidationError
from django.http import FileResponse, Http404
from django.db.models import Q, Value
from django.db.models.functions import Concat
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme

from accounts.decorators import doctor_required, patient_required
from accounts.notifications import notify_on_commit
from .models import (
    DoctorProfile, 
    Speciality, 
    Appointment, 
    AppointmentAttachment,
    AppointmentStatus, 
    ConsultationNote, 
    Prescription,
    Referral,
    PatientVital
)
from .forms import (
    AppointmentForm, 
    DoctorBookingForm,
    ReferralForm,
    PostBookingAttachmentForm,
    DoctorProfileForm, 
    ConsultationNoteForm, 
    PrescriptionForm, 
    PrescriptionItemFormSet,
    PatientVitalForm
)
from .upload_validation import validate_attachment_upload


def _auto_expire_past_appointments():
    now = timezone.now()
    today = now.date()
    current_time = now.time()

    Appointment.objects.filter(
        status__in=[AppointmentStatus.PENDING, AppointmentStatus.APPROVED]
    ).filter(
        Q(appointment_date__lt=today) | 
        Q(appointment_date=today, appointment_time__lt=current_time)
    ).update(status=AppointmentStatus.EXPIRED)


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
            try:
                for file_obj in uploaded_files:
                    validate_attachment_upload(file_obj)
            except ValidationError as error:
                form.add_error(None, error.messages)
            else:
                try:
                    with transaction.atomic():
                        appointment = form.save(commit=False)
                        appointment.patient = request.user
                        appointment.doctor = doctor_profile
                        appointment.status = AppointmentStatus.PENDING
                        appointment.save()

                        for file_obj in uploaded_files:
                            AppointmentAttachment.objects.create(appointment=appointment, file=file_obj)

                    notify_on_commit(
                        f"New appointment request #{appointment.id}",
                        f"{request.user.get_full_name() or request.user.username} requested an appointment on {appointment.appointment_date} at {appointment.appointment_time}.",
                        [doctor_profile.user.email],
                    )
                    messages.success(request, "Your appointment request has been submitted successfully!")
                    return redirect('consultations:patient_appointment_detail', appointment_id=appointment.id)
                except IntegrityError:
                    messages.error(request, "Someone else just booked this exact time slot with the doctor. Please select another time.")
        else:
            messages.error(request, "Please correct the errors in the form below.")
    else:
        form = AppointmentForm(doctor_profile=doctor_profile, patient=request.user)

    return render(request, 'consultations/book_appointment.html', {'form': form, 'doctor': doctor_profile})


@login_required
@doctor_required
def doctor_book_appointment(request):
    doctor_profile = get_object_or_404(DoctorProfile, user=request.user)

    if request.method == 'POST':
        form = DoctorBookingForm(request.POST)
        if form.is_valid():
            try:
                with transaction.atomic():
                    appointment = form.save(commit=False)
                    appointment.doctor = doctor_profile
                    appointment.status = AppointmentStatus.APPROVED 
                    appointment.save()
                notify_on_commit(
                    f"Appointment #{appointment.id} scheduled",
                    f"Dr. {doctor_profile.user.get_full_name() or doctor_profile.user.username} scheduled your appointment for {appointment.appointment_date} at {appointment.appointment_time}.",
                    [appointment.patient.email],
                )
                messages.success(request, "Follow-up appointment scheduled successfully!")
                return redirect('consultations:doctor_dashboard')
            except IntegrityError:
                messages.error(request, "This time slot is already booked for an active consultation.")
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

    if not Appointment.objects.filter(doctor=doctor_profile, patient=patient).exists():
        messages.error(request, "You can only refer patients you have treated.")
        return redirect('consultations:doctor_dashboard')

    if request.method == 'POST':
        form = ReferralForm(request.POST, current_doctor=doctor_profile)
        if form.is_valid():
            referral = form.save(commit=False)
            referral.referring_doctor = doctor_profile
            referral.patient = patient
            referral.status = 'PENDING'
            referral.save()
            notify_on_commit(
                f"New referral for {patient.get_full_name() or patient.username}",
                f"Dr. {doctor_profile.user.get_full_name() or doctor_profile.user.username} referred you to Dr. {referral.target_doctor.user.get_full_name() or referral.target_doctor.user.username}.",
                [referral.target_doctor.user.email, patient.email],
            )
            messages.success(request, "Patient successfully referred to specialist.")
            return redirect('consultations:doctor_dashboard')
        else:
            messages.error(request, "Please correct the referral form errors.")
    else:
        form = ReferralForm(current_doctor=doctor_profile)

    return render(request, 'consultations/create_referral.html', {'form': form, 'patient': patient})


@login_required
@doctor_required
def doctor_referrals(request):
    doctor_profile = get_object_or_404(DoctorProfile, user=request.user)

    incoming_referrals = Referral.objects.filter(target_doctor=doctor_profile).select_related(
        'referring_doctor__user', 'referring_doctor__speciality', 'patient'
    ).order_by('-created_at')

    pending_incoming = incoming_referrals.filter(status='PENDING')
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
def download_attachment(request, attachment_id):
    attachment = get_object_or_404(
        AppointmentAttachment.objects.select_related('appointment__doctor__user'),
        id=attachment_id,
    )
    appointment = attachment.appointment
    if not (
        request.user.is_staff
        or request.user.is_superuser
        or appointment.patient_id == request.user.id
        or appointment.doctor.user_id == request.user.id
    ):
        raise Http404

    return FileResponse(
        attachment.file.open('rb'),
        as_attachment=False,
        filename=attachment.filename(),
    )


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
            try:
                with transaction.atomic():
                    rescheduled = form.save(commit=False)
                    rescheduled.status = AppointmentStatus.PENDING
                    rescheduled.save()
                notify_on_commit(
                    f"Appointment #{appointment.id} rescheduled",
                    f"The appointment was rescheduled to {appointment.appointment_date} at {appointment.appointment_time} and is awaiting approval.",
                    [appointment.doctor.user.email],
                )
                messages.success(request, "Appointment rescheduled successfully.")
                return redirect('consultations:patient_appointment_detail', appointment_id=appointment.id)
            except IntegrityError:
                messages.error(request, "This target time slot is already taken.")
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
    notify_on_commit(
        f"Appointment #{appointment.id} status updated",
        f"Appointment #{appointment.id} changed from {current} to {appointment.get_status_display()} for {appointment.appointment_date} at {appointment.appointment_time}.",
        [appointment.patient.email, appointment.doctor.user.email],
    )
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

    incoming_referrals = (
        Referral.objects.filter(target_doctor=doctor_profile)
        .select_related('referring_doctor__user', 'referring_doctor__speciality', 'patient')
        .order_by('-created_at')
    )

    outgoing_referrals = (
        Referral.objects.filter(referring_doctor=doctor_profile)
        .select_related('target_doctor__user', 'target_doctor__speciality', 'patient')
        .order_by('-created_at')
    )

    context = {
        'doctor': doctor_profile,
        'doctor_profile': doctor_profile,
        'appointments': appointments,
        'today_count': today_count,
        'pending_count': pending_count,
        'total_patients': total_patients,
        'incoming_referrals': incoming_referrals,
        'outgoing_referrals': outgoing_referrals,
    }
    
    # Ensures Django locates the template under accounts/templates/accounts/dashboards/doctor_dashboard.html
    return render(request, 'accounts/dashboards/doctor_dashboard.html', context)


@login_required
@doctor_required
def doctor_telehealth_portal(request, appointment_id):
    doctor_profile = get_object_or_404(DoctorProfile, user=request.user)
    appointment = get_object_or_404(
        Appointment.objects.select_related('patient').prefetch_related('attachments'),
        id=appointment_id,
        doctor=doctor_profile
    )

    if appointment.status not in [AppointmentStatus.APPROVED, AppointmentStatus.IN_CONSULTATION]:
        messages.error(request, "This appointment is not ready for a consultation room.")
        return redirect('consultations:doctor_dashboard')

    room_name = f"HealthTech-Consultation-{appointment.id}-{appointment.patient.id}"

    context = {
        'appointment': appointment,
        'patient': appointment.patient,
        'room_name': room_name,
    }
    return render(request, 'consultations/doctor_portal.html', context)


@login_required
@doctor_required
def add_prescription(request, appointment_id):
    doctor_profile = get_object_or_404(DoctorProfile, user=request.user)
    appointment = get_object_or_404(
        Appointment.objects.prefetch_related('attachments'), 
        id=appointment_id, 
        doctor=doctor_profile
    )

    if appointment.status not in [AppointmentStatus.APPROVED, AppointmentStatus.IN_CONSULTATION]:
        messages.error(request, "Prescriptions can only be recorded for an active consultation.")
        return redirect('consultations:doctor_dashboard')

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


@login_required
@doctor_required
def record_patient_vitals(request, appointment_id):
    appointment = get_object_or_404(Appointment, id=appointment_id, doctor=request.user.doctor_profile)

    if appointment.status not in [AppointmentStatus.APPROVED, AppointmentStatus.IN_CONSULTATION]:
        messages.error(request, "Vitals can only be recorded for an active consultation.")
        return redirect('consultations:doctor_dashboard')
    
    if request.method == 'POST':
        form = PatientVitalForm(request.POST)
        if form.is_valid():
            vitals = form.save(commit=False)
            vitals.patient = appointment.patient
            vitals.recorded_by = request.user.doctor_profile
            vitals.appointment = appointment
            vitals.save()
            messages.success(request, "Patient vitals recorded successfully.")
            return redirect('consultations:doctor_portal', appointment_id=appointment.id)
    else:
        latest_vital = PatientVital.objects.filter(patient=appointment.patient).first()
        initial_data = {
            'blood_group': latest_vital.blood_group if latest_vital else '',
            'age': latest_vital.age if latest_vital else '',
        }
        form = PatientVitalForm(initial=initial_data)

    return render(request, 'consultations/record_vitals.html', {
        'form': form,
        'appointment': appointment,
        'patient': appointment.patient
    })