from .models import Tournament, TournamentMembership


def tournament_access(request):
    user = getattr(request, 'user', None)
    if not user or not user.is_authenticated:
        return {'can_play_active_tournament': False, 'is_admin_user': False}

    tournament = Tournament.objects.filter(is_active=True).first()
    is_admin = user.is_staff or (hasattr(user, 'profile') and user.profile.is_admin_or_super)
    can_play = False
    if tournament:
        can_play = TournamentMembership.objects.filter(
            tournament=tournament,
            user=user,
            role='player',
            status='active',
        ).exists()

    return {
        'active_tournament': tournament,
        'can_play_active_tournament': can_play,
        'is_admin_user': is_admin,
    }
