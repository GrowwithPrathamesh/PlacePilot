"""Pure Placement Readiness Calculator. Zero Django imports."""
from decimal import Decimal, ROUND_HALF_UP

DEFAULT_WEIGHTS = {
    "technical": Decimal("0.30"),
    "aptitude": Decimal("0.20"),
    "projects": Decimal("0.25"),
    "interview": Decimal("0.25"),
}

DEFAULT_BANDS = [
    (39, "Needs significant improvement"),
    (59, "Developing"),
    (74, "Progressing"),
    (89, "Preparation strong"),
    (100, "Highly prepared"),
]


def _d(x) -> Decimal:
    return Decimal(str(x))


def readiness_band(display: int, bands=None) -> str:
    band_list = bands or DEFAULT_BANDS
    for entry in band_list:
        if isinstance(entry, dict):
            upper, label = entry["max"], entry["label"]
        else:
            upper, label = entry
        if display <= upper:
            return label
    last = band_list[-1]
    return last["label"] if isinstance(last, dict) else last[1]


band = readiness_band


def calculate_readiness(scores: dict, weights: dict = None, bands=None) -> dict:
    """Compute weighted readiness (1 decimal, int display via ROUND_HALF_UP)."""
    w_map = {k: _d(v) for k, v in (weights or DEFAULT_WEIGHTS).items()}
    if sum(w_map.values()) != Decimal("1.00"):
        raise ValueError("Weights must sum to 1.0")

    used = {}
    missing = []
    for cat in ("technical", "aptitude", "projects", "interview"):
        v = scores.get(cat)
        if v is None:
            missing.append(cat)
            continue
        dv = _d(v)
        if dv < 0 or dv > 100:
            raise ValueError(f"{cat} score out of range: {v}")
        used[cat] = dv

    if not used:
        return {"score": None, "display": None, "is_complete": False, "missing": missing, "band": None}

    weight_sum = sum(w_map[c] for c in used)
    total = sum(used[c] * w_map[c] for c in used) / weight_sum
    score = total.quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)
    display = int(total.quantize(Decimal("1"), rounding=ROUND_HALF_UP))
    return {
        "score": float(score),
        "display": display,
        "is_complete": len(missing) == 0,
        "missing": missing,
        "band": readiness_band(display, bands),
    }
