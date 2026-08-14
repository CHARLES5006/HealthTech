from django.db.models.signals import post_save
from django.contrib.auth.models import User 
from django.dispatch import receiver
from .models import Profile,RoleChoices


@receiver(post_save, sender=User)
def create_or_update_user_profile(sender, instance, created, **kwargs):
    if created:
        # If superuser/staff, set ADMIN role; otherwise default to PATIENT
        initial_role = RoleChoices.ADMIN if (instance.is_superuser or instance.is_staff) else RoleChoices.PATIENT
        Profile.objects.create(user=instance, role=initial_role)
    else:
        instance.profile.save()


