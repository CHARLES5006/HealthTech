import os
import datetime
from django import forms
from django.forms import inlineformset_factory
from django.utils import timezone
from .models import (
    Appointment, 
    AppointmentAttachment,
    DoctorProfile, 
    Speciality, 
    ConsultationNote, 
    Prescription, 
    PrescriptionItem
)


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
            'appointment_time': 'Preferred Time',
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

        if date and time:
            now = timezone.now()
            booking_datetime = datetime.datetime.combine(date, time)

            if timezone.is_aware(now):
                booking_datetime = timezone.make_aware(booking_datetime, timezone.get_current_timezone())

            if booking_datetime < now:
                raise forms.ValidationError("You cannot schedule an appointment for a past date or time.")

            base_qs = Appointment.objects.filter(
                appointment_date=date,
                appointment_time=time,
                status__in=['PENDING', 'APPROVED']
            )
            if self.instance and self.instance.pk:
                base_qs = base_qs.exclude(pk=self.instance.pk)

            doctor = self.doctor_profile or (self.instance.doctor if self.instance else None)
            if doctor and base_qs.filter(doctor=doctor).exists():
                raise forms.ValidationError("This doctor already has a consultation scheduled for this exact time slot.")

            patient = self.patient or (self.instance.patient if self.instance else None)
            if patient and base_qs.filter(patient=patient).exists():
                raise forms.ValidationError("You already have another active appointment scheduled at this exact date and time.")

        return cleaned_data


class PostBookingAttachmentForm(forms.Form):
    """Simple form for uploading post-booking attachments."""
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