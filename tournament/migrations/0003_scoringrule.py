from django.db import migrations, models
import django.db.models.deletion


DEFAULT_SCORING_RULES = [
    {'code': 'exact_score', 'label': 'Marcador exacto', 'points': 5, 'order': 10},
    {'code': 'correct_result', 'label': 'Resultado seco', 'points': 2, 'order': 20},
    {'code': 'goal_difference', 'label': 'Diferencia de gol', 'points': 1, 'order': 30},
    {'code': 'both_score', 'label': 'Ambos anotan', 'points': 2, 'order': 40},
    {'code': 'line_2_5', 'label': 'Línea 2.5', 'points': 2, 'order': 50},
    {'code': 'first_scorer', 'label': 'Primer equipo en anotar', 'points': 2, 'order': 60},
    {'code': 'red_card', 'label': 'Tarjeta roja', 'points': 3, 'order': 70},
    {'code': 'clean_sheet', 'label': 'Valla invicta', 'points': 2, 'order': 80},
    {'code': 'penalty', 'label': 'Penal', 'points': 4, 'order': 90},
    {'code': 'who_advances', 'label': 'Quién avanza', 'points': 3, 'order': 100, 'knockout_only': True},
]


def create_default_rules(apps, schema_editor):
    Tournament = apps.get_model('tournament', 'Tournament')
    ScoringRule = apps.get_model('tournament', 'ScoringRule')
    for tournament in Tournament.objects.all():
        for rule in DEFAULT_SCORING_RULES:
            ScoringRule.objects.get_or_create(
                tournament=tournament,
                code=rule['code'],
                defaults={
                    'label': rule['label'],
                    'points': rule['points'],
                    'order': rule['order'],
                    'knockout_only': rule.get('knockout_only', False),
                    'is_enabled': True,
                },
            )


class Migration(migrations.Migration):

    dependencies = [
        ('tournament', '0002_team_match_canvas_meta_match_canvas_x_match_canvas_y_and_more'),
    ]

    operations = [
        migrations.CreateModel(
            name='ScoringRule',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('code', models.CharField(choices=[('exact_score', 'Marcador exacto'), ('correct_result', 'Resultado seco'), ('goal_difference', 'Diferencia de gol'), ('both_score', 'Ambos anotan'), ('line_2_5', 'Línea 2.5'), ('first_scorer', 'Primer equipo en anotar'), ('red_card', 'Tarjeta roja'), ('clean_sheet', 'Valla invicta'), ('penalty', 'Penal'), ('who_advances', 'Quién avanza')], max_length=32)),
                ('label', models.CharField(max_length=120)),
                ('points', models.IntegerField(default=0)),
                ('is_enabled', models.BooleanField(default=True)),
                ('knockout_only', models.BooleanField(default=False)),
                ('order', models.PositiveIntegerField(default=0)),
                ('tournament', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='scoring_rules', to='tournament.tournament')),
            ],
            options={
                'verbose_name': 'Regla de puntuación',
                'verbose_name_plural': 'Reglas de puntuación',
                'ordering': ['tournament', 'order', 'label'],
                'unique_together': {('tournament', 'code')},
            },
        ),
        migrations.RunPython(create_default_rules, migrations.RunPython.noop),
    ]
