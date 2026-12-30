"""Pure Company Eligibility Engine — NO AI ever. Zero Django imports."""

DEFAULT_ALIASES = {
    "COMPUTER ENGINEERING": "CSE",
    "COMPUTER SCIENCE": "CSE",
    "COMPUTER SCIENCE AND ENGINEERING": "CSE",
    "CSE": "CSE",
    "INFORMATION TECHNOLOGY": "IT",
    "IT": "IT",
    "ECE": "ECE",
    "ENTC": "ECE",
    "ELECTRONICS AND COMMUNICATION": "ECE",
    "ELECTRONICS AND TELECOMMUNICATION": "ECE",
}


def normalize_branch(name, aliases=None):
    if not name:
        return None
    key = str(name).strip().upper()
    mapping = aliases or DEFAULT_ALIASES
    return mapping.get(key, key)


def _compare(op: str, actual, required) -> bool:
    if op == "IN":
        if not isinstance(required, (list, tuple, set)):
            return False
        return str(actual).upper() in {str(r).upper() for r in required}
    try:
        na = float(actual)
        nr = float(required)
        if op == "GTE":
            return na >= nr
        if op == "LTE":
            return na <= nr
        if op == "EQ":
            return na == nr
    except (TypeError, ValueError):
        if op == "EQ":
            return str(actual).upper() == str(required).upper()
        return False
    return False


def _one(criterion: dict, student: dict):
    val = student.get(criterion["type"])
    if val is None or val == "":
        return "MISSING", None
    return ("PASS" if _compare(criterion["op"], val, criterion["value"]) else "FAIL"), val


def evaluate_eligibility(criteria: list, student: dict) -> dict:
    """Rule-based eligibility evaluation with any-of group support (12th OR diploma)."""
    results = []
    groups = {}

    for c in criteria:
        status, val = _one(c, student)
        row = {
            "type": c["type"],
            "required": c["value"],
            "student_value": val,
            "status": status,
            "mandatory": bool(c.get("mandatory", True)),
            "group": c.get("group") or None,
            "description": c.get("description", ""),
        }
        grp = c.get("group")
        if grp:
            groups.setdefault(grp, []).append(row)
        else:
            results.append(row)

    for name, rows in groups.items():
        statuses = [r["status"] for r in rows]
        if "PASS" in statuses:
            g = "PASS"
        elif "FAIL" in statuses:
            g = "FAIL"
        else:
            g = "MISSING"
        results.append(
            {
                "type": name,
                "required": [r["required"] for r in rows],
                "student_value": [r["student_value"] for r in rows],
                "status": g,
                "mandatory": any(r["mandatory"] for r in rows),
                "group": name,
                "description": " OR ".join(r.get("description") or f"{r['type']} >= {r['required']}" for r in rows),
            }
        )

    mandatory_rows = [r for r in results if r["mandatory"]]
    if any(r["status"] == "FAIL" for r in mandatory_rows):
        overall = "NOT_ELIGIBLE"
    elif any(r["status"] == "MISSING" for r in mandatory_rows):
        overall = "INSUFFICIENT_INFORMATION"
    elif any((not r["mandatory"]) and r["status"] == "FAIL" for r in results):
        overall = "CONDITIONALLY_ELIGIBLE"
    else:
        overall = "ELIGIBLE"

    return {"overall": overall, "criteria": results}
