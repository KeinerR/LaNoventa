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

    # ── Score-based points ──
    if pred_a is not None and pred_b is not None:
        # Exact score: +5
        if pred_a == real_a and pred_b == real_b:
            points += 5
            exact_hit = True
            result_hit = True  # Exact implies result
        else:
            # Correct result (winner/draw): +2
            pred_diff = pred_a - pred_b
            real_diff = real_a - real_b
            pred_winner = 'A' if pred_diff > 0 else ('B' if pred_diff < 0 else 'D')
            real_winner = 'A' if real_diff > 0 else ('B' if real_diff < 0 else 'D')
            if pred_winner == real_winner:
                points += 2
                result_hit = True
                
                # Goal difference match: +1 pt adicional (only if winner is correct)
                if pred_diff == real_diff:
                    points += 1

    # ── Event-based points ──
    
    # Both teams score: +2
    if prediction.both_score is not None and match.result_both_score is not None:
        if prediction.both_score == match.result_both_score:
            points += 2

    # Over/under 2.5 line: +2
    if prediction.line_2_5 and match.result_line_2_5:
        if prediction.line_2_5 == match.result_line_2_5:
            points += 2

    # First team to score: +2
    if prediction.first_scorer and match.result_first_scorer:
        if prediction.first_scorer == match.result_first_scorer:
            points += 2

    # Red card: +3
    if prediction.red_card is not None and match.result_red_card is not None:
        if prediction.red_card == match.result_red_card:
            points += 3

    # Clean sheet: +2
    if prediction.clean_sheet and match.result_clean_sheet:
        if prediction.clean_sheet == match.result_clean_sheet:
            points += 2

    # Penalty: +4
    if prediction.penalty is not None and match.result_penalty is not None:
        if prediction.penalty == match.result_penalty:
            points += 4

    # Who advances (knockout bonus): +3
    if prediction.who_advances and match.result_who_advances:
        if prediction.who_advances == match.result_who_advances:
            points += 3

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
    return count
