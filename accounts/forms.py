from django import forms
from django.contrib.auth.models import User
from django.utils import timezone
from .models import InvitationCode

class LoginForm(forms.Form):
    email = forms.EmailField(label='Email', widget=forms.EmailInput(attrs={'placeholder': 'tu@email.com'}))
    password = forms.CharField(label='Contraseña', widget=forms.PasswordInput)


class RegisterForm(forms.Form):
    first_name = forms.CharField(label='Nombre', max_length=80)
    email = forms.EmailField(label='Email')
    password1 = forms.CharField(label='Contraseña', widget=forms.PasswordInput)
    password2 = forms.CharField(label='Repetir contraseña', widget=forms.PasswordInput)
    invitation_code = forms.CharField(label='Código de invitación', max_length=12)

    def clean_email(self):
        email = self.cleaned_data['email']
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError('Ya existe una cuenta con este email.')
        return email

    def clean_invitation_code(self):
        code = self.cleaned_data['invitation_code'].strip().upper()
        try:
            inv = InvitationCode.objects.get(code__iexact=code, is_active=True, used_by__isnull=True)
        except InvitationCode.DoesNotExist:
            raise forms.ValidationError('Código de invitación inválido o ya utilizado.')
        self._invitation = inv
        return code

    def clean(self):
        cleaned = super().clean()
        p1 = cleaned.get('password1')
        p2 = cleaned.get('password2')
        if p1 and p2 and p1 != p2:
            self.add_error('password2', 'Las contraseñas no coinciden.')
        return cleaned

    def save(self):
        data = self.cleaned_data
        username = data['email'].split('@')[0] + str(User.objects.count())
        user = User.objects.create_user(
            username=username,
            email=data['email'],
            password=data['password1'],
            first_name=data['first_name'],
        )
        # Mark invitation as used
        self._invitation.used_by = user
        self._invitation.used_at = timezone.now()
        self._invitation.is_active = False
        self._invitation.save()
        return user
