import csv
import io
from datetime import timedelta
from urllib.parse import urlencode

from django.db import transaction
from django.db.models import Count, Q, Sum
from django.core.paginator import Paginator
from django.http import JsonResponse
from django.shortcuts import render, redirect, get_object_or_404
from django.urls import reverse
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.utils import timezone
from .models import (
    Group,
    Match,
    Phase,
    PrizeRule,
    PunishmentAssignment,
    PunishmentRule,
    ScoringRule,
    Team,
    Tournament,
    TournamentMembership,
    TournamentTeam,
)
from .forms import MatchResultForm
from predictions.models import Prediction
from predictions.engine import settle_match
from .scoring_rules import active_rule_map, ensure_default_scoring_rules


def _get_active_tournament():
    return Tournament.objects.filter(is_active=True).first()


def _is_admin_user(user):
    return user.is_staff or (hasattr(user, 'profile') and user.profile.is_admin_or_super)


def _require_admin(request):
    if not _is_admin_user(request.user):
        messages.error(request, 'No tienes permisos para acceder a esta sección.')
        return False
    return True


def _can_play_tournament(user, tournament):
    return TournamentMembership.objects.filter(
        tournament=tournament,
        user=user,
        role='player',
        status='active',
    ).exists()


def _admin_context(**kwargs):
    ctx = {
        'admin_tournaments': Tournament.objects.all().order_by('-created_at'),
    }
    ctx.update(kwargs)
    return ctx


def _tournament_setup_checklist(tournament):
    has_groups = (not tournament.uses_group_stage) or tournament.groups.filter(is_enabled=True).exists()
    has_prizes = tournament.prize_rules.filter(is_enabled=True).exists() or bool(tournament.prize_distribution)
    active_phase = tournament.phases.filter(is_enabled=True, is_active=True).first()
    first_stage_ready = bool(active_phase and active_phase.matches.filter(is_enabled=True).exists())
    items = [
        ('Torneo creado', True, 'Datos base y código de invitación disponibles.'),
        ('Reglas configuradas', tournament.scoring_rules.filter(is_enabled=True).exists(), 'Define puntos antes de invitar jugadores.'),
        ('Equipos cargados', tournament.team_slots.filter(is_enabled=True).exists(), 'Carga CSV o crea equipos manualmente.'),
        ('Grupos listos', has_groups, 'Necesario solo si el formato usa grupos.'),
        ('Fases creadas', tournament.phases.filter(is_enabled=True).exists(), 'Activa al menos una jornada o fase.'),
        ('Partidos creados', Match.objects.filter(phase__tournament=tournament, is_enabled=True).exists(), 'Agrega calendario y cierres de apuesta.'),
        ('Participantes inscritos', tournament.memberships.filter(status='active').exists(), 'Comparte el código de invitación.'),
        ('Premios configurados', has_prizes, 'Registra distribución o acuerdos de premios.'),
        ('Primera jornada activa', first_stage_ready, 'Debe tener partidos visibles para jugadores.'),
    ]
    completed = sum(1 for _, done, _ in items if done)
    return {
        'items': [{'label': label, 'done': done, 'hint': hint} for label, done, hint in items],
        'completed': completed,
        'total': len(items),
        'percent': round(completed / len(items) * 100),
    }


def _paginate(request, queryset, per_page=25):
    paginator = Paginator(queryset, per_page)
    return paginator.get_page(request.GET.get('page'))


def _prediction_phase_url(phase, **params):
    base_url = reverse('tournament:my_predictions_phase', kwargs={'phase_id': phase.id})
    clean_params = {key: value for key, value in params.items() if value not in (None, '')}
    if clean_params:
        return f'{base_url}?{urlencode(clean_params)}'
    return base_url


@login_required
def home_view(request):
    """Smart entry point after login."""
    if _is_admin_user(request.user):
        return redirect('tournament:admin_dashboard')

    tournament = _get_active_tournament()
    if not tournament:
        return render(request, 'tournament/no_tournament.html')

    if not TournamentMembership.objects.filter(
        tournament=tournament,
        user=request.user,
        status='active',
    ).exists():
        return redirect('accounts:join_tournament')

    has_open_matches = Match.objects.filter(
        phase__tournament=tournament,
        phase__is_enabled=True,
        is_enabled=True,
        bet_closed_at__gt=timezone.now(),
    ).exists()
    if has_open_matches:
        return redirect('tournament:my_predictions')
    return redirect('leaderboard:general')


@login_required
def my_predictions_view(request, phase_id=None):
    """Show the prediction form for a phase (jornada)."""
    tournament = _get_active_tournament()
    if not tournament:
        return render(request, 'tournament/no_tournament.html')
    if not _can_play_tournament(request.user, tournament):
        messages.info(request, 'Tu usuario no está inscrito como jugador activo en este torneo.')
        if _is_admin_user(request.user):
            return redirect('tournament:admin_dashboard')
        return redirect('accounts:join_tournament')
    rule_map = active_rule_map(tournament)
    rule_codes = set(rule_map)

    phases = tournament.phases.filter(is_enabled=True)
    if phase_id:
        phase = get_object_or_404(Phase, pk=phase_id, tournament=tournament)
    else:
        phase = phases.filter(is_active=True).first() or phases.first()

    if not phase:
        return render(request, 'tournament/no_tournament.html', {'tournament': tournament})

    status_filter = request.GET.get('status', 'all')
    valid_filters = {'all', 'pending', 'open', 'closing', 'closed', 'settled'}
    if status_filter not in valid_filters:
        status_filter = 'all'
    page_size_options = [6, 12, 24]
    try:
        page_size = int(request.GET.get('per_page', page_size_options[0]))
    except (TypeError, ValueError):
        page_size = page_size_options[0]
    if page_size not in page_size_options:
        page_size = page_size_options[0]

    matches_qs = phase.matches.filter(is_enabled=True).select_related('team_a_ref', 'team_b_ref').order_by('kickoff')
    all_matches = list(matches_qs)
    now = timezone.now()

    # Handle POST (save predictions)
    if request.method == 'POST':
        saved_count = 0
        for match in all_matches:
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
                if 'both_score' in rule_codes:
                    pred.both_score = _parse_bool(request.POST.get(f'both_scores_{match.id}'))
                if 'line_2_5' in rule_codes:
                    pred.line_2_5 = request.POST.get(f'line_2_5_{match.id}') or None
                if 'first_scorer' in rule_codes:
                    pred.first_scorer = request.POST.get(f'first_scorer_{match.id}') or None
                if 'red_card' in rule_codes:
                    pred.red_card = _parse_bool(request.POST.get(f'red_card_{match.id}'))
                if 'clean_sheet' in rule_codes:
                    pred.clean_sheet = request.POST.get(f'clean_sheet_{match.id}') or None
                if 'penalty' in rule_codes:
                    pred.penalty = _parse_bool(request.POST.get(f'penalty_{match.id}'))
                if 'who_advances' in rule_codes:
                    pred.who_advances = request.POST.get(f'who_advances_{match.id}') or None
                try:
                    pred.save()
                    saved_count += 1
                except ValidationError:
                    messages.error(request, f'No se guardó {match.display_team_a()} vs {match.display_team_b()}: la apuesta ya está cerrada.')
        if saved_count:
            messages.success(request, f'Pronósticos guardados ({saved_count} partidos).')
        page = request.GET.get('page', '')
        return redirect(_prediction_phase_url(
            phase,
            saved=1,
            status=status_filter,
            per_page=page_size,
            page=page,
        ))

    # Build match list with prediction data
    match_rows = []
    any_writable = False
    predictions_by_match = {
        prediction.match_id: prediction
        for prediction in Prediction.objects.filter(
            user=request.user,
            match_id__in=[match.id for match in all_matches],
        )
    }
    summary = {
        'open': 0,
        'closing_soon': 0,
        'closed': 0,
        'settled': 0,
        'predicted': 0,
        'pending': 0,
        'total': len(all_matches),
    }
    for match in all_matches:
        readonly = match.is_bet_closed
        if not readonly:
            any_writable = True
        pred = predictions_by_match.get(match.id)
        has_score_prediction = pred and pred.a_goals is not None and pred.b_goals is not None
        closes_soon = False
        close_minutes = None
        if not readonly and match.bet_closed_at:
            close_delta = match.bet_closed_at - now
            close_minutes = max(0, int(close_delta.total_seconds() // 60))
            closes_soon = close_delta <= timedelta(hours=2)
        if match.is_settled:
            status_label = 'Liquidado'
            status_class = 'status-settled'
            summary['settled'] += 1
        elif readonly:
            status_label = 'Cerrado'
            status_class = 'status-closed'
            summary['closed'] += 1
        elif closes_soon:
            status_label = 'Cierra pronto'
            status_class = 'status-soon'
            summary['open'] += 1
            summary['closing_soon'] += 1
        else:
            status_label = 'Abierto'
            status_class = 'status-open'
            summary['open'] += 1
        if has_score_prediction:
            summary['predicted'] += 1
        elif not readonly:
            summary['pending'] += 1
        row = {
            'id': match.id,
            'team_a': match.display_team_a(),
            'team_b': match.display_team_b(),
            'kickoff': match.kickoff,
            'bet_close_at': match.bet_closed_at,
            'readonly': readonly,
            'can_view_others': match.is_bet_closed,
            'is_knockout': match.is_knockout or phase.is_knockout,
            'has_result': match.has_result,
            'is_settled': match.is_settled,
            'status_label': status_label,
            'status_class': status_class,
            'closes_soon': closes_soon,
            'close_minutes': close_minutes,
            'has_score_prediction': has_score_prediction,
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
        }
        row['show_for_filter'] = (
            status_filter == 'all' or
            (status_filter == 'pending' and not readonly and not has_score_prediction) or
            (status_filter == 'open' and not readonly) or
            (status_filter == 'closing' and closes_soon) or
            (status_filter == 'closed' and readonly and not match.is_settled) or
            (status_filter == 'settled' and match.is_settled)
        )
        match_rows.append(row)

    filtered_matches = [row for row in match_rows if row['show_for_filter']]
    page_obj = Paginator(filtered_matches, page_size).get_page(request.GET.get('page'))
    matches = list(page_obj.object_list)
    page_has_writable = any(not row['readonly'] for row in matches)
    filter_counts = {
        'all': summary['total'],
        'pending': summary['pending'],
        'open': summary['open'],
        'closing': summary['closing_soon'],
        'closed': summary['closed'],
        'settled': summary['settled'],
    }
    filter_specs = [
        ('all', 'Todos'),
        ('pending', 'Pendientes'),
        ('open', 'Abiertos'),
        ('closing', 'Cierran pronto'),
        ('closed', 'Cerrados'),
        ('settled', 'Liquidados'),
    ]
    filter_links = [
        {
            'key': key,
            'label': label,
            'count': filter_counts[key],
            'active': status_filter == key,
            'url': _prediction_phase_url(phase, status=key, per_page=page_size),
        }
        for key, label in filter_specs
    ]
    page_size_links = [
        {
            'value': option,
            'active': page_size == option,
            'url': _prediction_phase_url(phase, status=status_filter, per_page=option),
        }
        for option in page_size_options
    ]
    pagination = {
        'page_obj': page_obj,
        'total_filtered': page_obj.paginator.count,
        'start': page_obj.start_index() if page_obj.paginator.count else 0,
        'end': page_obj.end_index() if page_obj.paginator.count else 0,
        'prev_url': _prediction_phase_url(phase, status=status_filter, per_page=page_size, page=page_obj.previous_page_number()) if page_obj.has_previous() else '',
        'next_url': _prediction_phase_url(phase, status=status_filter, per_page=page_size, page=page_obj.next_page_number()) if page_obj.has_next() else '',
    }

    ctx = {
        'tournament': tournament,
        'phases': phases,
        'current_phase': phase,
        'stage_name': phase.name,
        'stage_desc': tournament.name,
        'bet_state': 'Jornada activa' if any_writable else 'Apuestas cerradas',
        'matches': matches,
        'any_writable': any_writable,
        'page_has_writable': page_has_writable,
        'summary': summary,
        'just_saved': request.GET.get('saved') == '1',
        'filter_links': filter_links,
        'page_size_links': page_size_links,
        'active_filter': status_filter,
        'page_size': page_size,
        'pagination': pagination,
        'rule_codes': rule_codes,
        'scoring_rules': rule_map,
    }
    return render(request, 'tournament/my_predictions.html', ctx)


@login_required
def match_rivals_view(request, match_id):
    """View other players' predictions for a match (only after bets close)."""
    match = get_object_or_404(Match, pk=match_id)
    if not (_is_admin_user(request.user) or TournamentMembership.objects.filter(
        tournament=match.phase.tournament,
        user=request.user,
        status='active',
    ).exists()):
        messages.error(request, 'No tienes permisos para ver los pronósticos de este partido.')
        return redirect('leaderboard:general')
    if not match.is_bet_closed:
        messages.warning(request, 'Las apuestas aún no han cerrado para este partido.')
        return redirect('tournament:my_predictions')
    
    order = ['-points', '-exact_score_hit', '-result_hit', 'user__first_name', 'user__username'] if match.is_settled else ['user__first_name', 'user__username']
    predictions = Prediction.objects.filter(match=match).select_related('user', 'user__profile').order_by(*order)
    own_prediction = None
    rival_predictions = []
    for prediction in predictions:
        prediction.score_badge = _score_badge(prediction, match)
        prediction.event_hit_count = _event_hit_count(prediction, match)
        if prediction.user_id == request.user.id:
            own_prediction = prediction
        else:
            rival_predictions.append(prediction)
    ctx = {
        'match': match,
        'own_prediction': own_prediction,
        'rival_predictions': rival_predictions,
    }
    return render(request, 'tournament/match_rivals.html', ctx)


def _score_badge(prediction, match):
    if not match.is_settled or not match.has_result:
        return ''
    if prediction.exact_score_hit:
        return 'Marcador exacto'
    if prediction.result_hit:
        pred_diff = prediction.a_goals - prediction.b_goals
        real_diff = match.result_a_goals - match.result_b_goals
        if pred_diff == real_diff:
            return 'Diferencia'
        return 'Resultado seco'
    return ''


def _event_hit_count(prediction, match):
    if not match.is_settled:
        return 0
    hits = 0
    checks = [
        ('both_score', 'result_both_score'),
        ('line_2_5', 'result_line_2_5'),
        ('first_scorer', 'result_first_scorer'),
        ('red_card', 'result_red_card'),
        ('clean_sheet', 'result_clean_sheet'),
        ('penalty', 'result_penalty'),
        ('who_advances', 'result_who_advances'),
    ]
    for pred_field, result_field in checks:
        pred_value = getattr(prediction, pred_field)
        result_value = getattr(match, result_field)
        if pred_value not in (None, '') and result_value not in (None, '') and pred_value == result_value:
            hits += 1
    return hits


@login_required
def enter_result_view(request, match_id):
    """Admin-only view to enter the real result of a match."""
    if not (request.user.is_staff or (hasattr(request.user, 'profile') and request.user.profile.is_admin_or_super)):
        messages.error(request, 'No tienes permisos para esta acción.')
        return redirect('leaderboard:general')
    
    match = get_object_or_404(Match, pk=match_id)
    rule_codes = set(active_rule_map(match.phase.tournament))
    if request.method == 'POST':
        form = MatchResultForm(request.POST, instance=match)
        if form.is_valid():
            match = form.save(commit=False)
            now = timezone.now()
            already_settled = match.is_settled
            match.result_entered_by = request.user
            match.result_entered_at = now
            match.is_settled = True
            match.settled_at = now
            match.save()
            # Calculate points for all predictions
            settled_count = settle_match(match)
            match.settled_prediction_count = settled_count
            match.save(update_fields=['settled_prediction_count'])
            verb = 'recalculados' if already_settled else 'liquidados'
            messages.success(request, f'Resultado guardado. {settled_count} pronósticos {verb}.')
            return redirect('tournament:admin_tournament_matches', tournament_id=match.phase.tournament_id)
    else:
        form = MatchResultForm(instance=match)
    return render(request, 'tournament/enter_result.html', {'match': match, 'form': form, 'rule_codes': rule_codes})


@login_required
def phase_list_view(request):
    """List all phases for the active tournament."""
    tournament = _get_active_tournament()
    if not tournament:
        return render(request, 'tournament/no_tournament.html')
    phases = tournament.phases.filter(is_enabled=True).prefetch_related('matches')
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
    """Operational admin dashboard. Detailed CRUDs live in dedicated module pages."""
    if not _require_admin(request):
        return redirect('leaderboard:general')

    now = timezone.now()
    upcoming_matches = Match.objects.filter(
        is_enabled=True,
        kickoff__gte=now,
    ).select_related('phase', 'phase__tournament').order_by('kickoff')[:6]
    pending_results = Match.objects.filter(
        is_enabled=True,
        kickoff__lt=now,
        is_settled=False,
    ).select_related('phase', 'phase__tournament').order_by('kickoff')[:6]
    ungrouped_slots = TournamentTeam.objects.filter(
        is_enabled=True,
        group__isnull=True,
    ).select_related('tournament', 'team')[:8]

    ctx = _admin_context(
        active_admin='dashboard',
        metrics={
            'active_tournaments': Tournament.objects.filter(is_active=True).count(),
            'teams': Team.objects.filter(is_enabled=True).count(),
            'open_matches': Match.objects.filter(is_enabled=True, is_settled=False).count(),
            'pending_punishments': PunishmentAssignment.objects.filter(status='pending').count(),
        },
        upcoming_matches=upcoming_matches,
        pending_results=pending_results,
        ungrouped_slots=ungrouped_slots,
    )
    return render(request, 'tournament/admin_dashboard.html', ctx)


@login_required
def admin_tournaments_view(request):
    if not _require_admin(request):
        return redirect('leaderboard:general')

    query = request.GET.get('q', '').strip()
    status = request.GET.get('status', '')
    tournaments = Tournament.objects.annotate(
        team_count=Count('team_slots', filter=Q(team_slots__is_enabled=True)),
        match_count=Count('phases__matches'),
        member_count=Count('memberships'),
    ).order_by('-created_at')
    if query:
        tournaments = tournaments.filter(Q(name__icontains=query) | Q(invite_code__icontains=query))
    if status == 'active':
        tournaments = tournaments.filter(is_active=True)
    elif status == 'inactive':
        tournaments = tournaments.filter(is_active=False)

    return render(request, 'tournament/admin_tournaments.html', _admin_context(
        active_admin='tournaments',
        tournaments=_paginate(request, tournaments),
        filters={'q': query, 'status': status},
    ))


@login_required
def admin_tournament_detail_view(request, tournament_id):
    if not _require_admin(request):
        return redirect('leaderboard:general')

    tournament = get_object_or_404(Tournament, pk=tournament_id)
    recent_matches = Match.objects.filter(phase__tournament=tournament).select_related('phase').order_by('-kickoff')[:5]
    ctx = _admin_context(
        active_admin='tournaments',
        tournament=tournament,
        active_tab='summary',
        team_count=tournament.team_slots.filter(is_enabled=True).count(),
        match_count=Match.objects.filter(phase__tournament=tournament).count(),
        member_count=tournament.memberships.count(),
        pending_results=Match.objects.filter(phase__tournament=tournament, is_settled=False, kickoff__lt=timezone.now()).count(),
        recent_matches=recent_matches,
        setup_checklist=_tournament_setup_checklist(tournament),
    )
    return render(request, 'tournament/admin_tournament_detail.html', ctx)


@login_required
def admin_tournament_teams_view(request, tournament_id):
    if not _require_admin(request):
        return redirect('leaderboard:general')

    tournament = get_object_or_404(Tournament, pk=tournament_id)
    slots = tournament.team_slots.filter(is_enabled=True).select_related('team', 'group').order_by('group__order', 'seed', 'team__name')
    groups = tournament.groups.filter(is_enabled=True).order_by('order', 'name')
    grouped_slots = []
    for group in groups:
        grouped_slots.append({'group': group, 'slots': [slot for slot in slots if slot.group_id == group.id]})
    ungrouped = [slot for slot in slots if slot.group_id is None]

    return render(request, 'tournament/admin_tournament_teams.html', _admin_context(
        active_admin='tournaments',
        tournament=tournament,
        active_tab='teams',
        groups=groups,
        grouped_slots=grouped_slots,
        ungrouped=ungrouped,
        total_slots=slots.count(),
    ))


@login_required
def admin_tournament_structure_view(request, tournament_id):
    if not _require_admin(request):
        return redirect('leaderboard:general')

    tournament = get_object_or_404(Tournament, pk=tournament_id)
    phases = tournament.phases.select_related('group').prefetch_related('matches').order_by('order')
    groups = tournament.groups.order_by('order', 'name')
    return render(request, 'tournament/admin_tournament_structure.html', _admin_context(
        active_admin='tournaments',
        tournament=tournament,
        active_tab='structure',
        phases=phases,
        groups=groups,
    ))


@login_required
def admin_create_group_view(request, tournament_id):
    if not _require_admin(request):
        return redirect('leaderboard:general')

    from .forms import GroupForm
    tournament = get_object_or_404(Tournament, pk=tournament_id)
    if request.method == 'POST':
        form = GroupForm(request.POST)
        if form.is_valid():
            group = form.save(commit=False)
            group.tournament = tournament
            group.save()
            messages.success(request, f'Grupo "{group.name}" creado.')
            return redirect('tournament:admin_tournament_structure', tournament_id=tournament.id)
    else:
        next_order = (tournament.groups.order_by('-order').values_list('order', flat=True).first() or 0) + 1
        form = GroupForm(initial={'order': next_order, 'is_enabled': True})

    return render(request, 'tournament/admin_form.html', _admin_context(
        form=form,
        title=f'Crear grupo en {tournament.name}',
        active_admin='tournaments',
        tournament=tournament,
    ))


@login_required
def admin_tournament_matches_view(request, tournament_id):
    if not _require_admin(request):
        return redirect('leaderboard:general')

    tournament = get_object_or_404(Tournament, pk=tournament_id)
    phase_id = request.GET.get('phase', '')
    matches = Match.objects.filter(phase__tournament=tournament).select_related('phase', 'group', 'team_a_ref', 'team_b_ref').order_by('kickoff')
    if phase_id:
        matches = matches.filter(phase_id=phase_id)
    return render(request, 'tournament/admin_tournament_matches.html', _admin_context(
        active_admin='tournaments',
        tournament=tournament,
        active_tab='matches',
        phases=tournament.phases.order_by('order'),
        matches=_paginate(request, matches),
        filters={'phase': phase_id},
    ))


@login_required
def admin_tournament_participants_view(request, tournament_id):
    if not _require_admin(request):
        return redirect('leaderboard:general')

    tournament = get_object_or_404(Tournament, pk=tournament_id)
    memberships = tournament.memberships.select_related('user', 'user__profile').order_by(
        'role',
        'user__username',
    )
    users_without_membership = User.objects.select_related('profile').exclude(
        tournament_memberships__tournament=tournament,
    ).order_by('username')[:80]

    return render(request, 'tournament/admin_tournament_participants.html', _admin_context(
        active_admin='tournaments',
        tournament=tournament,
        active_tab='participants',
        memberships=_paginate(request, memberships),
        users_without_membership=users_without_membership,
        participant_count=memberships.count(),
    ))


@login_required
def admin_tournament_scoring_view(request, tournament_id):
    if not _require_admin(request):
        return redirect('leaderboard:general')

    tournament = get_object_or_404(Tournament, pk=tournament_id)
    ensure_default_scoring_rules(tournament)
    rules = tournament.scoring_rules.order_by('order', 'label')

    return render(request, 'tournament/admin_tournament_scoring.html', _admin_context(
        active_admin='tournaments',
        tournament=tournament,
        active_tab='scoring',
        rules=rules,
    ))


@login_required
def admin_edit_scoring_rule_view(request, rule_id):
    if not _require_admin(request):
        return redirect('leaderboard:general')

    from .forms import ScoringRuleForm
    rule = get_object_or_404(ScoringRule, pk=rule_id)
    if request.method == 'POST':
        form = ScoringRuleForm(request.POST, instance=rule)
        if form.is_valid():
            form.save()
            messages.success(request, 'Criterio de puntuación actualizado.')
            return redirect('tournament:admin_tournament_scoring', tournament_id=rule.tournament_id)
    else:
        form = ScoringRuleForm(instance=rule)

    return render(request, 'tournament/admin_form.html', _admin_context(
        form=form,
        title=f'Editar criterio: {rule.label}',
        active_admin='tournaments',
        tournament=rule.tournament,
    ))


@login_required
def admin_results_view(request):
    if not _require_admin(request):
        return redirect('leaderboard:general')

    now = timezone.now()
    status = request.GET.get('status', 'closed')
    matches = Match.objects.select_related('phase', 'phase__tournament', 'team_a_ref', 'team_b_ref').order_by('-kickoff')
    if status == 'closing':
        matches = matches.filter(is_enabled=True, is_settled=False, bet_closed_at__gt=now, bet_closed_at__lte=now + timedelta(hours=2)).order_by('bet_closed_at')
    elif status == 'open':
        matches = matches.filter(is_enabled=True, is_settled=False, bet_closed_at__gt=now).order_by('bet_closed_at')
    elif status == 'closed':
        matches = matches.filter(is_enabled=True, is_settled=False, bet_closed_at__lte=now, result_a_goals__isnull=True).order_by('bet_closed_at')
    elif status == 'unsettled':
        matches = matches.filter(is_enabled=True, is_settled=False, result_a_goals__isnull=False, result_b_goals__isnull=False).order_by('kickoff')
    elif status == 'settled':
        matches = matches.filter(is_settled=True)
    elif status == 'all':
        pass
    else:
        status = 'closed'
        matches = matches.filter(is_enabled=True, is_settled=False, bet_closed_at__lte=now, result_a_goals__isnull=True).order_by('bet_closed_at')
    return render(request, 'tournament/admin_results.html', _admin_context(
        active_admin='results',
        matches=_paginate(request, matches),
        filters={'status': status},
    ))


@login_required
def admin_users_view(request):
    if not _require_admin(request):
        return redirect('leaderboard:general')

    query = request.GET.get('q', '').strip()
    role = request.GET.get('role', '')
    users = User.objects.select_related('profile').prefetch_related('tournament_memberships').order_by('username')
    if query:
        users = users.filter(
            Q(username__icontains=query) |
            Q(email__icontains=query) |
            Q(first_name__icontains=query) |
            Q(last_name__icontains=query)
        )
    if role:
        users = users.filter(profile__role=role)

    return render(request, 'tournament/admin_users.html', _admin_context(
        active_admin='users',
        users=_paginate(request, users),
        filters={'q': query, 'role': role},
    ))


@login_required
def admin_finance_view(request):
    if not _require_admin(request):
        return redirect('leaderboard:general')

    tournaments = Tournament.objects.annotate(
        paid_members=Count('memberships', filter=Q(memberships__entry_paid=True)),
        expected_members=Count('memberships'),
        paid_total=Sum('memberships__contribution_amount', filter=Q(memberships__entry_paid=True)),
    ).order_by('-created_at')
    memberships = TournamentMembership.objects.select_related('tournament', 'user').order_by('-joined_at')
    return render(request, 'tournament/admin_finance.html', _admin_context(
        active_admin='finance',
        tournaments=_paginate(request, tournaments),
        memberships=memberships[:25],
    ))


@login_required
def admin_punishments_view(request):
    if not _require_admin(request):
        return redirect('leaderboard:general')

    rules = PunishmentRule.objects.select_related('tournament', 'phase', 'match').order_by('-created_at')
    assignments = PunishmentAssignment.objects.select_related('rule', 'rule__tournament', 'user').order_by('-assigned_at')
    return render(request, 'tournament/admin_punishments.html', _admin_context(
        active_admin='punishments',
        rules=_paginate(request, rules),
        assignments=assignments[:25],
    ))


@login_required
def admin_create_tournament_view(request):
    if not _require_admin(request):
        return redirect('leaderboard:general')
    
    from .forms import TournamentForm
    if request.method == 'POST':
        form = TournamentForm(request.POST)
        if form.is_valid():
            tournament = form.save()
            messages.success(request, 'Torneo creado exitosamente.')
            return redirect('tournament:admin_tournament_detail', tournament_id=tournament.id)
    else:
        form = TournamentForm()
    return render(request, 'tournament/admin_form.html', _admin_context(form=form, title='Crear Torneo', active_admin='tournaments'))


@login_required
def admin_edit_tournament_view(request, tournament_id):
    if not _require_admin(request):
        return redirect('leaderboard:general')

    from .forms import TournamentForm
    tournament = get_object_or_404(Tournament, pk=tournament_id)
    if request.method == 'POST':
        form = TournamentForm(request.POST, instance=tournament)
        if form.is_valid():
            form.save()
            messages.success(request, 'Torneo actualizado.')
            return redirect('tournament:admin_tournament_detail', tournament_id=tournament.id)
    else:
        form = TournamentForm(instance=tournament)
    return render(request, 'tournament/admin_form.html', _admin_context(
        form=form,
        title=f'Editar {tournament.name}',
        active_admin='tournaments',
        tournament=tournament,
    ))


@login_required
def admin_toggle_tournament_view(request, tournament_id):
    if not _require_admin(request):
        return redirect('leaderboard:general')
    tournament = get_object_or_404(Tournament, pk=tournament_id)
    tournament.is_active = not tournament.is_active
    tournament.save(update_fields=['is_active', 'disabled_at'])
    messages.success(request, 'Estado del torneo actualizado.')
    return redirect('tournament:admin_tournaments')


@login_required
def admin_create_phase_view(request):
    if not _require_admin(request):
        return redirect('leaderboard:general')
    
    from .forms import PhaseForm
    tournament = None
    tournament_id = request.POST.get('tournament') if request.method == 'POST' else request.GET.get('tournament')
    if tournament_id:
        tournament = get_object_or_404(Tournament, pk=tournament_id)
    if request.method == 'POST':
        form = PhaseForm(request.POST, tournament=tournament)
        if form.is_valid():
            form.save()
            messages.success(request, 'Fase/Jornada creada exitosamente.')
            return redirect('tournament:admin_tournament_structure', tournament_id=form.cleaned_data['tournament'].id)
    else:
        initial = {}
        if tournament:
            initial['tournament'] = tournament
        form = PhaseForm(initial=initial, tournament=tournament)
    return render(request, 'tournament/admin_form.html', _admin_context(
        form=form,
        title='Crear Fase / Jornada',
        active_admin='tournaments',
        tournament=tournament,
    ))


@login_required
def admin_edit_phase_view(request, phase_id):
    if not _require_admin(request):
        return redirect('leaderboard:general')
    from .forms import PhaseForm
    phase = get_object_or_404(Phase, pk=phase_id)
    if request.method == 'POST':
        form = PhaseForm(request.POST, instance=phase)
        if form.is_valid():
            form.save()
            messages.success(request, 'Fase/Jornada actualizada.')
            return redirect('tournament:admin_tournament_structure', tournament_id=phase.tournament_id)
    else:
        form = PhaseForm(instance=phase, tournament=phase.tournament)
    return render(request, 'tournament/admin_form.html', _admin_context(form=form, title=f'Editar {phase.name}', active_admin='tournaments', tournament=phase.tournament))


@login_required
def admin_toggle_phase_view(request, phase_id):
    if not _require_admin(request):
        return redirect('leaderboard:general')
    phase = get_object_or_404(Phase, pk=phase_id)
    phase.is_enabled = not phase.is_enabled
    if not phase.is_enabled:
        phase.is_active = False
    phase.save(update_fields=['is_enabled', 'is_active', 'disabled_at'])
    messages.success(request, 'Estado de la fase actualizado.')
    return redirect('tournament:admin_tournament_structure', tournament_id=phase.tournament_id)


@login_required
def admin_create_match_view(request):
    if not _require_admin(request):
        return redirect('leaderboard:general')
    
    from .forms import MatchForm
    tournament = None
    tournament_id = request.GET.get('tournament')
    phase_id = request.POST.get('phase') if request.method == 'POST' else request.GET.get('phase')
    if tournament_id:
        tournament = get_object_or_404(Tournament, pk=tournament_id)
    if tournament is None and phase_id:
        phase = get_object_or_404(Phase.objects.select_related('tournament'), pk=phase_id)
        tournament = phase.tournament
    if request.method == 'POST':
        form = MatchForm(request.POST, tournament=tournament)
        if form.is_valid():
            form.save()
            messages.success(request, 'Partido creado exitosamente.')
            return redirect('tournament:admin_tournament_matches', tournament_id=form.cleaned_data['phase'].tournament_id)
    else:
        initial = {}
        if phase_id:
            initial['phase'] = phase_id
        form = MatchForm(initial=initial, tournament=tournament)
    return render(request, 'tournament/admin_form.html', _admin_context(form=form, title='Crear Partido', active_admin='tournaments', tournament=tournament))


@login_required
def admin_edit_match_view(request, match_id):
    if not _require_admin(request):
        return redirect('leaderboard:general')
    from .forms import MatchForm
    match = get_object_or_404(Match, pk=match_id)
    if request.method == 'POST':
        form = MatchForm(request.POST, instance=match, tournament=match.phase.tournament)
        if form.is_valid():
            form.save()
            messages.success(request, 'Partido actualizado.')
            return redirect('tournament:admin_tournament_matches', tournament_id=match.phase.tournament_id)
    else:
        form = MatchForm(instance=match, tournament=match.phase.tournament)
    return render(request, 'tournament/admin_form.html', _admin_context(form=form, title=f'Editar {match.display_team_a()} vs {match.display_team_b()}', active_admin='tournaments', tournament=match.phase.tournament))


@login_required
def admin_toggle_match_view(request, match_id):
    if not _require_admin(request):
        return redirect('leaderboard:general')
    match = get_object_or_404(Match, pk=match_id)
    match.is_enabled = not match.is_enabled
    match.save(update_fields=['is_enabled', 'disabled_at'])
    messages.success(request, 'Estado del partido actualizado.')
    return redirect('tournament:admin_tournament_matches', tournament_id=match.phase.tournament_id)


@login_required
def admin_create_team_view(request):
    if not _require_admin(request):
        return redirect('leaderboard:general')

    from .forms import TeamForm
    tournament = None
    tournament_id = request.POST.get('tournament') if request.method == 'POST' else request.GET.get('tournament')
    if tournament_id:
        tournament = get_object_or_404(Tournament, pk=tournament_id)
    if request.method == 'POST':
        form = TeamForm(request.POST, tournament=tournament)
        if form.is_valid():
            team = form.save()
            tournament = form.cleaned_data.get('tournament')
            group = form.cleaned_data.get('group')
            if tournament:
                TournamentTeam.objects.update_or_create(
                    tournament=tournament,
                    team=team,
                    defaults={
                        'group': group,
                        'canvas_lane': group.name if group else '',
                        'is_enabled': True,
                    },
                )
                messages.success(request, f'Equipo creado y asociado a {tournament.name}.')
                return redirect('tournament:admin_tournament_teams', tournament_id=tournament.id)
            messages.success(request, 'Equipo creado exitosamente.')
            return redirect('tournament:admin_tournaments')
    else:
        form = TeamForm(tournament=tournament)
    return render(request, 'tournament/admin_form.html', _admin_context(
        form=form,
        title='Crear Selección / Equipo',
        active_admin='tournaments',
        tournament=tournament,
    ))


@login_required
def admin_edit_team_view(request, team_id):
    if not _require_admin(request):
        return redirect('leaderboard:general')
    from .forms import TeamForm
    team = get_object_or_404(Team, pk=team_id)
    if request.method == 'POST':
        form = TeamForm(request.POST, instance=team)
        if form.is_valid():
            form.save()
            messages.success(request, 'Equipo actualizado.')
            return redirect('tournament:admin_tournaments')
    else:
        form = TeamForm(instance=team)
    return render(request, 'tournament/admin_form.html', _admin_context(form=form, title=f'Editar {team.name}', active_admin='tournaments'))


@login_required
def admin_upload_teams_view(request):
    if not _require_admin(request):
        return redirect('leaderboard:general')

    from .forms import TeamCSVUploadForm

    result = None
    if request.method == 'POST':
        form = TeamCSVUploadForm(request.POST, request.FILES)
        if form.is_valid():
            result = _import_teams_csv(
                tournament=form.cleaned_data['tournament'],
                csv_file=form.cleaned_data['csv_file'],
                replace_existing=form.cleaned_data['replace_existing'],
            )
            if result['errors']:
                messages.error(request, f'Importación parcial: {len(result["errors"])} filas con error.')
            else:
                messages.success(
                    request,
                    f'CSV importado: {result["created"]} equipos creados, {result["updated"]} actualizados, {result["linked"]} asociados.',
                )
    else:
        form = TeamCSVUploadForm(initial={'tournament': request.GET.get('tournament')})

    return render(request, 'tournament/upload_teams.html', _admin_context(form=form, result=result, active_admin='tournaments'))


@login_required
def admin_move_team_slot_view(request, slot_id):
    if not (request.user.is_staff or (hasattr(request.user, 'profile') and request.user.profile.is_admin_or_super)):
        return JsonResponse({'ok': False, 'error': 'Sin permisos.'}, status=403)
    if request.method != 'POST':
        return JsonResponse({'ok': False, 'error': 'Método no permitido.'}, status=405)

    slot = get_object_or_404(TournamentTeam, pk=slot_id)
    group_id = request.POST.get('group_id')
    canvas_x = request.POST.get('canvas_x')
    canvas_y = request.POST.get('canvas_y')

    if group_id:
        group = get_object_or_404(Group, pk=group_id, tournament=slot.tournament)
    else:
        group = None

    slot.group = group
    slot.canvas_lane = group.name if group else ''
    if canvas_x:
        slot.canvas_x = canvas_x
    if canvas_y:
        slot.canvas_y = canvas_y
    slot.save(update_fields=['group', 'canvas_lane', 'canvas_x', 'canvas_y'])
    return JsonResponse({'ok': True, 'group': group.name if group else ''})


def _import_teams_csv(tournament, csv_file, replace_existing=False):
    raw = csv_file.read().decode('utf-8-sig')
    reader = csv.DictReader(io.StringIO(raw))
    result = {
        'created': 0,
        'updated': 0,
        'linked': 0,
        'groups': 0,
        'errors': [],
    }

    if not reader.fieldnames:
        result['errors'].append('El archivo no tiene encabezados.')
        return result

    normalized_fields = {field.strip().lower(): field for field in reader.fieldnames if field}
    if 'name' not in normalized_fields:
        result['errors'].append('Falta la columna obligatoria "name".')
        return result

    with transaction.atomic():
        if replace_existing:
            tournament.team_slots.update(is_enabled=False)

        for index, row in enumerate(reader, start=2):
            row = {key.strip().lower(): (value or '').strip() for key, value in row.items() if key}
            name = row.get('name', '')
            if not name:
                result['errors'].append(f'Fila {index}: name es obligatorio.')
                continue

            seed = None
            seed_value = row.get('seed', '')
            if seed_value:
                try:
                    seed = int(seed_value)
                except ValueError:
                    result['errors'].append(f'Fila {index}: seed debe ser numérico.')
                    continue

            slot = tournament.team_slots.filter(team__name__iexact=name).select_related('team').first()
            if slot:
                team = slot.team
                created = False
                team.name = name
                team.short_name = row.get('short_name', '') or name[:24]
                team.code = row.get('code', '')[:8]
                team.country = row.get('country', '')
                team.is_enabled = True
                team.deleted_at = None
                team.save(update_fields=['name', 'short_name', 'code', 'country', 'is_enabled', 'deleted_at'])
            else:
                team = Team.objects.create(
                    name=name,
                    short_name=row.get('short_name', '') or name[:24],
                    code=row.get('code', '')[:8],
                    country=row.get('country', ''),
                    is_enabled=True,
                    deleted_at=None,
                )
                created = True
            result['created' if created else 'updated'] += 1

            group = None
            group_name = row.get('group', '')
            if group_name:
                group, group_created = Group.objects.get_or_create(
                    tournament=tournament,
                    name=group_name,
                    defaults={'order': tournament.groups.count() + 1},
                )
                if group_created:
                    result['groups'] += 1

            slot, _ = TournamentTeam.objects.update_or_create(
                tournament=tournament,
                team=team,
                defaults={
                    'group': group,
                    'seed': seed,
                    'canvas_lane': group.name if group else '',
                    'is_enabled': True,
                },
            )
            if slot:
                result['linked'] += 1

    return result
