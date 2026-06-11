from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.utils import timezone
from .models import Tournament, Phase, Match
from .forms import MatchResultForm
from predictions.models import Prediction
from predictions.engine import settle_match


def _get_active_tournament():
    return Tournament.objects.filter(is_active=True).first()


@login_required
def my_predictions_view(request, phase_id=None):
    """Show the prediction form for a phase (jornada)."""
    tournament = _get_active_tournament()
    if not tournament:
        return render(request, 'tournament/no_tournament.html')

    phases = tournament.phases.all()
    if phase_id:
        phase = get_object_or_404(Phase, pk=phase_id, tournament=tournament)
    else:
        phase = phases.filter(is_active=True).first() or phases.first()

    if not phase:
        return render(request, 'tournament/no_tournament.html', {'tournament': tournament})

    matches_qs = phase.matches.all()
    now = timezone.now()

    # Handle POST (save predictions)
    if request.method == 'POST':
        saved_count = 0
        for match in matches_qs:
            if match.is_bet_closed:
                continue
            pred, _ = Prediction.objects.get_or_create(user=request.user, match=match)
            # Score fields
            a_goals = request.POST.get(f'a_goals_{match.id}')
            b_goals = request.POST.get(f'b_goals_{match.id}')
            
            # Save predictions only if inputs are provided
            if a_goals not in (None, '') and b_goals not in (None, ''):
                pred.a_goals = int(a_goals)
                pred.b_goals = int(b_goals)
                # Boolean / choice fields
                pred.both_score = _parse_bool(request.POST.get(f'both_scores_{match.id}'))
                pred.line_2_5 = request.POST.get(f'line_2_5_{match.id}') or None
                pred.first_scorer = request.POST.get(f'first_scorer_{match.id}') or None
                pred.red_card = _parse_bool(request.POST.get(f'red_card_{match.id}'))
                pred.clean_sheet = request.POST.get(f'clean_sheet_{match.id}') or None
                pred.penalty = _parse_bool(request.POST.get(f'penalty_{match.id}'))
                pred.who_advances = request.POST.get(f'who_advances_{match.id}') or None
                pred.save()
                saved_count += 1
        if saved_count:
            messages.success(request, f'Pronósticos guardados ({saved_count} partidos).')
        return redirect('tournament:my_predictions_phase', phase_id=phase.id)

    # Build match list with prediction data
    matches = []
    any_writable = False
    for match in matches_qs:
        readonly = match.is_bet_closed
        if not readonly:
            any_writable = True
        try:
            pred = Prediction.objects.get(user=request.user, match=match)
        except Prediction.DoesNotExist:
            pred = None
        matches.append({
            'id': match.id,
            'team_a': match.team_a,
            'team_b': match.team_b,
            'kickoff': match.kickoff,
            'bet_close_at': match.bet_closed_at,
            'readonly': readonly,
            'can_view_others': match.is_bet_closed,
            'is_knockout': match.is_knockout or phase.is_knockout,
            'has_result': match.has_result,
            'result_a': match.result_a_goals,
            'result_b': match.result_b_goals,
            'pred': {
                'a_goals': pred.a_goals if pred else None,
                'b_goals': pred.b_goals if pred else None,
                'both_scores': pred.both_score if pred else None,
                'line_2_5': pred.line_2_5 if pred else None,
                'first_scorer': pred.first_scorer if pred else None,
                'red_card': pred.red_card if pred else None,
                'clean_sheet': pred.clean_sheet if pred else None,
                'penalty': pred.penalty if pred else None,
                'who_advances': pred.who_advances if pred else None,
                'points': pred.points if pred else 0,
            },
        })

    ctx = {
        'tournament': tournament,
        'phases': phases,
        'current_phase': phase,
        'stage_name': phase.name,
        'stage_desc': tournament.name,
        'bet_state': 'Jornada activa' if any_writable else 'Apuestas cerradas',
        'matches': matches,
        'any_writable': any_writable,
    }
    return render(request, 'tournament/my_predictions.html', ctx)


@login_required
def match_rivals_view(request, match_id):
    """View other players' predictions for a match (only after bets close)."""
    match = get_object_or_404(Match, pk=match_id)
    if not match.is_bet_closed:
        messages.warning(request, 'Las apuestas aún no han cerrado para este partido.')
        return redirect('tournament:my_predictions')
    
    predictions = Prediction.objects.filter(match=match).select_related('user')
    ctx = {
        'match': match,
        'predictions': predictions,
    }
    return render(request, 'tournament/match_rivals.html', ctx)


@login_required
def enter_result_view(request, match_id):
    """Admin-only view to enter the real result of a match."""
    if not (request.user.is_staff or (hasattr(request.user, 'profile') and request.user.profile.is_admin_or_super)):
        messages.error(request, 'No tienes permisos para esta acción.')
        return redirect('leaderboard:general')
    
    match = get_object_or_404(Match, pk=match_id)
    if request.method == 'POST':
        form = MatchResultForm(request.POST, instance=match)
        if form.is_valid():
            match = form.save(commit=False)
            match.is_settled = True
            match.settled_at = timezone.now()
            match.save()
            # Calculate points for all predictions
            settled_count = settle_match(match)
            messages.success(request, f'Resultado guardado. {settled_count} pronósticos liquidados.')
            return redirect('tournament:my_predictions_phase', phase_id=match.phase.id)
    else:
        form = MatchResultForm(instance=match)
    return render(request, 'tournament/enter_result.html', {'match': match, 'form': form})


@login_required
def phase_list_view(request):
    """List all phases for the active tournament."""
    tournament = _get_active_tournament()
    if not tournament:
        return render(request, 'tournament/no_tournament.html')
    phases = tournament.phases.all().prefetch_related('matches')
    ctx = {'tournament': tournament, 'phases': phases}
    return render(request, 'tournament/phase_list.html', ctx)


def _parse_bool(val):
    """Parse a string bool from form select."""
    if val == 'true':
        return True
    elif val == 'false':
        return False
    return None


@login_required
def admin_dashboard_view(request):
    """Dashboard view for managing tournaments, phases, and matches from the app UI."""
    if not (request.user.is_staff or (hasattr(request.user, 'profile') and request.user.profile.is_admin_or_super)):
        messages.error(request, 'No tienes permisos para acceder a esta sección.')
        return redirect('leaderboard:general')
    
    tournaments = Tournament.objects.all()
    phases = Phase.objects.all().select_related('tournament')
    matches = Match.objects.all().select_related('phase', 'phase__tournament').order_by('-kickoff')
    
    ctx = {
        'tournaments': tournaments,
        'phases': phases,
        'matches': matches,
    }
    return render(request, 'tournament/admin_dashboard.html', ctx)


@login_required
def admin_create_tournament_view(request):
    if not (request.user.is_staff or (hasattr(request.user, 'profile') and request.user.profile.is_admin_or_super)):
        messages.error(request, 'No tienes permisos para esta acción.')
        return redirect('leaderboard:general')
    
    from .forms import TournamentForm
    if request.method == 'POST':
        form = TournamentForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, 'Torneo creado exitosamente.')
            return redirect('tournament:admin_dashboard')
    else:
        form = TournamentForm()
    return render(request, 'tournament/admin_form.html', {'form': form, 'title': 'Crear Torneo'})


@login_required
def admin_create_phase_view(request):
    if not (request.user.is_staff or (hasattr(request.user, 'profile') and request.user.profile.is_admin_or_super)):
        messages.error(request, 'No tienes permisos para esta acción.')
        return redirect('leaderboard:general')
    
    from .forms import PhaseForm
    if request.method == 'POST':
        form = PhaseForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, 'Fase/Jornada creada exitosamente.')
            return redirect('tournament:admin_dashboard')
    else:
        form = PhaseForm()
    return render(request, 'tournament/admin_form.html', {'form': form, 'title': 'Crear Fase / Jornada'})


@login_required
def admin_create_match_view(request):
    if not (request.user.is_staff or (hasattr(request.user, 'profile') and request.user.profile.is_admin_or_super)):
        messages.error(request, 'No tienes permisos para esta acción.')
        return redirect('leaderboard:general')
    
    from .forms import MatchForm
    if request.method == 'POST':
        form = MatchForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, 'Partido creado exitosamente.')
            return redirect('tournament:admin_dashboard')
    else:
        form = MatchForm()
    return render(request, 'tournament/admin_form.html', {'form': form, 'title': 'Crear Partido'})

