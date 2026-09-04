import os
from django.db import models
from django.contrib.auth.models import User


class Speciality(models.Model):
    name = models.CharField(max_length=100, unique=True)
    description = models.TextField(blank=True, null=True)

    class Meta:
        verbose_name_plural = "Specialities"
        ordering = ['name']

    def __str__(self):
        return self.name


class DoctorProfile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='doctor_profile')
    speciality = models.ForeignKey(
        Speciality, 
        on_delete=models.SET_NULL, 
        null=True, 
        blank=True, 
        related_name='doctors'
    )
    license_number = models.CharField(max_length=50, unique=True)
    consultation_fee = models.DecimalField(max_digits=10, decimal_places=2, default=0.00)
    is_available = models.BooleanField(default=True)
    years_of_experience = models.PositiveIntegerField(default=1)
    bio = models.TextField(blank=True, null=True, help_text="Short biography or statement about your practice.")
    signature = models.ImageField(
        upload_to='doctor_signatures/', 
        blank=True, 
        null=True,
        help_text="Upload official digital signature image (PNG/JPG)."
    )

    @property
    def is_generalist(self):
        if self.speciality and self.speciality.name:
            return 'general' in str(self.speciality.name).lower()
        return False

    @property
    def doctor_type_label(self):
        return "General Practitioner" if self.is_generalist else "Specialist"

    def __str__(self):
        full_name = self.user.get_full_name()
        return f"Dr. {full_name or self.user.username}"


class AppointmentStatus(models.TextChoices):
    PENDING = 'PENDING', 'Pending Approval'
    APPROVED = 'APPROVED', 'Approved'
    IN_CONSULTATION = 'IN_CONSULTATION', 'In Consultation'
    REJECTED = 'REJECTED', 'Rejected'
    COMPLETED = 'COMPLETED', 'Completed'
    CANCELLED = 'CANCELLED', 'Cancelled'
    EXPIRED = 'EXPIRED', 'Expired'


class Appointment(models.Model):
    patient = models.ForeignKey(User, on_delete=models.CASCADE, related_name='patient_appointments')
    doctor = models.ForeignKey(DoctorProfile, on_delete=models.CASCADE, related_name='appointments')
    appointment_date = models.DateField(db_index=True)
    appointment_time = models.TimeField()
    symptoms = models.TextField(help_text="Describe your symptoms or reason for visit.")
    status = models.CharField(
        max_length=20, 
        choices=AppointmentStatus.choices, 
        default=AppointmentStatus.PENDING,
        db_index=True
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-appointment_date', '-appointment_time']
        constraints = [
            models.UniqueConstraint(
                fields=['doctor', 'appointment_date', 'appointment_time'],
                condition=models.Q(
                    status__in=[
                        'PENDING',
                        'APPROVED',
                        'IN_CONSULTATION',
                    ]
                ),
                name='unique_active_doctor_appointment_slot'
            )
        ]

    def __str__(self):
        return f"Appointment #{self.id}: {self.patient.username} with Dr. {self.doctor.user.username} on {self.appointment_date}"


class AppointmentAttachment(models.Model):
    appointment = models.ForeignKey(Appointment, on_delete=models.CASCADE, related_name='attachments')
    file = models.FileField(upload_to='consultation_attachments/')
    uploaded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['uploaded_at']

    def filename(self):
        return os.path.basename(self.file.name)

    def is_image(self):
        ext = os.path.splitext(self.file.name)[1].lower()
        return ext in ['.jpg', '.jpeg', '.png', '.gif', '.webp']

    def __str__(self):
        return f"Attachment #{self.id} for Appointment #{self.appointment.id}"


class PatientVital(models.Model):
    BLOOD_GROUP_CHOICES = [
        ('A+', 'A+'), ('A-', 'A-'),
        ('B+', 'B+'), ('B-', 'B-'),
        ('AB+', 'AB+'), ('AB-', 'AB-'),
        ('O+', 'O+'), ('O-', 'O-'),
    ]

    patient = models.ForeignKey(User, on_delete=models.CASCADE, related_name='vitals')
    recorded_by = models.ForeignKey(DoctorProfile, on_delete=models.SET_NULL, null=True, blank=True, related_name='recorded_vitals')
    appointment = models.ForeignKey(Appointment, on_delete=models.SET_NULL, null=True, blank=True, related_name='vitals_recorded')
    
    blood_group = models.CharField(max_length=5, choices=BLOOD_GROUP_CHOICES, blank=True, null=True)
    age = models.PositiveIntegerField(help_text="Patient age in years.", blank=True, null=True)
    weight_kg = models.DecimalField(max_digits=5, decimal_places=2, help_text="Weight in kilograms (kg)", blank=True, null=True)
    height_cm = models.DecimalField(max_digits=5, decimal_places=2, help_text="Height in centimeters (cm)", blank=True, null=True)
    blood_pressure = models.CharField(max_length=20, help_text="e.g., 120/80 mmHg", blank=True, null=True)
    temperature_c = models.DecimalField(max_digits=4, decimal_places=1, help_text="Temperature in Celsius (°C)", blank=True, null=True)
    heart_rate_bpm = models.PositiveIntegerField(help_text="Heart rate beats per minute", blank=True, null=True)
    
    recorded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-recorded_at']

    def __str__(self):
        return f"Vitals for {self.patient.username} recorded on {self.recorded_at.strftime('%Y-%m-%d %H:%M')}"


class ConsultationNote(models.Model):
    appointment = models.OneToOneField(Appointment, on_delete=models.CASCADE, related_name='consultation_note')
    diagnosis = models.CharField(max_length=255, help_text="Primary medical diagnosis or clinical impression.")
    clinical_notes = models.TextField(help_text="Detailed examination findings and doctor remarks.")
    follow_up_date = models.DateField(blank=True, null=True, help_text="Recommended follow-up date if applicable.")
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Note for Appointment #{self.appointment.id} - Diagnosis: {self.diagnosis}"


class Prescription(models.Model):
    appointment = models.OneToOneField(Appointment, on_delete=models.CASCADE, related_name='prescription')
    patient = models.ForeignKey(User, on_delete=models.CASCADE, related_name='prescriptions')
    doctor = models.ForeignKey(DoctorProfile, on_delete=models.CASCADE, related_name='prescriptions_issued')
    general_instructions = models.TextField(blank=True, null=True, help_text="E.g., Take after meals, avoid alcohol, drink water.")
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Prescription #{self.id} for {self.patient.username} by Dr. {self.doctor.user.username}"


class PrescriptionItem(models.Model):
    prescription = models.ForeignKey(Prescription, on_delete=models.CASCADE, related_name='items')
    medication_name = models.CharField(max_length=200, help_text="e.g., Amoxicillin 500mg")
    dosage = models.CharField(max_length=100, help_text="e.g., 1 tablet")
    frequency = models.CharField(max_length=100, help_text="e.g., 3 times daily (TID)")
    duration = models.CharField(max_length=100, help_text="e.g., 7 days")
    quantity = models.PositiveIntegerField(default=1, help_text="Total units/packs to dispense")

    def __str__(self):
        return f"{self.medication_name} - {self.dosage} ({self.frequency})"


class Referral(models.Model):
    referring_doctor = models.ForeignKey(DoctorProfile, on_delete=models.CASCADE, related_name='outgoing_referrals')
    target_doctor = models.ForeignKey(DoctorProfile, on_delete=models.CASCADE, related_name='incoming_referrals')
    patient = models.ForeignKey(User, on_delete=models.CASCADE, related_name='patient_referrals')
    clinical_summary = models.TextField(help_text="Reason for referral and patient history summary.")
    status = models.CharField(
        max_length=20,
        choices=[
            ('PENDING', 'Pending Acceptance'),
            ('VIEWED', 'Viewed'),
            ('ACCEPTED', 'Accepted'),
            ('DECLINED', 'Declined'),
        ],
        default='PENDING'
    )
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Referral from Dr. {self.referring_doctor.user.username} to Dr. {self.target_doctor.user.username} for {self.patient.username}"