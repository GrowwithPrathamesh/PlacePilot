"""Pure Skill Level, Gap, and Priority Engine. Zero Django imports."""
from decimal import Decimal, ROUND_HALF_UP

MIN_QUESTIONS_FOR_LEVEL = 5
UNVERIFIED_CAP = 2


def level_from_accuracy(accuracy_pct: float, questions_asked: int, min_questions: int = MIN_QUESTIONS_FOR_LEVEL):
    """Map quiz accuracy (0..100) to level 1..5 using strict upper bounds (<30, <50, <70, <85)."""
    if questions_asked < min_questions:
        return None
    val = float(accuracy_pct)
    if val < 30:
        return 1
    if val < 50:
        return 2
    if val < 70:
        return 3
    if val < 85:
        return 4
    return 5


def effective_level(self_reported, assessed, unverified_cap: int = UNVERIFIED_CAP):
    """Return (level_or_None, evidence_status)."""
    if assessed is not None:
        return int(assessed), "ASSESSED"
    if self_reported is not None:
        return min(int(self_reported), int(unverified_cap)), "UNVERIFIED"
    return None, "NOT_ASSESSED"


def skill_gap(required: int, effective):
    """Never treat missing effective level as 0."""
    if effective is None:
        return None
    return max(0, int(required) - int(effective))


def gap_class(gap):
    if gap is None:
        return "NOT_ASSESSED"
    if gap == 0:
        return "STRONG"
    if gap == 1:
        return "MODERATE"
    return "HIGH"


def priority(gap, importance: int, mandatory: bool, high: float = 6.0, medium: float = 3.0, **_ignored):
    high_threshold, medium_threshold = high, medium
    if gap is None:
        return None, None
    multiplier = Decimal("1.5") if mandatory else Decimal("1.0")
    raw = Decimal(str(gap)) * Decimal(str(importance)) * multiplier
    score = float(raw.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))
    if gap == 0:
        return 0.0, "NONE"
    if score >= high_threshold:
        label = "HIGH"
    elif score >= medium_threshold:
        label = "MEDIUM"
    else:
        label = "LOW"
    return score, label
