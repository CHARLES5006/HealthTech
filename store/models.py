from django.db import models
from django.contrib.auth.models import User
from consultations.models import Prescription


class Category(models.Model):
    name = models.CharField(max_length=100, unique=True)
    description = models.TextField(blank=True, null=True)

    class Meta:
        verbose_name_plural = "Categories"
        ordering = ['name']

    def __str__(self):
        return self.name


class MedicationItem(models.Model):
    vendor = models.ForeignKey(
        User, 
        on_delete=models.SET_NULL, 
        null=True, 
        blank=True, 
        related_name='vendor_products'
    )
    category = models.ForeignKey(
        Category, 
        on_delete=models.SET_NULL, 
        null=True, 
        blank=True,
        related_name='products'
    )
    name = models.CharField(max_length=200, db_index=True)
    generic_name = models.CharField(max_length=200, blank=True, null=True)
    dosage = models.CharField(max_length=100, help_text="e.g., 500mg, 10ml, Syrup, Tablet")
    unit_price = models.DecimalField(max_digits=10, decimal_places=2, default=0.00)
    stock_quantity = models.PositiveIntegerField(default=0)
    requires_prescription = models.BooleanField(default=True)
    description = models.TextField(blank=True, null=True)
    
    # Feature Main Image + Additional Images
    image = models.ImageField(upload_to='store_products/', blank=True, null=True, help_text="Main feature image")
    image_2 = models.ImageField(upload_to='store_products/', blank=True, null=True, help_text="Secondary image")
    image_3 = models.ImageField(upload_to='store_products/', blank=True, null=True, help_text="Additional detail image")
    
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True,null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['name']

    @property
    def in_stock(self):
        return self.stock_quantity > 0

    def has_sufficient_stock(self, required_qty):
        return self.stock_quantity >= required_qty

    def __str__(self):
        return f"{self.name} ({self.dosage}) - ${self.unit_price}"


class StoreOrderStatus(models.TextChoices):
    PENDING = 'PENDING', 'Pending Review'
    PROCESSING = 'PROCESSING', 'Dispensing / Processing'
    READY = 'READY', 'Ready for Pickup / Delivery'
    COMPLETED = 'COMPLETED', 'Completed / Delivered'
    CANCELLED = 'CANCELLED', 'Cancelled'


class StoreOrder(models.Model):
    patient = models.ForeignKey(User, on_delete=models.CASCADE, related_name='store_orders')
    prescription = models.ForeignKey(
        Prescription, 
        on_delete=models.SET_NULL, 
        null=True, 
        blank=True, 
        related_name='store_orders'
    )
    status = models.CharField(
        max_length=20, 
        choices=StoreOrderStatus.choices, 
        default=StoreOrderStatus.PENDING,
        db_index=True
    )
    stock_deducted = models.BooleanField(
        default=False, 
        help_text="Tracks whether inventory stock has been decremented for this order."
    )
    total_amount = models.DecimalField(max_digits=10, decimal_places=2, default=0.00)
    delivery_address = models.TextField(blank=True, null=True)
    notes = models.TextField(blank=True, null=True, help_text="Pharmacist or patient order notes.")
    created_at = models.DateTimeField(auto_now_add=True,null=True,blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"Order #{self.id:05d} - {self.patient.username} ({self.get_status_display()})"


class StoreOrderItem(models.Model):
    order = models.ForeignKey(StoreOrder, on_delete=models.CASCADE, related_name='items')
    medication = models.ForeignKey(MedicationItem, on_delete=models.PROTECT, related_name='order_items')
    quantity = models.PositiveIntegerField(default=1)
    unit_price = models.DecimalField(max_digits=10, decimal_places=2)

    @property
    def subtotal(self):
        return self.unit_price * self.quantity

    def __str__(self):
        return f"{self.quantity}x {self.medication.name} (Order #{self.order.id})"