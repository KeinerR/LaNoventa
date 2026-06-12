import datetime
from django.conf import settings
from django.core.management.base import BaseCommand
from django.core.mail import send_mail
from django.db.models import Q
from django.utils import timezone
from django.contrib.auth.models import User
from tournament.models import Match, TournamentMembership
from notifications.models import Notification


class Command(BaseCommand):
    help = 'Send player reminders before bet close and admin alerts for pending match results.'

    def add_arguments(self, parser):
        parser.add_argument(
            '--no-email',
            action='store_true',
            help='Crea notificaciones internas sin enviar email.',
        )
        parser.add_argument(
            '--result-delay-minutes',
            type=int,
            default=120,
            help='Minutos después del kickoff para avisar que falta cargar resultado.',
        )

    def handle(self, *args, **options):
        now = timezone.now()
        two_hours = now + datetime.timedelta(hours=2)

        # Find matches closing in the next 2 hours that haven't been notified
        matches = Match.objects.filter(
            bet_closed_at__gte=now,
            bet_closed_at__lte=two_hours,
            is_settled=False,
        )
        
        users = User.objects.filter(is_active=True)
        reminder_count = 0

        for match in matches:
            team_a = match.display_team_a()
            team_b = match.display_team_b()
            for user in users:
                # Don't create duplicate notifications
                exists = Notification.objects.filter(
                    user=user,
                    notification_type='reminder',
                    message__contains=f'match_{match.id}',
                ).exists()
                if not exists:
                    Notification.objects.create(
                        user=user,
                        notification_type='reminder',
                        title=f'Cierre: {team_a} vs {team_b}',
                        message=f'Las apuestas cierran pronto para {team_a} vs {team_b}. ¡No olvides llenar tu pronóstico! [match_{match.id}]',
                    )
                    reminder_count += 1

        alert_count, email_count = self._notify_pending_results(
            now=now,
            delay_minutes=options['result_delay_minutes'],
            send_email=not options['no_email'],
        )

        self.stdout.write(self.style.SUCCESS(
            f'{reminder_count} recordatorios creados. '
            f'{alert_count} alertas administrativas creadas. '
            f'{email_count} emails enviados.'
        ))

    def _notify_pending_results(self, now, delay_minutes, send_email=True):
        result_ready_at = now - datetime.timedelta(minutes=delay_minutes)
        matches = Match.objects.filter(
            is_enabled=True,
            is_settled=False,
            result_a_goals__isnull=True,
            result_b_goals__isnull=True,
            kickoff__lte=result_ready_at,
        ).select_related('phase', 'phase__tournament', 'team_a_ref', 'team_b_ref')

        alert_count = 0
        email_count = 0
        for match in matches:
            team_a = match.display_team_a()
            team_b = match.display_team_b()
            tournament = match.phase.tournament
            title = f'Resultado pendiente: {team_a} vs {team_b}'
            marker = f'[pending_result_match_{match.id}]'
            message = (
                f'El partido {team_a} vs {team_b} de {tournament.name} ya terminó o superó el margen '
                f'configurado y sigue pendiente de resultado. Carga el marcador para liquidar los puntos '
                f'de los participantes. {marker}'
            )

            for admin_user in self._admin_users_for_match(match):
                exists = Notification.objects.filter(
                    user=admin_user,
                    notification_type='result',
                    message__contains=marker,
                ).exists()
                if exists:
                    continue

                Notification.objects.create(
                    user=admin_user,
                    notification_type='result',
                    title=title,
                    message=message,
                )
                alert_count += 1

                if send_email and admin_user.email:
                    send_mail(
                        subject=title,
                        message=message,
                        from_email=getattr(settings, 'DEFAULT_FROM_EMAIL', None),
                        recipient_list=[admin_user.email],
                        fail_silently=True,
                    )
                    email_count += 1

        return alert_count, email_count

    def _admin_users_for_match(self, match):
        tournament = match.phase.tournament
        global_admins = User.objects.filter(
            Q(is_staff=True) |
            Q(profile__role__in=['super_admin', 'admin']),
            is_active=True,
        )
        tournament_admin_ids = TournamentMembership.objects.filter(
            tournament=tournament,
            status='active',
            role__in=['owner', 'moderator'],
            user__is_active=True,
        ).values_list('user_id', flat=True)

        return User.objects.filter(
            Q(id__in=global_admins.values('id')) |
            Q(id__in=tournament_admin_ids)
        ).distinct()
