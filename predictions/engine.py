"""Scoring engine for PROGNO predictions.

Point system:
- Exact score: +5 pts
- Correct result (winner): +2 pts  
- Goal difference match: +1 pt adicional
- Both teams score: +2 pts
- Over/under 2.5 line: +2 pts
- First team to score: +2 pts
- Red card: +3 pts
- Clean sheet: +2 pts
- Penalty: +4 pts
- Who advances (knockout only): +3 pts
"""


def calculate_points(prediction, match):
    """Calculate points for a single prediction against the real match result.
    
    Returns (total_points, exact_hit, result_hit).
    """
    points = 0
    exact_hit = False
    result_hit = False

    if not match.has_result:
        return 0, False, False

    pred_a = prediction.a_goals
    pred_b = prediction.b_goals
    real_a = match.result_a_goals
    real_b = match.result_b_goals

    from tournament.scoring_rules import active_rule_map

    rules = active_rule_map(match.phase.tournament)

    # ── Score-based points ──
    if pred_a is not None and pred_b is not None:
        if pred_a == real_a and pred_b == real_b:
            points += rules.get('exact_score').points if 'exact_score' in rules else 0
            exact_hit = True
            result_hit = True  # Exact implies result
        else:
            pred_diff = pred_a - pred_b
            real_diff = real_a - real_b
            pred_winner = 'A' if pred_diff > 0 else ('B' if pred_diff < 0 else 'D')
            real_winner = 'A' if real_diff > 0 else ('B' if real_diff < 0 else 'D')
            if pred_winner == real_winner:
                points += rules.get('correct_result').points if 'correct_result' in rules else 0
                result_hit = True

                if pred_diff == real_diff:
                    points += rules.get('goal_difference').points if 'goal_difference' in rules else 0

    # ── Event-based points ──
    
    if 'both_score' in rules and prediction.both_score is not None and match.result_both_score is not None:
        if prediction.both_score == match.result_both_score:
            points += rules['both_score'].points

    if 'line_2_5' in rules and prediction.line_2_5 and match.result_line_2_5:
        if prediction.line_2_5 == match.result_line_2_5:
            points += rules['line_2_5'].points

    if 'first_scorer' in rules and prediction.first_scorer and match.result_first_scorer:
        if prediction.first_scorer == match.result_first_scorer:
            points += rules['first_scorer'].points

    if 'red_card' in rules and prediction.red_card is not None and match.result_red_card is not None:
        if prediction.red_card == match.result_red_card:
            points += rules['red_card'].points

    if 'clean_sheet' in rules and prediction.clean_sheet and match.result_clean_sheet:
        if prediction.clean_sheet == match.result_clean_sheet:
            points += rules['clean_sheet'].points

    if 'penalty' in rules and prediction.penalty is not None and match.result_penalty is not None:
        if prediction.penalty == match.result_penalty:
            points += rules['penalty'].points

    if 'who_advances' in rules and prediction.who_advances and match.result_who_advances:
        if prediction.who_advances == match.result_who_advances:
            points += rules['who_advances'].points

    return points, exact_hit, result_hit


def settle_match(match):
    """Calculate and save points for ALL predictions of a given match.
    
    Returns the number of predictions settled.
    """
    from predictions.models import Prediction
    
    predictions = Prediction.objects.filter(match=match)
    count = 0
    for pred in predictions:
        pts, exact, result = calculate_points(pred, match)
        pred.points = pts
        pred.exact_score_hit = exact
        pred.result_hit = result
        pred.save(update_fields=['points', 'exact_score_hit', 'result_hit', 'updated_at'])
        count += 1
    assign_punishments(match)
    return count


def assign_punishments(match):
    """Assign punishment rules for the match and fully settled phase."""
    from django.db.models import Sum
    from predictions.models import Prediction
    from tournament.models import PunishmentAssignment, PunishmentRule

    rules = PunishmentRule.objects.filter(is_enabled=True, match=match)
    for rule in rules:
        _assign_lowest(rule, Prediction.objects.filter(match=match), 'points')

    phase = match.phase
    if not phase.matches.filter(is_settled=False).exists():
        phase_rules = PunishmentRule.objects.filter(is_enabled=True, phase=phase, match__isnull=True)
        phase_scores = (
            Prediction.objects.filter(match__phase=phase)
            .values('user')
            .annotate(points=Sum('points'))
            .order_by('points', 'user')
        )
        for rule in phase_rules:
            for row in phase_scores[:rule.lowest_count]:
                PunishmentAssignment.objects.get_or_create(
                    rule=rule,
                    user_id=row['user'],
                    defaults={'points': row['points'] or 0},
                )


def _assign_lowest(rule, predictions, points_field):
    from tournament.models import PunishmentAssignment

    for pred in predictions.order_by(points_field, 'user_id')[:rule.lowest_count]:
        PunishmentAssignment.objects.get_or_create(
            rule=rule,
            user=pred.user,
            defaults={'points': pred.points},
        )
