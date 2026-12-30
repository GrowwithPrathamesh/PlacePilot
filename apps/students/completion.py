"""Pure Student Profile Completion Engine. Zero Django imports."""

DEFAULT_PROFILE_WEIGHTS = {
    "personal": 15,
    "academic": 20,
    "technical": 25,
    "career": 15,
    "professional": 25,
}


def compute_profile_completion(data: dict, weights: dict = None) -> dict:
    w = weights or DEFAULT_PROFILE_WEIGHTS
    personal = bool(
        str(data.get("first_name") or "").strip()
        and str(data.get("last_name") or "").strip()
        and str(data.get("phone") or "").strip()
        and str(data.get("location") or "").strip()
    )
    has_12th_or_dip = data.get("twelfth_percentage") is not None or data.get("diploma_percentage") is not None
    academic = bool(
        data.get("department_id")
        and str(data.get("enrollment_number") or "").strip()
        and data.get("graduation_year")
        and data.get("tenth_percentage") is not None
        and has_12th_or_dip
        and data.get("cgpa") is not None
        and data.get("active_backlogs") is not None
        and data.get("total_backlogs") is not None
    )
    technical = bool(data.get("has_skills"))
    career = bool(data.get("target_role_id") and (data.get("hours_per_week") or 0) > 0)
    professional = bool(
        str(data.get("github_url") or "").strip()
        or str(data.get("linkedin_url") or "").strip()
        or str(data.get("portfolio_url") or "").strip()
        or data.get("has_resume")
        or data.get("has_projects")
    )
    sections = {
        "personal": personal,
        "academic": academic,
        "technical": technical,
        "career": career,
        "professional": professional,
    }
    total = sum(int(w.get(k, 0)) for k, ok in sections.items() if ok)
    return {"total": total, "percentage": min(100, total), "sections": sections}
