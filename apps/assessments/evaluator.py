"""Pure Assessment Evaluator Engine. Zero Django imports."""
from decimal import Decimal, ROUND_HALF_UP


def evaluate_mcq_single(correct_option_ids, selected_option_ids, marks: float, negative_marking: float = 0):
    if not selected_option_ids:
        return 0.0, None
    if set(correct_option_ids) == set(selected_option_ids):
        return float(marks), True
    return (-float(negative_marking) if float(negative_marking) > 0 else 0.0), False


def evaluate_mcq_multiple(correct_option_ids, selected_option_ids, marks: float, negative_marking: float = 0):
    return evaluate_mcq_single(correct_option_ids, selected_option_ids, marks, negative_marking)


def score_attempt_totals(answers: list, total_questions: int, total_marks: float) -> dict:
    raw_sum = sum(Decimal(str(a["score"])) for a in answers)
    total_score = max(Decimal("0"), raw_sum).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    correct_count = sum(1 for a in answers if a["is_correct"] is True)
    attempted_count = sum(1 for a in answers if a["is_correct"] is not None)
    accuracy_pct = (
        Decimal("0")
        if total_questions == 0
        else (Decimal(str(correct_count)) * Decimal("100") / Decimal(str(total_questions))).quantize(
            Decimal("0.1"), rounding=ROUND_HALF_UP
        )
    )
    score_pct = (
        Decimal("0")
        if float(total_marks) == 0
        else (total_score * Decimal("100") / Decimal(str(total_marks))).quantize(
            Decimal("0.1"), rounding=ROUND_HALF_UP
        )
    )
    return {
        "total_score": float(total_score),
        "accuracy_percentage": float(accuracy_pct),
        "score_percentage": float(score_pct),
        "correct_count": correct_count,
        "attempted_count": attempted_count,
    }
