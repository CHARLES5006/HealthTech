from django.conf import settings
from django.http import Http404
from django.views.static import serve


def media_file(request, path):
    protected_prefixes = ('consultation_attachments/', 'doctor_signatures/')
    if path.startswith(protected_prefixes):
        if not request.user.is_authenticated:
            raise Http404

        if path.startswith('consultation_attachments/'):
            from consultations.models import AppointmentAttachment

            attachment = AppointmentAttachment.objects.select_related(
                'appointment__patient', 'appointment__doctor__user'
            ).filter(file=path).first()
            if not attachment:
                raise Http404

            appointment = attachment.appointment
            allowed = (
                request.user.is_staff
                or request.user.is_superuser
                or appointment.patient_id == request.user.id
                or appointment.doctor.user_id == request.user.id
            )
            if not allowed:
                raise Http404
        else:
            from consultations.models import DoctorProfile

            if not DoctorProfile.objects.filter(signature=path).exists():
                raise Http404

    return serve(request, path, document_root=settings.MEDIA_ROOT)
