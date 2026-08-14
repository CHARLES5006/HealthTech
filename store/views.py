from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.db import transaction
from django.db.models import Q, F
from accounts.decorators import patient_required
from consultations.models import Prescription
from .models import (
    Category, 
    MedicationItem, 
    StoreOrder, 
    StoreOrderItem, 
    StoreOrderStatus
)
from .forms import (
    MedicationItemForm, 
    PrescriptionFulfillmentForm, 
    OrderStatusUpdateForm
)


def store_catalog(request):
    """
    Public / Patient view of available pharmacy products and medications.
    """
    products = MedicationItem.objects.filter(is_active=True).select_related('category')
    categories = Category.objects.all()

    category_id = request.GET.get('category', '').strip()
    query = request.GET.get('search', '').strip()

    if category_id and category_id.isdigit():
        products = products.filter(category_id=int(category_id))

    if query:
        products = products.filter(
            Q(name__icontains=query) |
            Q(generic_name__icontains=query) |
            Q(description__icontains=query)
        )

    context = {
        'products': products,
        'categories': categories,
        'selected_category': category_id,
        'query': query,
    }
    return render(request, 'store/store_catalog.html', context)


@login_required
@patient_required
def order_from_prescription(request, prescription_id):
    """
    Fulfills a digital prescription by converting its items into a StoreOrder.
    """
    prescription = get_object_or_404(
        Prescription.objects.select_related('doctor__user', 'appointment').prefetch_related('items'),
        id=prescription_id,
        patient=request.user
    )

    # Prevent duplicate active orders for the same prescription
    existing_order = StoreOrder.objects.filter(
        prescription=prescription,
        status__in=[StoreOrderStatus.PENDING, StoreOrderStatus.PROCESSING, StoreOrderStatus.READY]
    ).first()

    if existing_order:
        messages.info(request, f"Order #{existing_order.id:05d} is already being processed for this prescription.")
        return redirect('store:patient_order_detail', order_id=existing_order.id)

    if request.method == 'POST':
        form = PrescriptionFulfillmentForm(request.POST)
        if form.is_valid():
            with transaction.atomic():
                order = form.save(commit=False)
                order.patient = request.user
                order.prescription = prescription
                order.status = StoreOrderStatus.PENDING
                order.save()

                total_amount = 0
                for rx_item in prescription.items.all():
                    # Smart match search on medication catalog
                    matched_item = MedicationItem.objects.filter(
                        Q(name__icontains=rx_item.medication_name) |
                        Q(generic_name__icontains=rx_item.medication_name),
                        is_active=True
                    ).first()

                    if not matched_item:
                        # Safe get_or_create to prevent catalog duplication
                        generic_category, _ = Category.objects.get_or_create(name="Prescription Medications")
                        matched_item, _ = MedicationItem.objects.get_or_create(
                            name=rx_item.medication_name,
                            dosage=rx_item.dosage,
                            defaults={
                                'category': generic_category,
                                'unit_price': 10.00,
                                'stock_quantity': 50,
                                'requires_prescription': True,
                                'is_active': True
                            }
                        )

                    unit_price = matched_item.unit_price
                    item_qty = rx_item.quantity if rx_item.quantity > 0 else 1

                    StoreOrderItem.objects.create(
                        order=order,
                        medication=matched_item,
                        quantity=item_qty,
                        unit_price=unit_price
                    )

                    total_amount += (unit_price * item_qty)

                order.total_amount = total_amount
                order.save()

            messages.success(request, f"Pharmacy fulfillment order #{order.id:05d} submitted successfully!")
            return redirect('store:patient_order_detail', order_id=order.id)
    else:
        form = PrescriptionFulfillmentForm()

    context = {
        'prescription': prescription,
        'form': form,
    }
    return render(request, 'store/order_from_prescription.html', context)


@login_required
@patient_required
def patient_order_list(request):
    orders = StoreOrder.objects.filter(patient=request.user).prefetch_related('items__medication')
    return render(request, 'store/patient_order_list.html', {'orders': orders})


@login_required
def patient_order_detail(request, order_id):
    order = get_object_or_404(
        StoreOrder.objects.prefetch_related('items__medication', 'prescription__doctor__user'),
        id=order_id
    )

    if order.patient != request.user and not request.user.is_staff:
        messages.error(request, "Access denied.")
        return redirect('store:store_catalog')

    return render(request, 'store/patient_order_detail.html', {'order': order})


@login_required
def pharmacist_dashboard(request):
    """
    Dashboard for pharmacists / store admins to review incoming orders and manage inventory.
    """
    if not request.user.is_staff and not hasattr(request.user, 'doctor_profile'):
        messages.error(request, "Pharmacist or staff access required.")
        return redirect('store:store_catalog')

    orders = StoreOrder.objects.select_related('patient', 'prescription__doctor__user').prefetch_related('items__medication')
    products = MedicationItem.objects.select_related('category')

    pending_count = orders.filter(status=StoreOrderStatus.PENDING).count()
    processing_count = orders.filter(status=StoreOrderStatus.PROCESSING).count()
    low_stock_count = products.filter(stock_quantity__lte=5).count()

    context = {
        'orders': orders,
        'products': products,
        'pending_count': pending_count,
        'processing_count': processing_count,
        'low_stock_count': low_stock_count,
    }
    return render(request, 'store/pharmacist_dashboard.html', context)


@login_required
def update_order_status(request, order_id):
    if not request.user.is_staff and not hasattr(request.user, 'doctor_profile'):
        messages.error(request, "Access denied.")
        return redirect('store:store_catalog')

    order = get_object_or_404(StoreOrder.objects.prefetch_related('items__medication'), id=order_id)

    if request.method == 'POST':
        form = OrderStatusUpdateForm(request.POST, instance=order)
        if form.is_valid():
            with transaction.atomic():
                updated_order = form.save()
                new_status = updated_order.status

                # Automatic inventory stock reduction upon order processing
                if new_status in [StoreOrderStatus.PROCESSING, StoreOrderStatus.READY, StoreOrderStatus.COMPLETED]:
                    if not updated_order.stock_deducted:
                        for item in updated_order.items.all():
                            MedicationItem.objects.filter(id=item.medication.id).update(
                                stock_quantity=F('stock_quantity') - item.quantity
                            )
                        updated_order.stock_deducted = True
                        updated_order.save(update_fields=['stock_deducted'])

                # Restore stock if order gets cancelled
                elif new_status == StoreOrderStatus.CANCELLED and updated_order.stock_deducted:
                    for item in updated_order.items.all():
                        MedicationItem.objects.filter(id=item.medication.id).update(
                            stock_quantity=F('stock_quantity') + item.quantity
                        )
                    updated_order.stock_deducted = False
                    updated_order.save(update_fields=['stock_deducted'])

            messages.success(request, f"Order #{updated_order.id:05d} status updated to {updated_order.get_status_display()}.")
            return redirect('store:pharmacist_dashboard')
    else:
        form = OrderStatusUpdateForm(instance=order)

    return render(request, 'store/update_order_status.html', {'form': form, 'order': order})


@login_required
def add_edit_medication(request, item_id=None):
    if not request.user.is_staff and not hasattr(request.user, 'doctor_profile'):
        messages.error(request, "Access denied.")
        return redirect('store:store_catalog')

    medication = get_object_or_404(MedicationItem, id=item_id) if item_id else None

    if request.method == 'POST':
        form = MedicationItemForm(request.POST, request.FILES, instance=medication)
        if form.is_valid():
            saved_item = form.save()
            action = "updated" if medication else "added to catalog"
            messages.success(request, f"Medication '{saved_item.name}' {action} successfully!")
            return redirect('store:pharmacist_dashboard')
    else:
        form = MedicationItemForm(instance=medication)

    context = {
        'form': form,
        'medication': medication,
    }
    return render(request, 'store/add_edit_medication.html', context)