import os
import datetime
from django import forms
from django.forms import inlineformset_factory
from django.utils import timezone
from .models import (
    Appointment, 
    AppointmentStatus,
    AppointmentAttachment,
    DoctorProfile, 
    Speciality, 
    ConsultationNote, 
    Prescription, 
    PrescriptionItem,
    Referral,
    PatientVital
)
from django.contrib.auth.models import User

class AppointmentForm(forms.ModelForm):
    class Meta:
        model = Appointment
        fields = ['appointment_date', 'appointment_time', 'symptoms']
        widgets = {
            'appointment_date': forms.DateInput(attrs={
                'type': 'date',
                'class': 'form-control form-control-lg fs-6',
            }),
            'appointment_time': forms.TimeInput(attrs={
                'type': 'time',
                'class': 'form-control form-control-lg fs-6',
            }),
            'symptoms': forms.Textarea(attrs={
                'rows': 4,
                'class': 'form-control fs-6',
                'placeholder': 'Describe your current symptoms, medical history related to this visit, or key questions for the doctor...',
            }),
        }
        labels = {
            'appointment_date': 'Preferred Date',
            'appointment_time': 'Preferred Time (Clinic Hours: 08:00 AM - 05:00 PM)',
            'symptoms': 'Reason for Consultation / Symptoms',
        }

    def __init__(self, *args, doctor_profile=None, patient=None, **kwargs):
        self.doctor_profile = doctor_profile
        self.patient = patient
        super().__init__(*args, **kwargs)
        self.fields['appointment_date'].widget.attrs['min'] = timezone.now().date().isoformat()

    def clean(self):
        cleaned_data = super().clean()
        date = cleaned_data.get('appointment_date')
        time = cleaned_data.get('appointment_time')

        doctor = self.doctor_profile or (self.instance.doctor if self.instance and hasattr(self.instance, 'doctor') else None)

        if doctor and not doctor.is_available:
            raise forms.ValidationError("This doctor is currently offline or not accepting new appointments at the moment.")

        if date and time:
            opening_time = datetime.time(8, 0)
            closing_time = datetime.time(17, 0)
            if not (opening_time <= time <= closing_time):
                raise forms.ValidationError("Appointments can only be scheduled within the standard hospital working hours (8:00 AM to 5:00 PM).")

            now = timezone.now()
            booking_datetime = datetime.datetime.combine(date, time)

            if timezone.is_aware(now):
                booking_datetime = timezone.make_aware(booking_datetime, timezone.get_current_timezone())

            if booking_datetime < now:
                raise forms.ValidationError("You cannot schedule an appointment for a past date or time.")

            base_qs = Appointment.objects.filter(
                appointment_date=date,
                appointment_time=time,
                status__in=[AppointmentStatus.PENDING, AppointmentStatus.APPROVED, AppointmentStatus.IN_CONSULTATION]
            )
            if self.instance and self.instance.pk:
                base_qs = base_qs.exclude(pk=self.instance.pk)

            if doctor and base_qs.filter(doctor=doctor).exists():
                raise forms.ValidationError(f"Dr. {doctor.user.get_full_name() or doctor.user.username} already has a consultation scheduled for this exact time slot. Please choose another time.")

            patient = self.patient or (self.instance.patient if self.instance and hasattr(self.instance, 'patient') else None)
            if patient and base_qs.filter(patient=patient).exists():
                raise forms.ValidationError("You already have another active appointment scheduled at this exact date and time.")

        return cleaned_data


class DoctorBookingForm(forms.ModelForm):
    patient = forms.ModelChoiceField(
        queryset=None,
        widget=forms.Select(attrs={'class': 'form-select'}),
        help_text="Select registered patient profile."
    )

    class Meta:
        model = Appointment
        fields = ['patient', 'appointment_date', 'appointment_time', 'symptoms']
        widgets = {
            'appointment_date': forms.DateInput(attrs={'type': 'date', 'class': 'form-control'}),
            'appointment_time': forms.TimeInput(attrs={'type': 'time', 'class': 'form-control'}),
            'symptoms': forms.Textarea(attrs={'rows': 3, 'class': 'form-control', 'placeholder': 'Clinical indication for follow-up...'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['patient'].queryset = User.objects.filter(
            is_staff=False, 
            is_superuser=False
        ).exclude(doctor_profile__isnull=False)


class ReferralForm(forms.ModelForm):
    class Meta:
        model = Referral
        fields = ['target_doctor', 'clinical_summary']
        widgets = {
            'target_doctor': forms.Select(attrs={'class': 'form-select'}),
            'clinical_summary': forms.Textarea(attrs={'rows': 4, 'class': 'form-control', 'placeholder': 'Detailed clinical handover notes for the specialist...'}),
        }

    def __init__(self, *args, current_doctor=None, **kwargs):
        super().__init__(*args, **kwargs)
        queryset = DoctorProfile.objects.filter(is_available=True).select_related('user', 'speciality')
        if current_doctor:
            queryset = queryset.exclude(id=current_doctor.id)
        
        self.fields['target_doctor'].queryset = queryset
        self.fields['target_doctor'].label_from_instance = self.doctor_label_formatter

    def doctor_label_formatter(self, obj):
        name = obj.user.get_full_name() or obj.user.username
        specialty_name = obj.speciality.name if obj.speciality else "General Practice"
        return f"Dr. {name} (@{obj.user.username}) — {specialty_name}"


class PostBookingAttachmentForm(forms.Form):
    attachment = forms.FileField(
        required=True,
        widget=forms.FileInput(attrs={
            'class': 'form-control',
            'accept': 'image/*,.pdf'
        }),
        help_text="Upload complaint photo or lab document (Max 10MB per file)."
    )

    def clean_attachment(self):
        file = self.cleaned_data.get('attachment')
        if file:
            max_size = 10 * 1024 * 1024
            if file.size > max_size:
                raise forms.ValidationError("File size cannot exceed 10MB.")

            ext = os.path.splitext(file.name)[1].lower()
            valid_extensions = ['.pdf', '.png', '.jpg', '.jpeg', '.webp']
            if ext not in valid_extensions:
                raise forms.ValidationError("Unsupported format. Please upload a PDF or image (.jpg, .png, .webp).")
        return file


class DoctorProfileForm(forms.ModelForm):
    speciality = forms.ModelChoiceField(
        queryset=Speciality.objects.all(),
        empty_label="-- Select Speciality --",
        required=False,
        widget=forms.Select(attrs={'class': 'form-select'})
    )

    class Meta:
        model = DoctorProfile
        fields = ['speciality', 'license_number', 'years_of_experience', 'consultation_fee', 'signature', 'bio', 'is_available']
        widgets = {
            'license_number': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. MED-123456'}),
            'years_of_experience': forms.NumberInput(attrs={'class': 'form-control', 'min': '0'}),
            'consultation_fee': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01'}),
            'signature': forms.FileInput(attrs={'class': 'form-control', 'accept': 'image/*'}),
            'bio': forms.Textarea(attrs={'rows': 3, 'class': 'form-control', 'placeholder': 'Tell patients about your medical background and practice...'}),
            'is_available': forms.CheckboxInput(attrs={'class': 'form-check-input', 'role': 'switch'}),
        }


class PatientVitalForm(forms.ModelForm):
    class Meta:
        model = PatientVital
        fields = ['blood_group', 'age', 'weight_kg', 'height_cm', 'blood_pressure', 'temperature_c', 'heart_rate_bpm']
        widgets = {
            'blood_group': forms.Select(attrs={'class': 'form-select'}),
            'age': forms.NumberInput(attrs={'class': 'form-control', 'min': '0', 'max': '120', 'placeholder': 'e.g., 34'}),
            'weight_kg': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.1', 'min': '0', 'placeholder': 'e.g., 72.5'}),
            'height_cm': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.1', 'min': '0', 'placeholder': 'e.g., 175.0'}),
            'blood_pressure': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g., 120/80'}),
            'temperature_c': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.1', 'placeholder': 'e.g., 36.6'}),
            'heart_rate_bpm': forms.NumberInput(attrs={'class': 'form-control', 'min': '0', 'placeholder': 'e.g., 72'}),
        }


class ConsultationNoteForm(forms.ModelForm):
    class Meta:
        model = ConsultationNote
        fields = ['diagnosis', 'clinical_notes', 'follow_up_date']
        widgets = {
            'diagnosis': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'e.g., Acute Bacterial Bronchitis'
            }),
            'clinical_notes': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 4,
                'placeholder': 'Record subjective complaints, objective exam observations, and assessment...'
            }),
            'follow_up_date': forms.DateInput(attrs={
                'type': 'date',
                'class': 'form-control'
            }),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['follow_up_date'].widget.attrs['min'] = timezone.now().date().isoformat()


class PrescriptionForm(forms.ModelForm):
    class Meta:
        model = Prescription
        fields = ['general_instructions']
        widgets = {
            'general_instructions': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 3,
                'placeholder': 'e.g., Take medications with full glass of water after meals. Avoid alcohol.'
            })
        }


PrescriptionItemFormSet = inlineformset_factory(
    parent_model=Prescription,
    model=PrescriptionItem,
    fields=['medication_name', 'dosage', 'frequency', 'duration', 'quantity'],
    extra=2,
    can_delete=True,
    widgets={
        'medication_name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Medication Name'}),
        'dosage': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Dosage (e.g., 500mg)'}),
        'frequency': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Frequency (e.g., 3x daily)'}),
        'duration': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Duration (e.g., 7 days)'}),
        'quantity': forms.NumberInput(attrs={'class': 'form-control', 'min': '1', 'placeholder': 'Qty'}),
    }
)