import datetime
from django.core.management.base import BaseCommand
from django.utils import timezone
from django.contrib.auth.models import User
from tournament.models import Match
from notifications.models import Notification


class Command(BaseCommand):
    help = 'Send reminder notifications for matches closing in 2 hours'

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
        created = 0
        
        for match in matches:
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
                        title=f'⏰ {match.team_a} vs {match.team_b}',
                        message=f'Las apuestas cierran pronto para {match.team_a} vs {match.team_b}. ¡No olvides llenar tu pronóstico! [match_{match.id}]',
                    )
                    created += 1
        
        self.stdout.write(self.style.SUCCESS(f'{created} recordatorios creados.'))
