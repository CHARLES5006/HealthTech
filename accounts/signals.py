from django.db.models.signals import post_save, pre_save
from django.contrib.auth.models import User 
from django.dispatch import receiver
from .models import Profile,RoleChoices
from .notifications import notify_on_commit


@receiver(post_save, sender=User)
def create_or_update_user_profile(sender, instance, created, **kwargs):
    if created:
        # If superuser/staff, set ADMIN role; otherwise default to PATIENT
        initial_role = RoleChoices.ADMIN if (instance.is_superuser or instance.is_staff) else RoleChoices.PATIENT
        Profile.objects.create(user=instance, role=initial_role)
    else:
        Profile.objects.get_or_create(
            user=instance,
            defaults={
                'role': RoleChoices.ADMIN if (instance.is_superuser or instance.is_staff) else RoleChoices.PATIENT,
            },
        )


@receiver(pre_save, sender=Profile)
def capture_previous_role(sender, instance, **kwargs):
    if instance.pk:
        instance._previous_role = sender.objects.filter(pk=instance.pk).values_list('role', flat=True).first()


@receiver(post_save, sender=Profile)
def notify_role_upgrade(sender, instance, created, **kwargs):
    if created or not instance.user.email:
        return

    previous_role = getattr(instance, '_previous_role', None)
    if previous_role == instance.role:
        return

    notify_on_commit(
        "Your HealthTech role has been updated",
        (
            f"Hello {instance.user.get_full_name() or instance.user.username},\n\n"
            f"An administrator updated your HealthTech role to {instance.get_role_display()}.\n"
            "You can sign in to access the features available for your new role."
        ),
        [instance.user.email],
    )


