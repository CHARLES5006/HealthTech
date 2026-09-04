from django.urls import path
from . import views

app_name = 'payments'

urlpatterns = [
    path('<str:kind>/<int:object_id>/start/', views.start_payment, name='start_payment'),
    path('paystack/callback/', views.paystack_callback, name='paystack_callback'),
]