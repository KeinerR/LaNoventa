import uuid
import random
from django.db import models
from django.contrib.auth.models import User
from django.db.models.signals import post_save
from django.dispatch import receiver

class Profile(models.Model):
    ROLE_CHOICES = [
        ('super_admin', 'Super Administrador'),
        ('admin', 'Administrador del Torneo'),
        ('player', 'Jugador'),
    ]
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='profile')
    role = models.CharField(max_length=20, choices=ROLE_CHOICES, default='player')
    avatar_color = models.CharField(max_length=7, default='#059669', help_text='Hex color for avatar placeholder')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'Perfil'
        verbose_name_plural = 'Perfiles'

    def __str__(self):
        return f'{self.user.get_full_name() or self.user.username} ({self.get_role_display()})'

    @property
    def is_admin_or_super(self):
        return self.role in ('super_admin', 'admin')


class InvitationCode(models.Model):
    code = models.CharField(max_length=12, unique=True)
    created_by = models.ForeignKey(User, on_delete=models.CASCADE, related_name='created_invitations')
    used_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='used_invitation')
    used_at = models.DateTimeField(null=True, blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'Código de invitación'
        verbose_name_plural = 'Códigos de invitación'

    def __str__(self):
        status = 'Usado' if self.used_by else 'Disponible'
        return f'{self.code} ({status})'

    def save(self, *args, **kwargs):
        if not self.code:
            self.code = uuid.uuid4().hex[:8].upper()
        super().save(*args, **kwargs)


@receiver(post_save, sender=User)
def create_or_update_profile(sender, instance, created, **kwargs):
    if created:
        colors = ['#059669', '#10b981', '#2563eb', '#3b82f6', '#0891b2', '#d97706', '#f97316', '#dc2626', '#db2777', '#475569']
        Profile.objects.create(user=instance, avatar_color=random.choice(colors))
    else:
        if hasattr(instance, 'profile'):
            instance.profile.save()
