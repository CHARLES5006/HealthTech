from django.urls import path
from . import views

app_name = 'store'

urlpatterns = [
    path('', views.store_catalog, name='store_catalog'),
    path('prescription/<int:prescription_id>/order/', views.order_from_prescription, name='order_from_prescription'),
    path('my-orders/', views.patient_order_list, name='patient_order_list'),
    path('orders/<int:order_id>/', views.patient_order_detail, name='patient_order_detail'),
    path('dashboard/', views.pharmacist_dashboard, name='pharmacist_dashboard'),
    path('orders/<int:order_id>/update-status/', views.update_order_status, name='update_order_status'),
    path('medications/add/', views.add_edit_medication, name='add_medication'),
    path('medications/<int:item_id>/edit/', views.add_edit_medication, name='edit_medication'),
]