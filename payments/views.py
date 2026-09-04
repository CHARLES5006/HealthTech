import json
import secrets
from decimal import Decimal
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse

from consultations.models import Appointment
from store.models import StoreOrder
from .models import Payment


def _paystack_request(path, payload):
    request = Request(
        f'https://api.paystack.co/{path}',
        data=json.dumps(payload).encode(),
        headers={'Authorization': f'Bearer {settings.PAYSTACK_SECRET_KEY}', 'Content-Type': 'application/json'},
        method='POST',
    )
    with urlopen(request, timeout=15) as response:
        return json.loads(response.read().decode())


@login_required
def start_payment(request, kind, object_id):
    if kind == 'appointment':
        target = get_object_or_404(Appointment.objects.select_related('doctor__user'), id=object_id, patient=request.user)
        if target.status in ['COMPLETED', 'CANCELLED', 'REJECTED', 'EXPIRED']:
            messages.error(request, 'This appointment is no longer payable.')
            return redirect('consultations:patient_appointment_detail', appointment_id=target.id)
        amount = target.doctor.consultation_fee
        payment_kwargs = {'appointment': target}
    elif kind == 'order':
        target = get_object_or_404(StoreOrder, id=object_id, patient=request.user)
        if target.status in ['COMPLETED', 'CANCELLED']:
            messages.error(request, 'This order is no longer payable.')
            return redirect('store:patient_order_detail', order_id=target.id)
        amount = target.total_amount
        payment_kwargs = {'order': target}
    else:
        messages.error(request, 'Unsupported payment type.')
        return redirect('dashboard')

    if amount <= 0 or not settings.PAYSTACK_SECRET_KEY or not request.user.email:
        messages.error(request, 'Payment is not available until a valid fee and email are configured.')
        return redirect('dashboard')

    payment = Payment.objects.filter(user=request.user, **payment_kwargs).first()
    if payment and payment.status == 'success':
        messages.info(request, 'This item has already been paid for.')
        return redirect('dashboard')
    if payment is None:
        payment = Payment.objects.create(
            user=request.user,
            reference=f'HT-{secrets.token_urlsafe(18)}',
            amount=amount,
            **payment_kwargs,
        )
    elif payment.amount != amount:
        payment.amount = amount
        payment.status = 'pending'
        payment.save(update_fields=['amount', 'status', 'updated_at'])
    try:
        response = _paystack_request('transaction/initialize', {
            'email': request.user.email,
            'amount': int(Decimal(amount) * 100),
            'currency': 'NGN',
            'reference': payment.reference,
            'callback_url': request.build_absolute_uri(reverse('payments:paystack_callback')),
        })
    except (HTTPError, URLError, TimeoutError, ValueError, KeyError):
        payment.status = 'failed'
        payment.save(update_fields=['status', 'updated_at'])
        messages.error(request, 'Paystack could not be reached. Please try again.')
        return redirect('dashboard')

    if not response.get('status') or not response.get('data', {}).get('authorization_url'):
        payment.status = 'failed'
        payment.save(update_fields=['status', 'updated_at'])
        messages.error(request, 'Paystack rejected this payment request.')
        return redirect('dashboard')
    return redirect(response['data']['authorization_url'])


def paystack_callback(request):
    reference = request.GET.get('reference')
    payment = get_object_or_404(Payment, reference=reference)
    if payment.status == 'success':
        messages.info(request, 'This payment has already been confirmed.')
        return redirect('dashboard')
    if not payment.reference or not settings.PAYSTACK_SECRET_KEY:
        messages.error(request, 'Payment verification is unavailable.')
        return redirect('dashboard')
    try:
        request_obj = Request(
            f'https://api.paystack.co/transaction/verify/{payment.reference}',
            headers={'Authorization': f'Bearer {settings.PAYSTACK_SECRET_KEY}'},
        )
        with urlopen(request_obj, timeout=15) as response:
            result = json.loads(response.read().decode())
    except (HTTPError, URLError, TimeoutError, ValueError, KeyError):
        messages.error(request, 'Payment verification could not be completed.')
        return redirect('dashboard')

    data = result.get('data', {})
    expected_amount = int(payment.amount * 100)
    if (result.get('status') and data.get('reference') == payment.reference
            and data.get('status') == 'success'
            and data.get('amount') == expected_amount
            and data.get('currency') == payment.currency):
        with transaction.atomic():
            payment.status = 'success'
            payment.gateway_response = data
            payment.save(update_fields=['status', 'gateway_response', 'updated_at'])
        messages.success(request, 'Payment confirmed successfully.')
    elif payment.status != 'success':
        payment.status = 'failed'
        payment.gateway_response = data
        payment.save(update_fields=['status', 'gateway_response', 'updated_at'])
        messages.error(request, 'Payment verification failed.')
    return redirect('dashboard')