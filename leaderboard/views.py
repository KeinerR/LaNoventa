from django.shortcuts import render, get_object_or_404
from django.shortcuts import redirect
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.contrib.auth.models import User
from django.db.models import Sum, Count, Q, Case, When, IntegerField, BooleanField
from django.core.paginator import Paginator
from django.utils.dateparse import parse_date
from predictions.models import Prediction
from tournament.models import Tournament, Phase, TournamentMembership


def _get_active_tournament():
    return Tournament.objects.filter(is_active=True).first()


def _is_admin_user(user):
    return user.is_staff or (hasattr(user, 'profile') and user.profile.is_admin_or_super)


def _can_view_tournament_table(user, tournament):
    if _is_admin_user(user):
        return True
    if not tournament:
        return False
    return TournamentMembership.objects.filter(tournament=tournament, user=user, status='active').exists()


def _paginate(request, rows, per_page=25):
    return Paginator(rows, per_page).get_page(request.GET.get('page'))


@login_required
def general_view(request):
    """General leaderboard: accumulated ranking across all phases."""
    tournaments = Tournament.objects.all()
    tournament_id = request.GET.get('tournament')
    date_from = parse_date(request.GET.get('from') or '')
    date_to = parse_date(request.GET.get('to') or '')
    year = request.GET.get('year') or ''

    if tournament_id:
        tournament = get_object_or_404(Tournament, pk=tournament_id)
    else:
        tournament = _get_active_tournament()

    if not _can_view_tournament_table(request.user, tournament):
        messages.error(request, 'No tienes permisos para ver la tabla de este torneo.')
        return redirect('tournament:admin_dashboard' if _is_admin_user(request.user) else 'accounts:join_tournament')

    rows = _build_ranking(tournament=tournament, date_from=date_from, date_to=date_to, year=year)
    page_obj = _paginate(request, rows)

    phases = []
    if tournament:
        phases = tournament.phases.all()

    ctx = {
        'rows': page_obj,
        'tournament': tournament,
        'tournaments': tournaments,
        'phases': phases,
        'current_phase': None,
        'filters': {
            'tournament': str(tournament.id) if tournament else '',
            'from': request.GET.get('from', ''),
            'to': request.GET.get('to', ''),
            'year': year,
        },
    }
    return render(request, 'leaderboard/general.html', ctx)


@login_required
def phase_view(request, phase_id):
    """Leaderboard for a specific phase/jornada."""
    phase = get_object_or_404(Phase, pk=phase_id)
    tournament = phase.tournament
    if not _can_view_tournament_table(request.user, tournament):
        messages.error(request, 'No tienes permisos para ver la tabla de este torneo.')
        return redirect('tournament:admin_dashboard' if _is_admin_user(request.user) else 'accounts:join_tournament')
    rows = _build_ranking(phase=phase)
    page_obj = _paginate(request, rows)
    phases = tournament.phases.all()

    ctx = {
        'rows': page_obj,
        'tournament': tournament,
        'phases': phases,
        'current_phase': phase,
    }
    return render(request, 'leaderboard/general.html', ctx)


@login_required
def player_detail_view(request, user_id):
    """Detailed stats for a single player."""
    player = get_object_or_404(User, pk=user_id)
    tournament = _get_active_tournament()
    if not (_is_admin_user(request.user) or request.user.id == player.id):
        messages.error(request, 'No tienes permisos para ver el detalle de este jugador.')
        return redirect('leaderboard:general')

    preds = Prediction.objects.filter(user=player, match__is_settled=True)
    if tournament:
        preds = preds.filter(match__phase__tournament=tournament)

    total_preds = preds.count()
    total_points = preds.aggregate(s=Sum('points'))['s'] or 0
    exact_scores = preds.filter(exact_score_hit=True).count()
    result_hits = preds.filter(result_hit=True).count()

    # Per-phase breakdown
    phase_stats = []
    if tournament:
        for phase in tournament.phases.all():
            phase_preds = preds.filter(match__phase=phase)
            if phase_preds.exists():
                phase_stats.append({
                    'phase': phase,
                    'points': phase_preds.aggregate(s=Sum('points'))['s'] or 0,
                    'exact': phase_preds.filter(exact_score_hit=True).count(),
                    'results': phase_preds.filter(result_hit=True).count(),
                    'total': phase_preds.count(),
                })

    # Accuracy percentages
    accuracy_exact = round((exact_scores / total_preds * 100), 1) if total_preds else 0
    accuracy_result = round((result_hits / total_preds * 100), 1) if total_preds else 0

    # Points per event type breakdown
    event_points = {
        'score': preds.filter(
            Q(exact_score_hit=True) | Q(result_hit=True)
        ).aggregate(s=Sum('points'))['s'] or 0,
    }

    # Recent form (last 5 matches)
    recent = preds.order_by('-match__kickoff')[:5]

    ctx = {
        'player': player,
        'total_points': total_points,
        'total_preds': total_preds,
        'exact_scores': exact_scores,
        'result_hits': result_hits,
        'accuracy_exact': accuracy_exact,
        'accuracy_result': accuracy_result,
        'phase_stats': phase_stats,
        'recent': recent,
        'tournament': tournament,
    }
    return render(request, 'leaderboard/player_detail.html', ctx)


def _build_ranking(tournament=None, phase=None, date_from=None, date_to=None, year=''):
    """Build ranked list of players with tiebreaker logic.

    Tiebreaker order:
    1. Total points (desc)
    2. Exact score hits (desc)
    3. Result hits (desc)
    4. User ID as deterministic fallback
    """
    filters = Q(match__is_settled=True)
    if phase:
        filters &= Q(match__phase=phase)
    elif tournament:
        filters &= Q(match__phase__tournament=tournament)
    if date_from:
        filters &= Q(match__kickoff__date__gte=date_from)
    if date_to:
        filters &= Q(match__kickoff__date__lte=date_to)
    if year:
        filters &= Q(match__kickoff__year=year)

    rows = (
        Prediction.objects.filter(filters)
        .values('user__id', 'user__first_name', 'user__email')
        .annotate(
            points=Sum('points'),
            exact_scores=Count('id', filter=Q(exact_score_hit=True)),
            sec_results=Count('id', filter=Q(result_hit=True)),
            total_preds=Count('id'),
        )
        .order_by('-points', '-exact_scores', '-sec_results', 'user__id')
    )

    result = []
    for r in rows:
        result.append({
            'user_id': r['user__id'],
            'user_name': r['user__first_name'] or r['user__email'].split('@')[0],
            'points': r['points'] or 0,
            'exact_scores': r['exact_scores'],
            'sec_results': r['sec_results'],
            'total_preds': r['total_preds'],
        })

    return result
