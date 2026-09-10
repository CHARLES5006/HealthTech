from datetime import date, timedelta

from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse

from accounts.models import Profile, RoleChoices
from .models import Appointment, AppointmentAttachment, AppointmentStatus, DoctorProfile, Referral, Speciality
from .forms import PostBookingAttachmentForm


class ConsultationBoundaryTests(TestCase):
	def setUp(self):
		self.patient = User.objects.create_user('patient', password='test-pass')
		Profile.objects.filter(user=self.patient).update(role=RoleChoices.PATIENT)
		self.doctor_user = User.objects.create_user('doctor', password='test-pass')
		Profile.objects.filter(user=self.doctor_user).update(role=RoleChoices.DOCTOR)
		self.other_doctor_user = User.objects.create_user('other-doctor', password='test-pass')
		Profile.objects.filter(user=self.other_doctor_user).update(role=RoleChoices.DOCTOR)
		speciality = Speciality.objects.create(name='General Practice')
		self.doctor = DoctorProfile.objects.create(user=self.doctor_user, speciality=speciality, license_number='MED-001')
		self.other_doctor = DoctorProfile.objects.create(user=self.other_doctor_user, speciality=speciality, license_number='MED-002')
		self.appointment = Appointment.objects.create(
			patient=self.patient,
			doctor=self.doctor,
			appointment_date=date.today() + timedelta(days=1),
			appointment_time='10:00',
			symptoms='Cough',
			status=AppointmentStatus.APPROVED,
		)

	def test_telehealth_get_does_not_start_consultation(self):
		self.client.force_login(self.doctor_user)

		response = self.client.get(reverse('consultations:doctor_portal', args=[self.appointment.id]))

		self.assertEqual(response.status_code, 200)
		self.appointment.refresh_from_db()
		self.assertEqual(self.appointment.status, AppointmentStatus.APPROVED)

	def test_referrals_get_does_not_mark_referral_viewed(self):
		referral = Referral.objects.create(
			referring_doctor=self.other_doctor,
			target_doctor=self.doctor,
			patient=self.patient,
			clinical_summary='Specialist review',
		)
		self.client.force_login(self.doctor_user)

		response = self.client.get(reverse('consultations:doctor_referrals'))

		self.assertEqual(response.status_code, 200)
		referral.refresh_from_db()
		self.assertEqual(referral.status, 'PENDING')

	def test_attachment_download_requires_related_patient_or_doctor(self):
		attachment = AppointmentAttachment.objects.create(
			appointment=self.appointment,
			file=SimpleUploadedFile('scan.pdf', b'%PDF-1.4 test'),
		)
		other_patient = User.objects.create_user('other-patient', password='test-pass')

		self.client.force_login(other_patient)
		denied = self.client.get(reverse('consultations:download_attachment', args=[attachment.id]))
		self.assertEqual(denied.status_code, 404)

		self.client.force_login(self.other_doctor_user)
		denied_doctor = self.client.get(reverse('consultations:download_attachment', args=[attachment.id]))
		self.assertEqual(denied_doctor.status_code, 404)

		self.client.force_login(self.doctor_user)
		allowed_doctor = self.client.get(reverse('consultations:download_attachment', args=[attachment.id]))
		self.assertEqual(allowed_doctor.status_code, 200)

		self.client.force_login(self.patient)
		allowed = self.client.get(reverse('consultations:download_attachment', args=[attachment.id]))
		self.assertEqual(allowed.status_code, 200)
		self.assertEqual(allowed['Content-Disposition'], 'inline; filename="scan.pdf"')

	def test_attachment_form_rejects_dangerous_and_invalid_pdf_files(self):
		dangerous = PostBookingAttachmentForm(files={
			'attachment': SimpleUploadedFile('payload.exe', b'MZ executable'),
		})
		invalid_pdf = PostBookingAttachmentForm(files={
			'attachment': SimpleUploadedFile('not-a-pdf.pdf', b'plain text'),
		})

		self.assertFalse(dangerous.is_valid())
		self.assertFalse(invalid_pdf.is_valid())

	def test_get_status_change_does_not_mutate_and_post_requires_csrf(self):
		self.client.force_login(self.doctor_user)
		url = reverse('consultations:update_appointment_status', args=[self.appointment.id, AppointmentStatus.COMPLETED])

		response = self.client.get(url)
		self.assertEqual(response.status_code, 405)
		self.appointment.refresh_from_db()
		self.assertEqual(self.appointment.status, AppointmentStatus.APPROVED)

		csrf_client = self.client_class(enforce_csrf_checks=True)
		csrf_client.force_login(self.doctor_user)
		response = csrf_client.post(url)
		self.assertEqual(response.status_code, 403)

	def test_doctor_cannot_record_vitals_for_cancelled_appointment(self):
		self.appointment.status = AppointmentStatus.CANCELLED
		self.appointment.save(update_fields=['status'])
		self.client.force_login(self.doctor_user)

		response = self.client.get(reverse('consultations:record_patient_vitals', args=[self.appointment.id]))

		self.assertRedirects(response, reverse('consultations:doctor_dashboard'))

