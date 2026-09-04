from django.conf import settings
from django.db import models
from consultations.models import Appointment
from store.models import StoreOrder


class Payment(models.Model):
    STATUS_CHOICES = [('pending', 'Pending'), ('success', 'Successful'), ('failed', 'Failed')]
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='payments')
    appointment = models.OneToOneField(Appointment, null=True, blank=True, on_delete=models.SET_NULL, related_name='payment')
    order = models.OneToOneField(StoreOrder, null=True, blank=True, on_delete=models.SET_NULL, related_name='payment')
    reference = models.CharField(max_length=100, unique=True)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    currency = models.CharField(max_length=3, default='NGN')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    gateway_response = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=(
                    models.Q(appointment__isnull=False, order__isnull=True)
                    | models.Q(appointment__isnull=True, order__isnull=False)
                ),
                name='payment_has_exactly_one_target',
            ),
        ]

    def __str__(self):
        return f'{self.reference} ({self.status})'