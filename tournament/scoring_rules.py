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


def ensure_default_scoring_rules(tournament):
    from .models import ScoringRule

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


def active_rule_map(tournament):
    ensure_default_scoring_rules(tournament)
    return {
        rule.code: rule
        for rule in tournament.scoring_rules.filter(is_enabled=True)
    }
