"""Deterministic rule-based / template fallbacks when AI is offline or fails."""

from apps.skills.models import Skill

INTERVIEW_QUESTION_BANK = {
    "TECHNICAL": [
        {
            "question": "How does HashMap work internally in Java (or dict in Python), and how are hash collisions resolved?",
            "category": "Data Structures",
            "expected_concepts": ["hash function", "buckets", "chaining / open addressing", "load factor", "O(1) average lookup"],
        },
        {
            "question": "Explain the difference between an abstract class and an interface, and when you would choose each.",
            "category": "OOP",
            "expected_concepts": ["multiple inheritance", "shared state/constructors", "contract vs base class", "default methods"],
        },
        {
            "question": "What are ACID properties in relational databases, and give a real-world example of why Atomicity matters?",
            "category": "DBMS",
            "expected_concepts": ["Atomicity", "Consistency", "Isolation", "Durability", "bank transfer rollback"],
        },
        {
            "question": "Compare ArrayList and LinkedList in terms of time complexity and memory locality.",
            "category": "DSA",
            "expected_concepts": ["O(1) random access", "cache locality", "insertion/deletion cost", "pointer overhead"],
        },
        {
            "question": "Explain the difference between REST PUT and PATCH, and what idempotency means in HTTP APIs.",
            "category": "Web & APIs",
            "expected_concepts": ["full replacement", "partial update", "safe vs idempotent", "repeated request outcome"],
        },
        {
            "question": "What is a database index, how does a B-Tree index speed up reads, and what is the trade-off on writes?",
            "category": "DBMS",
            "expected_concepts": ["O(log n) lookup", "balanced tree", "write amplification", "storage overhead"],
        },
        {
            "question": "How would you detect a cycle in a singly linked list using O(1) extra space?",
            "category": "DSA",
            "expected_concepts": ["Floyd slow/fast pointers", "two pointers", "O(n) time", "O(1) space"],
        },
    ],
    "HR": [
        {
            "question": "Walk me through a challenging project you worked on and how you handled a setback or blocker.",
            "category": "Behavioral",
            "expected_concepts": ["STAR structure", "specific action", "ownership", "measurable result", "lesson learned"],
        },
        {
            "question": "Tell me about a time you disagreed with a teammate during a group project. How did you resolve it?",
            "category": "Teamwork",
            "expected_concepts": ["active listening", "data-driven discussion", "compromise", "positive outcome"],
        },
        {
            "question": "Why are you interested in this role, and how have you been preparing for it over the past semester?",
            "category": "Motivation",
            "expected_concepts": ["role alignment", "concrete preparation", "growth mindset", "realistic goals"],
        },
        {
            "question": "Describe a skill or technology you had to learn quickly under a tight deadline.",
            "category": "Adaptability",
            "expected_concepts": ["learning strategy", "prioritization", "practical output", "reflection"],
        },
        {
            "question": "Where do you see your technical growth over the next two years?",
            "category": "Career Goals",
            "expected_concepts": ["depth in fundamentals", "production ownership", "collaboration", "realism"],
        },
    ],
    "APTITUDE": [
        {
            "question": "A train 150m long passes a pole in 15 seconds. What is its speed in km/hr? Walk through your steps.",
            "category": "Quantitative",
            "expected_concepts": ["150/15 = 10 m/s", "multiply by 18/5", "36 km/hr", "unit conversion"],
        },
        {
            "question": "Two pipes can fill a tank in 12 hours and 18 hours. If opened together, how long will they take?",
            "category": "Quantitative",
            "expected_concepts": ["rates 1/12 + 1/18", "5/36 per hour", "7.2 hours"],
        },
        {
            "question": "If a product price rises by 25% and then drops by 20%, what is the net percentage change?",
            "category": "Quantitative",
            "expected_concepts": ["base 100 -> 125 -> 100", "0% net change", "multiplicative reasoning"],
        },
        {
            "question": "In a row of students, Amit is 12th from the left and 15th from the right. How many students are in the row?",
            "category": "Logical",
            "expected_concepts": ["12 + 15 - 1", "26 students", "avoid double-counting"],
        },
        {
            "question": "Explain why 'All A are B' and 'Some B are C' does NOT guarantee 'Some A are C'.",
            "category": "Logical",
            "expected_concepts": ["Venn diagram overlap", "disjoint subsets", "counterexample"],
        },
    ],
}


_SKILL_SYNONYMS = {
    "java": ["java"], "python": ["python"], "sql": ["sql", "mysql", "postgresql", "sqlite", "oracle"],
    "dsa": ["data structures", "algorithms", "dsa", "leetcode"], "oop": ["oop", "object oriented", "object-oriented"],
    "git": ["git", "github"], "html": ["html"], "css": ["css", "bootstrap", "tailwind"],
    "javascript": ["javascript", "js", "node", "react", "angular", "vue"], "django": ["django"], "flask": ["flask"],
    "spring boot": ["spring boot", "springboot", "spring"], "rest api": ["rest api", "restful", "rest "],
    "dbms": ["dbms", "database management"], "c++": ["c++"], "excel": ["excel"], "pandas": ["pandas"],
    "statistics": ["statistics"], "machine learning": ["machine learning", "scikit"],
}
_SECTION_WORDS = {
    "education": ("education", "academic", "qualification"),
    "skills": ("skill", "technologies", "technical"),
    "projects": ("project",),
    "certs": ("certif", "courses", "training", "achievement"),
    "experience": ("experience", "internship", "work"),
}


def _split_sections(text: str) -> dict:
    sections, current = {"top": []}, "top"
    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        key = None
        if len(line) <= 40 and not line.endswith("."):
            low = line.lower().strip(":- ")
            for name, words in _SECTION_WORDS.items():
                if any(low.startswith(w) or low == w for w in words):
                    key = name
                    break
        if key:
            current = key
            sections.setdefault(current, [])
        else:
            sections.setdefault(current, []).append(line)
    return sections


def fallback_resume(payload: dict) -> dict:
    """Rule-based resume reader (used when no AI key is configured or AI is unavailable)."""
    import re

    resume_text = str(payload.get("resume_text", ""))
    target_role = str(payload.get("target_role", "your target role"))
    lower = resume_text.lower()
    sec = _split_sections(resume_text)

    matched = []
    try:
        names = list(Skill.objects.filter(is_active=True).values_list("name", flat=True))
    except Exception:
        names = ["Java", "Python", "SQL", "DSA", "OOP", "HTML", "CSS", "JavaScript", "Git"]
    for name in names:
        key = name.lower().replace(" and dbms", "").strip()
        words = _SKILL_SYNONYMS.get(key, [key])
        if any(re.search(r"(?<![a-z0-9+])" + re.escape(w.strip()) + r"(?![a-z0-9])", lower) for w in words):
            matched.append(name)

    education = []
    for line in sec.get("education", [])[:6]:
        year = re.search(r"(19|20)\d{2}", line)
        score = re.search(r"(\d{1,2}(?:\.\d+)?)\s*(%|cgpa|gpa)", line, re.I)
        education.append({
            "degree": line[:120], "institute": "", "year": year.group(0) if year else "",
            "score": (score.group(0) if score else ""),
        })

    projects = []
    for line in sec.get("projects", []):
        head = re.split(r"\s[-:\u2013\u2014]\s|:", line, maxsplit=1)
        if len(head) == 2 and len(head[0]) <= 60:
            techs = [n for n in names if n.lower() in line.lower()][:6]
            projects.append({"name": head[0].strip(), "summary": head[1].strip()[:300], "technologies": techs})
    projects = projects[:6]

    certs = [l[:140] for l in sec.get("certs", [])][:10]
    has_github = "github.com" in lower
    relevance = min(95, 35 + len(matched) * 5 + (10 if projects else 0) + (6 if has_github else 0) + (4 if certs else 0))

    missing = []
    if not education:
        missing.append("No clear Education section found. Add degree, college, year and CGPA.")
    if not projects:
        missing.append("No Projects section found. Add 2 to 3 projects with technologies used.")
    if not has_github:
        missing.append("Add your GitHub profile link.")
    if not certs:
        missing.append("Add certifications or courses if you have any.")
    if len(matched) < 4:
        missing.append("Few technical skills were detected. List your skills clearly in a Skills section.")

    return {
        "education": education,
        "technical_skills": matched,
        "projects": projects,
        "certifications": certs,
        "strengths": [f"{len(matched)} technical skills detected from your resume text."] if matched else [],
        "missing_information": missing,
        "suggestions": [
            f"Tailor the first lines of each project toward {target_role}.",
            "Start every bullet with an action verb and add a number (users, speed, accuracy).",
            "Keep the resume to one page with clear headings: Education, Skills, Projects, Certifications.",
        ],
        "role_relevance_score": relevance,
    }


def fallback_interview_question(payload: dict) -> dict:
    interview_type = str(payload.get("interview_type", "TECHNICAL")).upper()
    previous = payload.get("previous_questions", [])
    if isinstance(previous, str):
        previous = [line.strip() for line in previous.splitlines() if line.strip()]
    bank = INTERVIEW_QUESTION_BANK.get(interview_type, INTERVIEW_QUESTION_BANK["TECHNICAL"])
    unused = [q for q in bank if q["question"] not in previous]
    picked = unused[0] if unused else bank[len(previous) % len(bank)]
    return {
        "question": picked["question"],
        "category": picked["category"],
        "expected_concepts": list(picked["expected_concepts"]),
        "is_follow_up": False,
    }


def fallback_interview_eval(payload: dict) -> dict:
    interview_type = str(payload.get("interview_type", "TECHNICAL")).upper()
    answer = str(payload.get("answer_text", "")).strip()
    concepts = payload.get("expected_concepts", [])
    if isinstance(concepts, str):
        concepts = [c.strip() for c in concepts.split(",") if c.strip()]

    words = len([w for w in answer.split() if w])
    lower = answer.lower()
    hits = 0
    for c in concepts:
        key = c.lower().split()[0] if c.split() else ""
        if len(key) > 2 and key in lower:
            hits += 1
    ratio = (hits / len(concepts)) if concepts else 0.5
    if words == 0:
        base = 0
    elif words < 8:
        base = 28
    else:
        base = min(88, round(42 + ratio * 38 + min(10, words / 6)))

    def clamp(val, lo=10, hi=92):
        return float(max(lo, min(hi, val))) if words > 0 else 0.0

    if interview_type == "TECHNICAL":
        components = {
            "correctness": clamp(base),
            "relevance": clamp(base + 4, 15, 92),
            "clarity": clamp(base + 2 if words >= 20 else base - 6, 15, 90),
            "completeness": clamp(round(base * (1.0 if words >= 30 else 0.78)), 10, 90),
        }
    elif interview_type == "HR":
        components = {
            "relevance": clamp(base + 3, 15, 92),
            "clarity": clamp(base, 15, 90),
            "structure": clamp(base + 2 if words >= 25 else base - 8, 15, 90),
            "professionalism": clamp(base + 6, 20, 92),
        }
    else:
        components = {
            "correctness": clamp(base),
            "reasoning": clamp(base - 2, 15, 90),
            "explanation": clamp(base + 3 if words >= 18 else base - 6, 15, 90),
        }

    weaknesses = []
    if words < 20:
        weaknesses.append("Answer is brief — expand with reasoning and concrete examples.")
    if hits < len(concepts):
        weaknesses.append("Cover the remaining core concepts listed in the reference answer.")

    return {
        "components": components,
        "strengths": ["Direct attempt addressing the prompt.", "Clear readable structure."] if words >= 15 else ["Attempt recorded."],
        "weaknesses": weaknesses or ["Continue practicing concise, high-impact explanations."],
        "feedback": (
            "Blank response recorded."
            if words == 0
            else "Sample feedback (AI offline): Focus on naming key concepts explicitly and walking through a concrete example."
        ),
        "suggested_answer": (
            f"Key points to cover: {'; '.join(concepts)}. "
            "Structure your answer with definition, mechanism, trade-offs, and a concise example."
        ),
        "ask_follow_up": False,
        "follow_up_question": "",
    }


def fallback_project_questions(payload: dict) -> dict:
    project_name = str(payload.get("project_name", "Repository"))
    languages = payload.get("languages") or {}
    tree_paths = payload.get("tree_paths") or []
    files = payload.get("files") or []
    file_paths = [f["path"] for f in files if isinstance(f, dict) and f.get("path")] or list(tree_paths)

    def pick(idx: int) -> str:
        return file_paths[idx % len(file_paths)] if file_paths else "README.md"

    categories = ["ARCHITECTURE", "API", "DATABASE", "SECURITY", "CONTRIBUTION"]
    questions = []
    for idx, cat in enumerate(categories):
        sf = pick(idx)
        templates = {
            "ARCHITECTURE": f"Explain the primary responsibility of {sf} and how it interacts with other modules.",
            "API": f"How does {sf} validate inputs and handle errors when unexpected data arrives?",
            "DATABASE": f"Describe how data persistence or state flow is organized starting from {sf}.",
            "SECURITY": f"What safeguard or permission check would you strengthen in {sf} before production?",
            "CONTRIBUTION": f"Which part of {sf} did you implement yourself, and what alternative design did you consider?",
        }
        questions.append(
            {
                "text": templates[cat],
                "category": cat,
                "difficulty": "EASY" if idx < 2 else ("MEDIUM" if idx < 4 else "HARD"),
                "expected_concepts": ["responsibility", "data flow", "error handling", "trade-offs"],
                "source_file": sf,
            }
        )

    lang_list = list(languages.keys()) if isinstance(languages, dict) else []
    return {
        "summary": f"Sample summary (AI offline) for {project_name}: detected {', '.join(lang_list) or 'source files'} across {len(tree_paths)} files.",
        "architecture": "Layered repository structure detected from fetched files. Verify separation between entry points, business logic, and data access.",
        "technologies": lang_list[:8],
        "questions": questions,
    }


def fallback_project_eval(payload: dict) -> dict:
    readme_length = int(payload.get("readme_length", 0))
    tree_paths = payload.get("tree_paths") or []
    qa = payload.get("qa") or []
    answer_scores = []
    for item in qa:
        ans = str(item.get("student_answer", "")).strip()
        words = len([w for w in ans.split() if w])
        score = 0 if words == 0 else min(86, round(35 + min(50, words * 1.4)))
        answer_scores.append(
            {
                "question_id": item.get("question_id"),
                "score": float(score),
                "feedback": (
                    "Brief answer; add file-specific details."
                    if words < 12
                    else "Sample feedback (AI offline): Clear explanation grounded in your repository."
                ),
            }
        )
    return {
        "documentation_score": 78.0 if readme_length > 400 else (60.0 if readme_length > 100 else 38.0),
        "architecture_score": 76.0 if len(tree_paths) >= 6 else 58.0,
        "code_quality_score": 72.0,
        "technology_score": 75.0,
        "answer_scores": answer_scores,
        "strengths": ["Public repository fetched cleanly without execution.", "Structured project layout detected."],
        "weaknesses": (
            (["README could explain setup steps and architecture more clearly."] if readme_length < 250 else [])
            + ["Re-evaluate with live AI for deeper file-level code review feedback."]
        ),
        "feedback": "Sample feedback (AI offline): Evaluation combines fetched repo structure with rubric scoring on your cross-question answers.",
    }


def fallback_short_answer(payload: dict) -> dict:
    ans = str(payload.get("student_answer", "")).strip()
    words = len([w for w in ans.split() if w])
    ratio = 0.0 if words == 0 else (0.35 if words < 8 else 0.72)
    return {
        "score_ratio": ratio,
        "feedback": "Sample feedback (AI offline) — code was not executed. Compare your reasoning against the reference explanation.",
    }


def fallback_roadmap_text(payload: dict) -> dict:
    skills = payload.get("skills") or []
    return {
        "descriptions": {
            str(s): f"Focus on core interview patterns in {s} and complete a short timed quiz after studying."
            for s in skills
        }
    }
