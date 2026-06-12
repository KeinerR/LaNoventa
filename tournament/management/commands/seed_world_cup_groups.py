import datetime

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from tournament.management.commands.seed_world_cup_teams import WORLD_CUP_TEAMS
from tournament.models import Group, Match, Phase, Team, Tournament, TournamentTeam


GROUPS = [
    {
        'name': 'Grupo A',
        'teams': ['México', 'Sudáfrica', 'Corea del Sur', 'República Checa'],
        'matches': [
            ('2026-06-11', 'México', 'Sudáfrica'),
            ('2026-06-11', 'Corea del Sur', 'República Checa'),
            ('2026-06-18', 'República Checa', 'Sudáfrica'),
            ('2026-06-18', 'México', 'Corea del Sur'),
            ('2026-06-24', 'Sudáfrica', 'Corea del Sur'),
            ('2026-06-24', 'República Checa', 'México'),
        ],
    },
    {
        'name': 'Grupo B',
        'teams': ['Canadá', 'Bosnia y Herzegovina', 'Qatar', 'Suiza'],
        'matches': [
            ('2026-06-12', 'Canadá', 'Bosnia y Herzegovina'),
            ('2026-06-13', 'Qatar', 'Suiza'),
            ('2026-06-18', 'Suiza', 'Bosnia y Herzegovina'),
            ('2026-06-18', 'Canadá', 'Qatar'),
            ('2026-06-24', 'Suiza', 'Canadá'),
            ('2026-06-24', 'Bosnia y Herzegovina', 'Qatar'),
        ],
    },
    {
        'name': 'Grupo C',
        'teams': ['Brasil', 'Marruecos', 'Haití', 'Escocia'],
        'matches': [
            ('2026-06-13', 'Brasil', 'Marruecos'),
            ('2026-06-13', 'Haití', 'Escocia'),
            ('2026-06-19', 'Escocia', 'Marruecos'),
            ('2026-06-19', 'Brasil', 'Haití'),
            ('2026-06-24', 'Marruecos', 'Haití'),
            ('2026-06-24', 'Escocia', 'Brasil'),
        ],
    },
    {
        'name': 'Grupo D',
        'teams': ['Estados Unidos', 'Paraguay', 'Australia', 'Turquía'],
        'matches': [
            ('2026-06-12', 'Estados Unidos', 'Paraguay'),
            ('2026-06-14', 'Australia', 'Turquía'),
            ('2026-06-19', 'Estados Unidos', 'Australia'),
            ('2026-06-19', 'Turquía', 'Paraguay'),
            ('2026-06-25', 'Turquía', 'Estados Unidos'),
            ('2026-06-25', 'Paraguay', 'Australia'),
        ],
    },
    {
        'name': 'Grupo E',
        'teams': ['Alemania', 'Curazao', 'Costa de Marfil', 'Ecuador'],
        'matches': [
            ('2026-06-14', 'Alemania', 'Curazao'),
            ('2026-06-14', 'Costa de Marfil', 'Ecuador'),
            ('2026-06-20', 'Alemania', 'Costa de Marfil'),
            ('2026-06-20', 'Ecuador', 'Curazao'),
            ('2026-06-25', 'Curazao', 'Costa de Marfil'),
            ('2026-06-25', 'Ecuador', 'Alemania'),
        ],
    },
    {
        'name': 'Grupo F',
        'teams': ['Países Bajos', 'Japón', 'Suecia', 'Túnez'],
        'matches': [
            ('2026-06-14', 'Países Bajos', 'Japón'),
            ('2026-06-14', 'Suecia', 'Túnez'),
            ('2026-06-20', 'Países Bajos', 'Suecia'),
            ('2026-06-21', 'Túnez', 'Japón'),
            ('2026-06-25', 'Túnez', 'Países Bajos'),
            ('2026-06-25', 'Japón', 'Suecia'),
        ],
    },
    {
        'name': 'Grupo G',
        'teams': ['Bélgica', 'Egipto', 'Irán', 'Nueva Zelanda'],
        'matches': [
            ('2026-06-15', 'Bélgica', 'Egipto'),
            ('2026-06-15', 'Irán', 'Nueva Zelanda'),
            ('2026-06-21', 'Bélgica', 'Irán'),
            ('2026-06-21', 'Nueva Zelanda', 'Egipto'),
            ('2026-06-26', 'Nueva Zelanda', 'Bélgica'),
            ('2026-06-26', 'Egipto', 'Irán'),
        ],
    },
    {
        'name': 'Grupo H',
        'teams': ['España', 'Cabo Verde', 'Arabia Saudita', 'Uruguay'],
        'matches': [
            ('2026-06-15', 'España', 'Cabo Verde'),
            ('2026-06-15', 'Arabia Saudita', 'Uruguay'),
            ('2026-06-21', 'España', 'Arabia Saudita'),
            ('2026-06-21', 'Uruguay', 'Cabo Verde'),
            ('2026-06-26', 'Cabo Verde', 'Arabia Saudita'),
            ('2026-06-26', 'Uruguay', 'España'),
        ],
    },
    {
        'name': 'Grupo I',
        'teams': ['Francia', 'Senegal', 'Irak', 'Noruega'],
        'matches': [
            ('2026-06-16', 'Francia', 'Senegal'),
            ('2026-06-16', 'Irak', 'Noruega'),
            ('2026-06-22', 'Francia', 'Irak'),
            ('2026-06-22', 'Noruega', 'Senegal'),
            ('2026-06-26', 'Noruega', 'Francia'),
            ('2026-06-26', 'Senegal', 'Irak'),
        ],
    },
    {
        'name': 'Grupo J',
        'teams': ['Argentina', 'Argelia', 'Austria', 'Jordania'],
        'matches': [
            ('2026-06-16', 'Argentina', 'Argelia'),
            ('2026-06-17', 'Austria', 'Jordania'),
            ('2026-06-22', 'Argentina', 'Austria'),
            ('2026-06-22', 'Jordania', 'Argelia'),
            ('2026-06-27', 'Argelia', 'Austria'),
            ('2026-06-27', 'Jordania', 'Argentina'),
        ],
    },
    {
        'name': 'Grupo K',
        'teams': ['Portugal', 'RD Congo', 'Uzbekistán', 'Colombia'],
        'matches': [
            ('2026-06-17', 'Portugal', 'RD Congo'),
            ('2026-06-17', 'Uzbekistán', 'Colombia'),
            ('2026-06-23', 'Portugal', 'Uzbekistán'),
            ('2026-06-23', 'Colombia', 'RD Congo'),
            ('2026-06-27', 'Colombia', 'Portugal'),
            ('2026-06-27', 'RD Congo', 'Uzbekistán'),
        ],
    },
    {
        'name': 'Grupo L',
        'teams': ['Inglaterra', 'Croacia', 'Ghana', 'Panamá'],
        'matches': [
            ('2026-06-17', 'Inglaterra', 'Croacia'),
            ('2026-06-17', 'Ghana', 'Panamá'),
            ('2026-06-23', 'Inglaterra', 'Ghana'),
            ('2026-06-23', 'Panamá', 'Croacia'),
            ('2026-06-27', 'Panamá', 'Inglaterra'),
            ('2026-06-27', 'Croacia', 'Ghana'),
        ],
    },
]


class Command(BaseCommand):
    help = 'Crea grupos, asocia equipos y genera jornadas/partidos de fase de grupos del Mundial 2026.'

    def add_arguments(self, parser):
        parser.add_argument(
            '--tournament-name',
            default='Fifa World Cup',
            help='Nombre del torneo a configurar.',
        )

    def handle(self, *args, **options):
        tournament_name = options['tournament_name']
        tournament = Tournament.objects.filter(name__iexact=tournament_name).first()
        if not tournament:
            raise CommandError(f'No existe un torneo llamado "{tournament_name}".')

        teams_by_name = self._ensure_teams()

        groups_created = 0
        slots_updated = 0
        phases_created = 0
        matches_created = 0
        matches_updated = 0

        with transaction.atomic():
            for group_order, group_data in enumerate(GROUPS, start=1):
                group, group_created = Group.objects.update_or_create(
                    tournament=tournament,
                    name=group_data['name'],
                    defaults={'order': group_order, 'is_enabled': True},
                )
                groups_created += int(group_created)

                for seed, team_name in enumerate(group_data['teams'], start=1):
                    team = teams_by_name[team_name]
                    TournamentTeam.objects.update_or_create(
                        tournament=tournament,
                        team=team,
                        defaults={
                            'group': group,
                            'seed': seed,
                            'canvas_lane': group.name,
                            'is_enabled': True,
                        },
                    )
                    slots_updated += 1

                for match_index, (match_date, team_a_name, team_b_name) in enumerate(group_data['matches']):
                    matchday = (match_index // 2) + 1
                    phase, phase_created = Phase.objects.update_or_create(
                        tournament=tournament,
                        group=group,
                        name=f'{group.name} - Jornada {matchday}',
                        defaults={
                            'phase_type': 'group',
                            'order': group_order * 10 + matchday,
                            'is_active': group_order == 1 and matchday == 1,
                            'is_enabled': True,
                        },
                    )
                    phases_created += int(phase_created)

                    team_a = teams_by_name[team_a_name]
                    team_b = teams_by_name[team_b_name]
                    match, match_created = Match.objects.update_or_create(
                        phase=phase,
                        team_a_ref=team_a,
                        team_b_ref=team_b,
                        defaults={
                            'group': group,
                            'team_a': str(team_a),
                            'team_b': str(team_b),
                            'kickoff': self._kickoff(match_date, match_index),
                            'round_number': matchday,
                            'is_knockout': False,
                            'is_enabled': True,
                        },
                    )
                    if match_created:
                        matches_created += 1
                    else:
                        matches_updated += 1

        self.stdout.write(self.style.SUCCESS(
            f'Estructura creada para "{tournament.name}": '
            f'{groups_created} grupos nuevos, {slots_updated} equipos ubicados, '
            f'{phases_created} jornadas nuevas, {matches_created} partidos nuevos, '
            f'{matches_updated} partidos actualizados.'
        ))

    def _ensure_teams(self):
        teams_by_name = {}
        for team_data in WORLD_CUP_TEAMS:
            team, _ = Team.objects.update_or_create(
                name=team_data['name'],
                defaults={
                    'short_name': team_data['short_name'],
                    'code': team_data['code'],
                    'country': team_data['country'],
                    'is_enabled': True,
                    'deleted_at': None,
                },
            )
            teams_by_name[team.name] = team
        return teams_by_name

    def _kickoff(self, date_value, match_index):
        kickoff_date = datetime.date.fromisoformat(date_value)
        kickoff_time = datetime.time(15, 0) if match_index % 2 == 0 else datetime.time(18, 0)
        naive = datetime.datetime.combine(kickoff_date, kickoff_time)
        return timezone.make_aware(naive, timezone.get_current_timezone())
