from django.shortcuts import render, redirect
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.contrib.auth import login, logout, authenticate, get_user_model
from django.contrib.auth.forms import AuthenticationForm
from django.utils import timezone

from accounts.models import Profile, RoleChoices
from accounts.decorators import admin_required, doctor_required, vendor_required
from consultations.models import Appointment, DoctorProfile, AppointmentStatus
from consultations.views import _auto_expire_past_appointments
from store.models import MedicationItem, StoreOrder, StoreOrderStatus
from .forms import UserRegisterForm, UserUpdateForm, ProfileUpdateForm

User = get_user_model()


def home(request):
    return render(request, "accounts/home.html")


def register(request):
    if request.user.is_authenticated:
        return redirect('home')
        
    if request.method == 'POST':
        form = UserRegisterForm(request.POST)
        if form.is_valid():
            form.save()
            username = form.cleaned_data.get('username')
            messages.success(request, f'Account created for {username}! You can now log in.')
            return redirect('login')
    else:
        form = UserRegisterForm()
    return render(request, 'accounts/register.html', {'form': form})


def login_view(request):
    if request.user.is_authenticated:
        return redirect('home')

    if request.method == 'POST':
        form = AuthenticationForm(request, data=request.POST)
        if form.is_valid():
            username = form.cleaned_data.get('username')
            password = form.cleaned_data.get('password')
            user = authenticate(username=username, password=password)
            if user is not None:
                login(request, user)
                messages.success(request, f'Welcome back, {username}!')
                return redirect('dashboard')
            else:
                messages.error(request, 'Invalid username or password.')
        else:
            messages.error(request, 'Invalid username or password.')
    else:
        form = AuthenticationForm()
    return render(request, 'accounts/login.html', {'form': form})


def logout_view(request):
    logout(request)
    messages.info(request, 'You have been logged out successfully.')
    return redirect('home')


@login_required
def profile_view(request):
    return render(request, 'accounts/profile.html')


@login_required
def edit_profile(request):
    if request.method == 'POST':
        u_form = UserUpdateForm(request.POST, instance=request.user)
        p_form = ProfileUpdateForm(request.POST, request.FILES, instance=request.user.profile)
        
        if u_form.is_valid() and p_form.is_valid():
            u_form.save()
            p_form.save()
            messages.success(request, 'Your profile has been updated successfully!')
            return redirect('profile')
    else:
        u_form = UserUpdateForm(instance=request.user)
        p_form = ProfileUpdateForm(instance=request.user.profile)

    context = {
        'u_form': u_form,
        'p_form': p_form
    }
    return render(request, 'accounts/edit_profile.html', context)


@login_required
def delete_account(request):
    if request.method == 'POST':
        if request.user.check_password(request.POST.get('password', '')):
            user = request.user
            logout(request)
            user.is_active = False
            user.save(update_fields=['is_active'])
            messages.success(request, 'Your account has been deactivated.')
            return redirect('home')
        messages.error(request, 'The password was incorrect. Your account was not changed.')

    return render(request, 'accounts/delete_account.html')


@login_required
def dashboard(request):
    profile, _ = Profile.objects.get_or_create(
        user=request.user,
        defaults={
            'role': RoleChoices.ADMIN if (request.user.is_staff or request.user.is_superuser) else RoleChoices.PATIENT,
        },
    )
    role = profile.role
    
    if role == RoleChoices.DOCTOR:
        return redirect('consultations:doctor_dashboard')
    elif role == RoleChoices.VENDOR:
        return redirect('vendor_dashboard')
    elif role == RoleChoices.ADMIN or request.user.is_staff:
        return redirect('admin_dashboard')
    else:
        return redirect('patient_dashboard')


@login_required
def patient_dashboard(request):
    _auto_expire_past_appointments()
    appointments = Appointment.objects.filter(patient=request.user).order_by('-appointment_date', '-appointment_time')
    upcoming_count = appointments.filter(status__in=[AppointmentStatus.PENDING, AppointmentStatus.APPROVED]).count()

    context = {
        'appointments': appointments,
        'upcoming_count': upcoming_count,
    }
    return render(request, 'accounts/dashboards/patient_dashboard.html', context)


@login_required
@doctor_required
def doctor_dashboard(request):
    """Primary redirect ensuring doctors land on the unified consultations workspace."""
    return redirect('consultations:doctor_dashboard')


@login_required
@vendor_required
def vendor_dashboard(request):
    if request.user.is_staff or request.user.is_superuser:
        products = MedicationItem.objects.all().select_related('category')
        orders = StoreOrder.objects.all().select_related('patient').prefetch_related('items')
    else:
        products = MedicationItem.objects.filter(vendor=request.user).select_related('category')
        orders = StoreOrder.objects.filter(items__medication__vendor=request.user).distinct().select_related('patient').prefetch_related('items')
    context = {
        'products': products,
        'orders': orders,
        'pending_count': orders.filter(status=StoreOrderStatus.PENDING).count(),
        'inventory_count': products.count(),
        'low_stock_count': products.filter(stock_quantity__lte=5).count(),
    }
    return render(request, 'accounts/dashboards/vendor_dashboard.html', context)


@login_required
@admin_required
def admin_dashboard(request):
    registered_users = User.objects.count()
    verified_doctors = Profile.objects.filter(role=RoleChoices.DOCTOR).count()
    approved_vendors = Profile.objects.filter(role=RoleChoices.VENDOR).count()
    active_patients = Profile.objects.filter(role=RoleChoices.PATIENT).count()

    context = {
        'registered_users': registered_users,
        'verified_doctors': verified_doctors,
        'approved_vendors': approved_vendors,
        'active_patients': active_patients,
    }
    return render(request, 'accounts/dashboards/admin_dashboard.html', context)