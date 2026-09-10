from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from accounts.models import Profile, RoleChoices
from .models import Category, MedicationItem, StoreOrder, StoreOrderItem, StoreOrderStatus


class VendorBoundaryTests(TestCase):
	def setUp(self):
		self.vendor_a = User.objects.create_user('vendor-a', password='test-pass')
		Profile.objects.filter(user=self.vendor_a).update(role=RoleChoices.VENDOR)
		self.vendor_b = User.objects.create_user('vendor-b', password='test-pass')
		Profile.objects.filter(user=self.vendor_b).update(role=RoleChoices.VENDOR)
		patient = User.objects.create_user('store-patient', password='test-pass')
		category = Category.objects.create(name='Medicines')
		medication_a = MedicationItem.objects.create(
			vendor=self.vendor_a,
			category=category,
			name='Vendor A Medicine',
			dosage='10mg',
			unit_price=10,
			stock_quantity=10,
		)
		medication_b = MedicationItem.objects.create(
			vendor=self.vendor_b,
			category=category,
			name='Vendor B Medicine',
			dosage='20mg',
			unit_price=20,
			stock_quantity=10,
		)
		self.order = StoreOrder.objects.create(patient=patient, total_amount=30)
		StoreOrderItem.objects.create(order=self.order, medication=medication_a, quantity=1, unit_price=10)
		StoreOrderItem.objects.create(order=self.order, medication=medication_b, quantity=1, unit_price=20)

	def test_vendor_detail_only_contains_owned_items(self):
		self.client.force_login(self.vendor_a)

		response = self.client.get(reverse('store:patient_order_detail', args=[self.order.id]))

		self.assertEqual(response.status_code, 200)
		self.assertContains(response, 'Vendor A Medicine')
		self.assertNotContains(response, 'Vendor B Medicine')

	def test_vendor_cannot_mutate_mixed_order(self):
		self.client.force_login(self.vendor_a)

		response = self.client.post(
			reverse('store:update_order_status', args=[self.order.id]),
			{'status': StoreOrderStatus.PROCESSING, 'notes': 'Attempted update'},
		)

		self.assertRedirects(response, reverse('store:pharmacist_dashboard'))
		self.order.refresh_from_db()
		self.assertEqual(self.order.status, StoreOrderStatus.PENDING)
