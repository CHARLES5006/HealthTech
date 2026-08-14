from functools import wraps
from django.shortcuts import redirect
from django.contrib import messages
from .models import RoleChoices


def role_required(allowed_roles=None):
    """
    Decorator to restrict view access to specific user roles.
    Strictly enforces role matching while cleanly handling superusers and staff.
    """
    if allowed_roles is None:
        allowed_roles = []
    elif not isinstance(allowed_roles, (list, tuple, set)):
        allowed_roles = [allowed_roles]

    def decorator(view_func):
        @wraps(view_func)
        def _wrapped_view(request, *args, **kwargs):
            if not request.user.is_authenticated:
                messages.error(request, "Please log in to access this page.")
                return redirect('login')

            # Superusers always have overarching access across portals
            if request.user.is_superuser:
                return view_func(request, *args, **kwargs)

            # Safely fetch profile role across possible relationship names
            user_profile = getattr(request.user, 'profile', None) or getattr(request.user, 'userprofile', None)
            user_role = getattr(user_profile, 'role', None)

            is_admin_route = RoleChoices.ADMIN in allowed_roles or 'admin' in allowed_roles

            # Staff members can access admin routes
            if is_admin_route and request.user.is_staff:
                return view_func(request, *args, **kwargs)

            # Match assigned profile role against allowed roles
            if user_role in allowed_roles:
                return view_func(request, *args, **kwargs)

            messages.error(request, "Access denied. You do not have permission to view that portal.")
            return redirect('dashboard')

        return _wrapped_view

    return decorator


# Helper shortcuts
patient_required = role_required([RoleChoices.PATIENT])
doctor_required = role_required([RoleChoices.DOCTOR])
vendor_required = role_required([RoleChoices.VENDOR])
admin_required = role_required([RoleChoices.ADMIN, 'admin'])