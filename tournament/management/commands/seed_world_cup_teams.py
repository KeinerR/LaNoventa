from django.core.management.base import BaseCommand, CommandError
from django.contrib.auth.models import User
from django.db import transaction

from tournament.models import Team, Tournament, TournamentTeam


WORLD_CUP_TEAMS = [
    {'name': 'Canadá', 'short_name': 'Canadá', 'code': 'CAN', 'country': 'Canadá'},
    {'name': 'México', 'short_name': 'México', 'code': 'MEX', 'country': 'México'},
    {'name': 'Estados Unidos', 'short_name': 'Estados Unidos', 'code': 'USA', 'country': 'Estados Unidos'},
    {'name': 'Japón', 'short_name': 'Japón', 'code': 'JPN', 'country': 'Japón'},
    {'name': 'Nueva Zelanda', 'short_name': 'Nueva Zelanda', 'code': 'NZL', 'country': 'Nueva Zelanda'},
    {'name': 'Irán', 'short_name': 'Irán', 'code': 'IRN', 'country': 'Irán'},
    {'name': 'Argentina', 'short_name': 'Argentina', 'code': 'ARG', 'country': 'Argentina'},
    {'name': 'Uzbekistán', 'short_name': 'Uzbekistán', 'code': 'UZB', 'country': 'Uzbekistán'},
    {'name': 'Jordania', 'short_name': 'Jordania', 'code': 'JOR', 'country': 'Jordania'},
    {'name': 'Corea del Sur', 'short_name': 'Corea del Sur', 'code': 'KOR', 'country': 'Corea del Sur'},
    {'name': 'Australia', 'short_name': 'Australia', 'code': 'AUS', 'country': 'Australia'},
    {'name': 'Brasil', 'short_name': 'Brasil', 'code': 'BRA', 'country': 'Brasil'},
    {'name': 'Ecuador', 'short_name': 'Ecuador', 'code': 'ECU', 'country': 'Ecuador'},
    {'name': 'Paraguay', 'short_name': 'Paraguay', 'code': 'PAR', 'country': 'Paraguay'},
    {'name': 'Uruguay', 'short_name': 'Uruguay', 'code': 'URU', 'country': 'Uruguay'},
    {'name': 'Colombia', 'short_name': 'Colombia', 'code': 'COL', 'country': 'Colombia'},
    {'name': 'Marruecos', 'short_name': 'Marruecos', 'code': 'MAR', 'country': 'Marruecos'},
    {'name': 'Túnez', 'short_name': 'Túnez', 'code': 'TUN', 'country': 'Túnez'},
    {'name': 'Egipto', 'short_name': 'Egipto', 'code': 'EGY', 'country': 'Egipto'},
    {'name': 'Argelia', 'short_name': 'Argelia', 'code': 'ALG', 'country': 'Argelia'},
    {'name': 'Ghana', 'short_name': 'Ghana', 'code': 'GHA', 'country': 'Ghana'},
    {'name': 'Cabo Verde', 'short_name': 'Cabo Verde', 'code': 'CPV', 'country': 'Cabo Verde'},
    {'name': 'Qatar', 'short_name': 'Qatar', 'code': 'QAT', 'country': 'Qatar'},
    {'name': 'Arabia Saudita', 'short_name': 'Arabia Saudita', 'code': 'KSA', 'country': 'Arabia Saudita'},
    {'name': 'Senegal', 'short_name': 'Senegal', 'code': 'SEN', 'country': 'Senegal'},
    {'name': 'Sudáfrica', 'short_name': 'Sudáfrica', 'code': 'RSA', 'country': 'Sudáfrica'},
    {'name': 'Costa de Marfil', 'short_name': 'Costa de Marfil', 'code': 'CIV', 'country': 'Costa de Marfil'},
    {'name': 'Inglaterra', 'short_name': 'Inglaterra', 'code': 'ENG', 'country': 'Inglaterra'},
    {'name': 'Francia', 'short_name': 'Francia', 'code': 'FRA', 'country': 'Francia'},
    {'name': 'Croacia', 'short_name': 'Croacia', 'code': 'CRO', 'country': 'Croacia'},
    {'name': 'Portugal', 'short_name': 'Portugal', 'code': 'POR', 'country': 'Portugal'},
    {'name': 'Noruega', 'short_name': 'Noruega', 'code': 'NOR', 'country': 'Noruega'},
    {'name': 'Alemania', 'short_name': 'Alemania', 'code': 'GER', 'country': 'Alemania'},
    {'name': 'Países Bajos', 'short_name': 'Países Bajos', 'code': 'NED', 'country': 'Países Bajos'},
    {'name': 'Suiza', 'short_name': 'Suiza', 'code': 'SUI', 'country': 'Suiza'},
    {'name': 'Escocia', 'short_name': 'Escocia', 'code': 'SCO', 'country': 'Escocia'},
    {'name': 'España', 'short_name': 'España', 'code': 'ESP', 'country': 'España'},
    {'name': 'Austria', 'short_name': 'Austria', 'code': 'AUT', 'country': 'Austria'},
    {'name': 'Bélgica', 'short_name': 'Bélgica', 'code': 'BEL', 'country': 'Bélgica'},
    {'name': 'Panamá', 'short_name': 'Panamá', 'code': 'PAN', 'country': 'Panamá'},
    {'name': 'Curazao', 'short_name': 'Curazao', 'code': 'CUW', 'country': 'Curazao'},
    {'name': 'Haití', 'short_name': 'Haití', 'code': 'HAI', 'country': 'Haití'},
    {'name': 'Bosnia y Herzegovina', 'short_name': 'Bosnia y Herz.', 'code': 'BIH', 'country': 'Bosnia y Herzegovina'},
    {'name': 'Suecia', 'short_name': 'Suecia', 'code': 'SWE', 'country': 'Suecia'},
    {'name': 'Turquía', 'short_name': 'Turquía', 'code': 'TUR', 'country': 'Turquía'},
    {'name': 'República Checa', 'short_name': 'Rep. Checa', 'code': 'CZE', 'country': 'República Checa'},
    {'name': 'RD Congo', 'short_name': 'RD Congo', 'code': 'COD', 'country': 'RD Congo'},
    {'name': 'Irak', 'short_name': 'Irak', 'code': 'IRQ', 'country': 'Irak'},
]


class Command(BaseCommand):
    help = 'Importa las 48 selecciones del Mundial 2026 y las asocia al torneo Fifa World Cup.'

    def add_arguments(self, parser):
        parser.add_argument(
            '--tournament-name',
            default='Fifa World Cup',
            help='Nombre del torneo al que se asociarán los equipos.',
        )
        parser.add_argument(
            '--replace',
            action='store_true',
            help='Inhabilita asociaciones existentes del torneo antes de importar.',
        )

    def handle(self, *args, **options):
        tournament_name = options['tournament_name']
        created_count = 0
        updated_count = 0
        linked_count = 0
        relinked_count = 0

        with transaction.atomic():
            owner = User.objects.filter(username='desarrollo').first() or User.objects.filter(is_superuser=True).first()
            tournament, tournament_created = Tournament.objects.get_or_create(
                name=tournament_name,
                defaults={
                    'description': 'Torneo de predicciones del Mundial 2026.',
                    'owner': owner,
                    'format_type': 'world_cup',
                    'access_type': 'public',
                    'uses_group_stage': True,
                    'uses_regular_rounds': True,
                    'uses_knockout': True,
                    'is_active': True,
                },
            )
            if tournament_created:
                self.stdout.write(self.style.SUCCESS(f'Torneo creado: {tournament.name}'))

            if options['replace']:
                tournament.team_slots.update(is_enabled=False)

            for seed, team_data in enumerate(WORLD_CUP_TEAMS, start=1):
                team, created = Team.objects.update_or_create(
                    name=team_data['name'],
                    defaults={
                        'short_name': team_data['short_name'],
                        'code': team_data['code'],
                        'country': team_data['country'],
                        'is_enabled': True,
                        'deleted_at': None,
                    },
                )
                if created:
                    created_count += 1
                else:
                    updated_count += 1

                slot, slot_created = TournamentTeam.objects.update_or_create(
                    tournament=tournament,
                    team=team,
                    defaults={
                        'seed': seed,
                        'group': None,
                        'canvas_lane': '',
                        'is_enabled': True,
                    },
                )
                if slot_created:
                    linked_count += 1
                elif slot.is_enabled:
                    relinked_count += 1

        self.stdout.write(self.style.SUCCESS(
            f'Importación completa para "{tournament.name}": '
            f'{created_count} equipos creados, {updated_count} actualizados, '
            f'{linked_count} asociaciones nuevas, {relinked_count} asociaciones actualizadas.'
        ))
