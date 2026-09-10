from django import forms
from .models import MedicationItem, StoreOrder, Category
from consultations.upload_validation import validate_image_upload


class MedicationItemForm(forms.ModelForm):
    category = forms.ModelChoiceField(
        queryset=Category.objects.all(),
        empty_label="-- Select Category --",
        required=False,
        widget=forms.Select(attrs={'class': 'form-select'})
    )

    class Meta:
        model = MedicationItem
        fields = [
            'category', 
            'name', 
            'generic_name', 
            'dosage', 
            'unit_price', 
            'stock_quantity', 
            'requires_prescription', 
            'description', 
            'image', 
            'image_2',
            'image_3',
            'is_active'
        ]
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g., Amoxicillin Capsules'}),
            'generic_name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g., Amoxicillin Trihydrate'}),
            'dosage': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g., 500mg, 100ml Syrup'}),
            'unit_price': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01', 'min': '0.00'}),
            'stock_quantity': forms.NumberInput(attrs={'class': 'form-control', 'min': '0'}),
            'requires_prescription': forms.CheckboxInput(attrs={'class': 'form-check-input', 'role': 'switch'}),
            'description': forms.Textarea(attrs={'class': 'form-control', 'rows': 4, 'placeholder': 'Usage details, dosage directions, storage instructions, or warnings...'}),
            'image': forms.FileInput(attrs={'class': 'form-control', 'accept': 'image/*'}),
            'image_2': forms.FileInput(attrs={'class': 'form-control', 'accept': 'image/*'}),
            'image_3': forms.FileInput(attrs={'class': 'form-control', 'accept': 'image/*'}),
            'is_active': forms.CheckboxInput(attrs={'class': 'form-check-input', 'role': 'switch'}),
        }
        labels = {
            'image': 'Main Feature Image',
            'image_2': 'Secondary Product Image',
            'image_3': 'Additional Detail Image',
            'unit_price': 'Unit Price (NGN)',
            'stock_quantity': 'Available Inventory Stock',
            'requires_prescription': 'Requires Doctor Prescription (Rx)',
            'is_active': 'Publish Product to Store Catalog',
        }


class PrescriptionFulfillmentForm(forms.ModelForm):
    class Meta:
        model = StoreOrder
        fields = ['delivery_address', 'notes']
        widgets = {
            'delivery_address': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 3,
                'placeholder': 'Enter complete home delivery address or specify In-Store Pickup preference...'
            }),
            'notes': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 2,
                'placeholder': 'Special instructions for the pharmacist or delivery agent...'
            }),
        }
        labels = {
            'delivery_address': 'Delivery Address / Pickup Preference',
            'notes': 'Order Notes (Optional)',
        }


class OrderStatusUpdateForm(forms.ModelForm):
    class Meta:
        model = StoreOrder
        fields = ['status', 'notes']
        widgets = {
            'status': forms.Select(attrs={'class': 'form-select'}),
            'notes': forms.Textarea(attrs={
                'class': 'form-control', 
                'rows': 2, 
                'placeholder': 'Pharmacist notes regarding stock, dispensing, or delivery update...'
            }),
        }

    def clean_image(self):
        return validate_image_upload(self.cleaned_data.get('image'))

    def clean_image_2(self):
        return validate_image_upload(self.cleaned_data.get('image_2'))

    def clean_image_3(self):
        return validate_image_upload(self.cleaned_data.get('image_3'))