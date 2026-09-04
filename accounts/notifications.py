from django.conf import settings
from django.core.mail import send_mail
from django.db import transaction


def send_notification(subject, message, recipients):
    recipient_list = sorted({email for email in recipients if email})
    if not recipient_list:
        return

    send_mail(
        subject,
        message,
        settings.DEFAULT_FROM_EMAIL,
        recipient_list,
        fail_silently=True,
    )


def notify_on_commit(subject, message, recipients):
    transaction.on_commit(
        lambda: send_notification(subject, message, recipients)
    )