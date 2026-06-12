from django.contrib.auth.models import Group, Permission, User
from django.core.management.base import BaseCommand
from django.db import transaction


ROLE_GROUPS = {
    'Super Administrador': {
        'all_permissions': True,
        'description': 'Administra todo el sistema.',
    },
    'Administrador del Sistema': {
        'models': [
            'tournament',
            'team',
            'group',
            'tournamentteam',
            'phase',
            'match',
            'tournamentmembership',
            'prizerule',
            'punishmentrule',
            'punishmentassignment',
            'scoringrule',
            'prediction',
            'notification',
            'invitationcode',
            'profile',
        ],
        'description': 'Gestiona torneos, usuarios, partidos, resultados y notificaciones.',
    },
    'Moderador del Torneo': {
        'models': [
            'tournament',
            'team',
            'group',
            'tournamentteam',
            'phase',
            'match',
            'tournamentmembership',
            'scoringrule',
            'prediction',
            'notification',
        ],
        'actions': ['view', 'change', 'add'],
        'description': 'Opera torneos y carga resultados sin ser necesariamente jugador.',
    },
    'Jugador': {
        'models': [
            'tournament',
            'team',
            'group',
            'phase',
            'match',
            'prediction',
            'notification',
        ],
        'actions': ['view', 'add', 'change'],
        'description': 'Participa en torneos y registra pronósticos.',
    },
}


class Command(BaseCommand):
    help = 'Crea los grupos/roles base y garantiza un usuario admin global.'

    def add_arguments(self, parser):
        parser.add_argument('--admin-username', default='desarrollo')
        parser.add_argument('--admin-email', default='desarrollo@progno.local')
        parser.add_argument('--admin-password', default='admin123')

    def handle(self, *args, **options):
        with transaction.atomic():
            groups = self._create_groups()
            admin_user, created = User.objects.get_or_create(
                username=options['admin_username'],
                defaults={
                    'email': options['admin_email'],
                    'is_staff': True,
                    'is_superuser': True,
                    'is_active': True,
                },
            )
            admin_user.email = admin_user.email or options['admin_email']
            admin_user.is_staff = True
            admin_user.is_superuser = True
            admin_user.is_active = True
            if created:
                admin_user.set_password(options['admin_password'])
            admin_user.save()

            if hasattr(admin_user, 'profile'):
                admin_user.profile.role = 'super_admin'
                admin_user.profile.save(update_fields=['role'])

            admin_user.groups.add(groups['Super Administrador'])

        created_text = 'creado' if created else 'actualizado'
        self.stdout.write(self.style.SUCCESS(
            f'Roles/grupos creados. Usuario admin "{admin_user.username}" {created_text} '
            f'y asignado a Super Administrador.'
        ))

    def _create_groups(self):
        all_permissions = Permission.objects.all()
        groups = {}
        for name, config in ROLE_GROUPS.items():
            group, _ = Group.objects.get_or_create(name=name)
            if config.get('all_permissions'):
                permissions = all_permissions
            else:
                actions = config.get('actions', ['add', 'change', 'delete', 'view'])
                codenames = [
                    f'{action}_{model_name}'
                    for model_name in config['models']
                    for action in actions
                ]
                permissions = Permission.objects.filter(codename__in=codenames)
            group.permissions.set(permissions)
            groups[name] = group
        return groups
