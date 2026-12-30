"""Pure Interview & Project Rubric Scoring Engine."""
from decimal import Decimal, ROUND_HALF_UP

INTERVIEW_RUBRICS = {
    "TECHNICAL": {"correctness": 40, "relevance": 25, "clarity": 20, "completeness": 15},
    "HR": {"relevance": 30, "clarity": 25, "structure": 25, "professionalism": 20},
    "APTITUDE": {"correctness": 50, "reasoning": 30, "explanation": 20},
}

PROJECT_WEIGHTS = {
    "documentation": 15,
    "architecture": 20,
    "code_quality": 20,
    "technology": 15,
    "understanding": 30,
}


def rubric_score(interview_type: str, components: dict) -> float:
    rubric = INTERVIEW_RUBRICS.get(interview_type)
    if not rubric:
        raise ValueError(f"Unknown interview type: {interview_type}")
    if set(components.keys()) != set(rubric.keys()):
        raise ValueError(f"Components must be exactly: {sorted(rubric.keys())}")
    total = Decimal("0")
    for key, weight in rubric.items():
        v = components[key]
        if isinstance(v, bool) or not isinstance(v, (int, float)) or not (0 <= v <= 100):
            raise ValueError(f"{key} out of range (0-100)")
        total += Decimal(str(v)) * Decimal(str(weight))
    return float((total / Decimal("100")).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP))


def compute_project_overall_score(
    documentation_score: float,
    architecture_score: float,
    code_quality_score: float,
    technology_score: float,
    understanding_score: float,
) -> float:
    total = (
        Decimal(str(documentation_score)) * Decimal(str(PROJECT_WEIGHTS["documentation"]))
        + Decimal(str(architecture_score)) * Decimal(str(PROJECT_WEIGHTS["architecture"]))
        + Decimal(str(code_quality_score)) * Decimal(str(PROJECT_WEIGHTS["code_quality"]))
        + Decimal(str(technology_score)) * Decimal(str(PROJECT_WEIGHTS["technology"]))
        + Decimal(str(understanding_score)) * Decimal(str(PROJECT_WEIGHTS["understanding"]))
    )
    return float((total / Decimal("100")).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP))
