import datetime
from django.core.management.base import BaseCommand
from django.utils import timezone
from django.contrib.auth.models import User
from tournament.models import Team, Tournament, Phase, Match, TournamentMembership, PrizeRule, PunishmentRule
from accounts.models import InvitationCode, Profile


class Command(BaseCommand):
    help = 'Seeds the database with an active tournament, phases, matches, invitation codes, and users.'

    def handle(self, *args, **options):
        # 1. Create Super User if not exists
        admin_user, created = User.objects.get_or_create(
            username='admin',
            email='admin@progno.com',
            defaults={
                'first_name': 'Super Admin',
                'is_staff': True,
                'is_superuser': True,
            }
        )
        if created:
            admin_user.set_password('admin123')
            admin_user.save()
            self.stdout.write(self.style.SUCCESS('Creado superusuario "admin" con contraseña "admin123".'))
        
        # Ensure profile role is super_admin
        profile = admin_user.profile
        profile.role = 'super_admin'
        profile.save()

        # 2. Create Invitation Codes
        codes = ['PROGNO90', 'AMIGOS26', 'FINAL100']
        for c in codes:
            inv, created = InvitationCode.objects.get_or_create(
                code=c,
                defaults={'created_by': admin_user, 'is_active': True}
            )
            if created:
                self.stdout.write(self.style.SUCCESS(f'Código de invitación creado: {c}'))

        # 3. Create Tournament
        tournament, created = Tournament.objects.get_or_create(
            name='Copa América 2026',
            defaults={
                'description': 'Torneo de predicciones de la Copa América con amigos.',
                'is_active': True,
                'owner': admin_user,
                'entry_fee': 50000,
                'budget': 0,
                'prize_distribution': {'1': 70, '2': 30},
            }
        )
        if created:
            self.stdout.write(self.style.SUCCESS(f'Torneo creado: {tournament.name}'))

        # 4. Create Phases
        now = timezone.now()
        teams = {}
        for name, code in [
            ('Argentina', 'ARG'), ('Canadá', 'CAN'), ('Perú', 'PER'),
            ('Chile', 'CHI'), ('Brasil', 'BRA'), ('Uruguay', 'URU'),
        ]:
            teams[name], _ = Team.objects.get_or_create(
                name=name,
                defaults={'short_name': name, 'code': code, 'country': name, 'is_enabled': True},
            )

        PrizeRule.objects.get_or_create(tournament=tournament, place=1, defaults={'percentage': 70})
        PrizeRule.objects.get_or_create(tournament=tournament, place=2, defaults={'percentage': 30})
        
        # Phase 1: Group Stage (Active)
        p1, created = Phase.objects.get_or_create(
            tournament=tournament,
            name='Fase de Grupos - Jornada 1',
            defaults={
                'phase_type': 'group',
                'order': 1,
                'is_active': True,
            }
        )
        if created:
            # Matches for Phase 1 (Closing in 2 hours / 1 day)
            m1 = Match.objects.create(
                phase=p1,
                team_a_ref=teams['Argentina'],
                team_b_ref=teams['Canadá'],
                team_a='Argentina',
                team_b='Canadá',
                kickoff=now + datetime.timedelta(hours=2, minutes=15),
                is_knockout=False,
            )
            m2 = Match.objects.create(
                phase=p1,
                team_a_ref=teams['Perú'],
                team_b_ref=teams['Chile'],
                team_a='Perú',
                team_b='Chile',
                kickoff=now + datetime.timedelta(days=1),
                is_knockout=False,
            )
            self.stdout.write(self.style.SUCCESS('Creada Fase de Grupos - Jornada 1 con 2 partidos.'))
        PunishmentRule.objects.get_or_create(
            tournament=tournament,
            phase=p1,
            scope='phase',
            title='Llevar la camiseta rival',
            defaults={'description': 'El último de la jornada debe usar la camiseta del rival en la próxima reunión.'},
        )

        # Phase 2: Knockout Stage
        p2, created = Phase.objects.get_or_create(
            tournament=tournament,
            name='Cuartos de Final',
            defaults={
                'phase_type': 'quarter',
                'order': 2,
                'is_active': False,
            }
        )
        if created:
            m3 = Match.objects.create(
                phase=p2,
                team_a_ref=teams['Brasil'],
                team_b_ref=teams['Uruguay'],
                team_a='Brasil',
                team_b='Uruguay',
                kickoff=now + datetime.timedelta(days=7),
                is_knockout=True,
            )
            self.stdout.write(self.style.SUCCESS('Creada fase Cuartos de Final con 1 partido.'))

        # 5. Create some players for testing
        players_data = [
            ('carlos@progno.com', 'Carlos', 'carlos123'),
            ('maria@progno.com', 'María', 'maria123'),
            ('juan@progno.com', 'Juan', 'juan123'),
        ]
        
        for email, first_name, password in players_data:
            username = email.split('@')[0]
            user, created = User.objects.get_or_create(
                username=username,
                email=email,
                defaults={
                    'first_name': first_name,
                    'is_active': True,
                }
            )
            if created:
                user.set_password(password)
                user.save()
                self.stdout.write(self.style.SUCCESS(f'Jugador creado: {first_name} ({email})'))
            TournamentMembership.objects.get_or_create(
                tournament=tournament,
                user=user,
                defaults={
                    'role': 'player',
                    'status': 'active',
                    'entry_paid': True,
                    'contribution_amount': tournament.entry_fee,
                },
            )

        TournamentMembership.objects.get_or_create(
            tournament=tournament,
            user=admin_user,
            defaults={'role': 'owner', 'status': 'active', 'entry_paid': False},
        )
