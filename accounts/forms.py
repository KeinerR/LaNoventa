from django import forms
from django.contrib.auth.models import User
from django.utils import timezone
from .models import InvitationCode
from tournament.models import Tournament, TournamentMembership

class LoginForm(forms.Form):
    email = forms.EmailField(label='Email', widget=forms.EmailInput(attrs={'placeholder': 'tu@email.com'}))
    password = forms.CharField(label='Contraseña', widget=forms.PasswordInput)


class RegisterForm(forms.Form):
    first_name = forms.CharField(label='Nombre', max_length=80)
    email = forms.EmailField(label='Email')
    password1 = forms.CharField(label='Contraseña', widget=forms.PasswordInput)
    password2 = forms.CharField(label='Repetir contraseña', widget=forms.PasswordInput)
    invitation_code = forms.CharField(label='Código de invitación o torneo', max_length=12)

    def clean_email(self):
        email = self.cleaned_data['email']
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError('Ya existe una cuenta con este email.')
        return email

    def clean_invitation_code(self):
        code = self.cleaned_data['invitation_code'].strip().upper()
        self._invitation = None
        self._tournament = Tournament.objects.filter(invite_code__iexact=code, is_active=True).first()
        if self._tournament:
            return code
        try:
            self._invitation = InvitationCode.objects.get(code__iexact=code, is_active=True, used_by__isnull=True)
        except InvitationCode.DoesNotExist:
            raise forms.ValidationError('Código inválido o ya utilizado.')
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
        if self._invitation:
            self._invitation.used_by = user
            self._invitation.used_at = timezone.now()
            self._invitation.is_active = False
            self._invitation.save()
        if self._tournament:
            TournamentMembership.objects.get_or_create(
                tournament=self._tournament,
                user=user,
                defaults={
                    'role': 'player',
                    'status': 'active',
                    'entry_paid': False,
                    'contribution_amount': self._tournament.entry_fee,
                },
            )
        return user


class JoinTournamentForm(forms.Form):
    invite_code = forms.CharField(label='Código del torneo', max_length=12)

    def clean_invite_code(self):
        code = self.cleaned_data['invite_code'].strip().upper()
        tournament = Tournament.objects.filter(invite_code__iexact=code, is_active=True).first()
        if not tournament:
            raise forms.ValidationError('No existe un torneo activo con ese código.')
        self.tournament = tournament
        return code
