from django.shortcuts import render, redirect
from django.contrib.auth.decorators import login_required
from django.contrib.auth import authenticate, login, logout
from django.contrib import messages
from django.utils.http import url_has_allowed_host_and_scheme
from .forms import JoinTournamentForm, LoginForm, RegisterForm
from tournament.models import TournamentMembership


def login_view(request):
    if request.user.is_authenticated:
        return redirect('tournament:home')
    if request.method == 'POST':
        form = LoginForm(request.POST)
        if form.is_valid():
            user = authenticate(
                request,
                email=form.cleaned_data['email'],
                password=form.cleaned_data['password'],
            )
            if user is not None:
                login(request, user)
                messages.success(request, f'¡Bienvenido, {user.get_full_name() or user.username}!')
                next_url = request.GET.get('next')
                # Avoid redirection loops or external domains if next is invalid
                if next_url == 'accounts:login' or next_url == '/accounts/login/':
                    next_url = None
                if next_url and url_has_allowed_host_and_scheme(next_url, allowed_hosts={request.get_host()}):
                    return redirect(next_url)
                return redirect('tournament:home')
            else:
                messages.error(request, 'Email o contraseña incorrectos.')
    else:
        form = LoginForm()
    return render(request, 'accounts/login.html', {'form': form})


def register_view(request):
    if request.user.is_authenticated:
        return redirect('tournament:home')
    if request.method == 'POST':
        form = RegisterForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user, backend='accounts.backends.EmailBackend')
            messages.success(request, '¡Cuenta creada exitosamente! Bienvenido a PROGNO.')
            return redirect('tournament:home')
    else:
        form = RegisterForm()
    return render(request, 'accounts/register.html', {'form': form})


@login_required
def join_tournament_view(request):
    if request.method == 'POST':
        form = JoinTournamentForm(request.POST)
        if form.is_valid():
            tournament = form.tournament
            membership, created = TournamentMembership.objects.get_or_create(
                tournament=tournament,
                user=request.user,
                defaults={
                    'role': 'player',
                    'status': 'active',
                    'entry_paid': False,
                    'contribution_amount': tournament.entry_fee,
                },
            )
            if created:
                messages.success(request, f'Te uniste a {tournament.name}. Ya puedes jugar la quiniela.')
            elif membership.status != 'active':
                membership.status = 'active'
                membership.role = 'player'
                membership.save(update_fields=['status', 'role'])
                messages.success(request, f'Tu inscripción a {tournament.name} fue reactivada.')
            else:
                messages.info(request, f'Ya estás inscrito en {tournament.name}.')
            return redirect('tournament:my_predictions')
    else:
        form = JoinTournamentForm()
    return render(request, 'accounts/join_tournament.html', {'form': form})


def logout_view(request):
    logout(request)
    messages.info(request, 'Has cerrado sesión.')
    return redirect('accounts:login')
