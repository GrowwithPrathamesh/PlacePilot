"""Pure Analytics, Funnel, Adaptive Rule, Progress & Training Priority Engine."""
from decimal import Decimal, ROUND_HALF_UP


def progress_pct(completed: int, total: int) -> float:
    if total == 0:
        return 0.0
    return float((Decimal(str(completed)) * Decimal("100") / Decimal(str(total))).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP))


def funnel(stage_counts: list) -> dict:
    """stage_counts: list of (stage_name, count) tuples."""
    rows = []
    for (from_name, prev), (to_name, cur) in zip(stage_counts, stage_counts[1:]):
        drop = prev - cur
        pct = None if prev == 0 else float((Decimal(str(drop)) * Decimal("100") / Decimal(str(prev))).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP))
        rows.append(
            {
                "from_stage": from_name,
                "to_stage": to_name,
                "previous": prev,
                "current": cur,
                "drop": drop,
                "drop_pct": pct,
            }
        )
    valid = [r for r in rows if r["drop_pct"] is not None]
    return {
        "rows": rows,
        "largest_drop_count": max(valid, key=lambda r: r["drop"])["to_stage"] if valid else None,
        "largest_drop_pct": max(valid, key=lambda r: r["drop_pct"])["to_stage"] if valid else None,
    }


def recommend_difficulty(accuracy_pct: float, harder_threshold: float = 80.0, same_threshold: float = 50.0) -> str:
    if accuracy_pct >= harder_threshold:
        return "HARDER"
    if accuracy_pct >= same_threshold:
        return "SAME"
    return "EASIER_AND_REVISE"


def training_priority(gap_students: int, assessed_students: int, threshold: float = 40.0, high: float = 60.0):
    if assessed_students == 0:
        return None
    pct = (gap_students / assessed_students) * 100.0
    if pct < threshold:
        return None
    return "HIGH" if pct >= high else "MEDIUM"
