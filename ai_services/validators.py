"""Strict JSON schema and range validators for all AI task outputs."""

from apps.interviews.evaluator import INTERVIEW_RUBRICS


ALLOWED_PROJECT_CATEGORIES = {
    "AUTH",
    "DATABASE",
    "ARCHITECTURE",
    "SECURITY",
    "API",
    "TESTING",
    "CONTRIBUTION",
}
ALLOWED_DIFFICULTIES = {"EASY", "MEDIUM", "HARD"}


def _num(val, lo=0, hi=100, label="value"):
    if isinstance(val, bool) or not isinstance(val, (int, float)):
        raise ValueError(f"{label} must be a number")
    if val < lo or val > hi:
        raise ValueError(f"{label} out of range [{lo}, {hi}]: {val}")
    return val


def _str_list(items, max_items=10, max_len=300) -> list[str]:
    if not isinstance(items, list):
        return []
    out = []
    for item in items[:max_items]:
        text = str(item).strip()
        if text:
            out.append(text[:max_len])
    return out


def validate_resume(data: dict, payload: dict | None = None) -> dict:
    if not isinstance(data, dict):
        raise ValueError("Resume analysis output must be an object.")
    edu_raw = data.get("education", [])
    education = []
    if isinstance(edu_raw, list):
        for e in edu_raw[:6]:
            if isinstance(e, dict):
                education.append(
                    {
                        "degree": str(e.get("degree", ""))[:160],
                        "institute": str(e.get("institute", ""))[:200],
                        "year": str(e.get("year", ""))[:40],
                        "score": str(e.get("score", ""))[:40],
                    }
                )
    proj_raw = data.get("projects", [])
    projects = []
    if isinstance(proj_raw, list):
        for p in proj_raw[:8]:
            if isinstance(p, dict):
                projects.append(
                    {
                        "name": str(p.get("name", ""))[:160],
                        "summary": str(p.get("summary", ""))[:500],
                        "technologies": _str_list(p.get("technologies", []), max_items=10, max_len=60),
                    }
                )
    score = _num(data.get("role_relevance_score", 0), 0, 100, "role_relevance_score")
    return {
        "education": education,
        "technical_skills": _str_list(data.get("technical_skills", []), max_items=40, max_len=80),
        "projects": projects,
        "certifications": _str_list(data.get("certifications", []), max_items=15, max_len=160),
        "strengths": _str_list(data.get("strengths", []), max_items=6, max_len=300),
        "missing_information": _str_list(data.get("missing_information", []), max_items=6, max_len=300),
        "suggestions": _str_list(data.get("suggestions", []), max_items=8, max_len=350),
        "role_relevance_score": int(round(score)),
    }


def validate_interview_question(data: dict, payload: dict | None = None) -> dict:
    if not isinstance(data, dict):
        raise ValueError("Interview question output must be an object.")
    q = str(data.get("question", "")).strip()
    if len(q) < 10:
        raise ValueError("Generated interview question is too short.")
    return {
        "question": q[:600],
        "category": str(data.get("category", "General")).strip()[:80] or "General",
        "expected_concepts": _str_list(data.get("expected_concepts", []), max_items=8, max_len=120),
        "is_follow_up": bool(data.get("is_follow_up", False)),
    }


def validate_interview_eval(data: dict, payload: dict | None = None) -> dict:
    if not isinstance(data, dict):
        raise ValueError("Interview evaluation must be an object.")
    comps_raw = data.get("components")
    if not isinstance(comps_raw, dict) or not comps_raw:
        raise ValueError("Missing rubric components.")

    interview_type = (payload or {}).get("interview_type")
    if interview_type in INTERVIEW_RUBRICS:
        expected_keys = set(INTERVIEW_RUBRICS[interview_type].keys())
        if set(comps_raw.keys()) != expected_keys:
            raise ValueError(f"Components must match rubric keys: {sorted(expected_keys)}")

    components = {}
    for k, v in comps_raw.items():
        components[str(k)] = round(float(_num(v, 0, 100, f"component.{k}")), 1)

    return {
        "components": components,
        "strengths": _str_list(data.get("strengths", []), max_items=5, max_len=300),
        "weaknesses": _str_list(data.get("weaknesses", []), max_items=5, max_len=300),
        "feedback": str(data.get("feedback", "")).strip()[:1500],
        "suggested_answer": str(data.get("suggested_answer", "")).strip()[:2000],
        "ask_follow_up": bool(data.get("ask_follow_up", False)),
        "follow_up_question": str(data.get("follow_up_question", "")).strip()[:500],
    }


def validate_project_questions(data: dict, payload: dict | None = None) -> dict:
    if not isinstance(data, dict):
        raise ValueError("Project questions output must be an object.")
    qs_raw = data.get("questions")
    if not isinstance(qs_raw, list) or not (3 <= len(qs_raw) <= 8):
        raise ValueError("Project questions count must be between 3 and 8.")
    questions = []
    for q in qs_raw:
        if not isinstance(q, dict):
            raise ValueError("Each project question must be an object.")
        text = str(q.get("text", "")).strip()
        source_file = str(q.get("source_file", "")).strip()
        if not text:
            raise ValueError("Project question text cannot be empty.")
        if not source_file:
            raise ValueError("Project question is not grounded in a source_file.")
        cat = str(q.get("category", "ARCHITECTURE")).upper()
        if cat not in ALLOWED_PROJECT_CATEGORIES:
            cat = "ARCHITECTURE"
        diff = str(q.get("difficulty", "MEDIUM")).upper()
        if diff not in ALLOWED_DIFFICULTIES:
            diff = "MEDIUM"
        questions.append(
            {
                "text": text[:600],
                "category": cat,
                "difficulty": diff,
                "expected_concepts": _str_list(q.get("expected_concepts", []), max_items=6, max_len=120),
                "source_file": source_file[:300],
            }
        )
    return {
        "summary": str(data.get("summary", "")).strip()[:1200],
        "architecture": str(data.get("architecture", "")).strip()[:1200],
        "technologies": _str_list(data.get("technologies", []), max_items=15, max_len=80),
        "questions": questions,
    }


def validate_project_eval(data: dict, payload: dict | None = None) -> dict:
    if not isinstance(data, dict):
        raise ValueError("Project evaluation must be an object.")
    ans_raw = data.get("answer_scores", [])
    answer_scores = []
    if isinstance(ans_raw, list):
        for item in ans_raw[:12]:
            if isinstance(item, dict) and "question_id" in item:
                answer_scores.append(
                    {
                        "question_id": item["question_id"],
                        "score": round(float(_num(item.get("score", 0), 0, 100, "answer.score")), 1),
                        "feedback": str(item.get("feedback", "")).strip()[:600],
                    }
                )
    return {
        "documentation_score": round(float(_num(data.get("documentation_score", 0), 0, 100, "documentation_score")), 1),
        "architecture_score": round(float(_num(data.get("architecture_score", 0), 0, 100, "architecture_score")), 1),
        "code_quality_score": round(float(_num(data.get("code_quality_score", 0), 0, 100, "code_quality_score")), 1),
        "technology_score": round(float(_num(data.get("technology_score", 0), 0, 100, "technology_score")), 1),
        "answer_scores": answer_scores,
        "strengths": _str_list(data.get("strengths", []), max_items=6, max_len=300),
        "weaknesses": _str_list(data.get("weaknesses", []), max_items=6, max_len=300),
        "feedback": str(data.get("feedback", "")).strip()[:1500],
    }


def validate_short_answer(data: dict, payload: dict | None = None) -> dict:
    if not isinstance(data, dict):
        raise ValueError("Short answer evaluation must be an object.")
    ratio = _num(data.get("score_ratio", 0), 0.0, 1.0, "score_ratio")
    return {
        "score_ratio": round(float(ratio), 3),
        "feedback": str(data.get("feedback", "")).strip()[:800],
    }


def validate_roadmap_text(data: dict, payload: dict | None = None) -> dict:
    if not isinstance(data, dict):
        raise ValueError("Roadmap text output must be an object.")
    desc_raw = data.get("descriptions", {})
    descriptions = {}
    if isinstance(desc_raw, dict):
        for k, v in desc_raw.items():
            descriptions[str(k)[:100]] = str(v).strip()[:400]
    return {"descriptions": descriptions}
