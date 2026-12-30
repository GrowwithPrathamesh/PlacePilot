"""Skills, job roles, self-ratings, and skill-gap analysis DRF views."""

from django.shortcuts import get_object_or_404
from rest_framework import permissions
from rest_framework.views import APIView

from apps.accounts.permissions import IsActiveUser, IsStudent
from apps.core.responses import api_error, api_ok

from .gap_engine import effective_level
from .models import JobRole, RoleSkill, Skill, SkillGapRun, StudentSkill
from .services import run_skill_gap_analysis


class JobRolesListView(APIView):
    permission_classes = [IsActiveUser]

    def get(self, request):
        student_role_id = None
        if request.user.role == "STUDENT":
            sp = getattr(request.user, "student_profile", None)
            student_role_id = sp.target_role_id if sp else None

        roles = []
        for role in JobRole.objects.filter(is_active=True).prefetch_related("role_skills__skill").order_by("title"):
            req_skills = [
                {
                    "skill_id": rs.skill_id,
                    "skill_name": rs.skill.name,
                    "category": rs.skill.category,
                    "required_level": rs.required_level,
                    "importance": rs.importance,
                    "is_mandatory": rs.is_mandatory,
                }
                for rs in role.role_skills.all()
                if rs.skill.is_active
            ]
            roles.append(
                {
                    "id": role.id,
                    "title": role.title,
                    "slug": role.slug,
                    "domain": role.domain,
                    "description": role.description,
                    "is_selected": role.id == student_role_id,
                    "required_skills": req_skills,
                }
            )
        return api_ok({"results": roles, "selected_role_id": student_role_id})


class JobRoleDetailView(APIView):
    permission_classes = [IsActiveUser]

    def get(self, request, pk):
        role = get_object_or_404(JobRole, pk=pk, is_active=True)
        skills = [
            {
                "skill_id": rs.skill_id,
                "skill_name": rs.skill.name,
                "category": rs.skill.category,
                "required_level": rs.required_level,
                "importance": rs.importance,
                "is_mandatory": rs.is_mandatory,
            }
            for rs in RoleSkill.objects.select_related("skill").filter(job_role=role, skill__is_active=True)
        ]
        return api_ok(
            {
                "id": role.id,
                "title": role.title,
                "slug": role.slug,
                "domain": role.domain,
                "description": role.description,
                "required_skills": skills,
            }
        )


class SkillsListView(APIView):
    permission_classes = [IsActiveUser]

    def get(self, request):
        category = (request.query_params.get("category") or "").strip().upper()
        qs = Skill.objects.filter(is_active=True).order_by("category", "name")
        if category:
            qs = qs.filter(category=category)

        student_ratings = {}
        if request.user.role == "STUDENT":
            sp = getattr(request.user, "student_profile", None)
            if sp:
                for ss in StudentSkill.objects.filter(student=sp):
                    student_ratings[ss.skill_id] = {
                        "self_reported_level": ss.self_reported_level,
                        "assessed_level": ss.assessed_level,
                        "assessed_question_count": ss.assessed_question_count,
                        "effective_level": ss.effective_level,
                        "evidence_status": ss.evidence_status,
                    }

        rows = []
        for s in qs:
            row = {
                "id": s.id,
                "name": s.name,
                "slug": s.slug,
                "category": s.category,
                "description": s.description,
            }
            if request.user.role == "STUDENT":
                row["student_skill"] = student_ratings.get(
                    s.id,
                    {
                        "self_reported_level": None,
                        "assessed_level": None,
                        "assessed_question_count": 0,
                        "effective_level": None,
                        "evidence_status": "NOT_ASSESSED",
                    },
                )
            rows.append(row)
        return api_ok({"results": rows})


class SkillCategoriesView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        return api_ok({"categories": [{"code": c, "label": l} for c, l in Skill.CATEGORY_CHOICES]})


class SelfRatingView(APIView):
    permission_classes = [IsStudent]

    def post(self, request):
        sp = request.user.student_profile
        ratings = (request.data or {}).get("ratings")
        if not isinstance(ratings, list) or not ratings:
            return api_error("Provide a non-empty list of ratings: [{skill_id, level}].")

        updated = 0
        for item in ratings:
            sid = item.get("skill_id")
            lvl = item.get("level")
            if not sid:
                continue
            skill = Skill.objects.filter(id=sid, is_active=True).first()
            if not skill:
                continue
            try:
                lvl_int = int(lvl) if lvl is not None else None
            except (TypeError, ValueError):
                continue
            if lvl_int is not None and not (1 <= lvl_int <= 5):
                return api_error("Skill levels must be between 1 and 5.")

            ss, _ = StudentSkill.objects.get_or_create(student=sp, skill=skill)
            ss.self_reported_level = lvl_int
            eff, status_label = effective_level(ss.self_reported_level, ss.assessed_level)
            ss.effective_level = eff
            ss.evidence_status = status_label
            ss.save()
            updated += 1

        gap_run = None
        if sp.target_role:
            gap_run = run_skill_gap_analysis(sp, sp.target_role, trigger="MANUAL")

        return api_ok(
            {"updated_count": updated, "gap_run_id": str(gap_run.id) if gap_run else None},
            f"Saved {updated} skill rating(s). Note: self-ratings are capped at level 2 until verified by a quiz.",
        )


def _serialize_gap_run(run: SkillGapRun) -> dict:
    mandatory_map = {
        rs.skill_id: (rs.importance, rs.is_mandatory)
        for rs in RoleSkill.objects.filter(job_role=run.job_role)
    }
    summary = {"strong": 0, "moderate": 0, "high": 0, "not_assessed": 0}
    skills_out = []
    for rec in run.records.select_related("skill").all():
        key = rec.gap_class.lower()
        summary[key] = summary.get(key, 0) + 1
        imp, mand = mandatory_map.get(rec.skill_id, (1, False))
        skills_out.append(
            {
                "skill_id": rec.skill_id,
                "skill": rec.skill.name,
                "category": rec.skill.category,
                "required": rec.required_level,
                "effective": rec.effective_level,
                "gap": rec.gap,
                "class": rec.gap_class,
                "importance": imp,
                "mandatory": mand,
                "priority_score": float(rec.priority_score) if rec.priority_score is not None else None,
                "priority": rec.priority,
            }
        )
    skills_out.sort(key=lambda x: (x["priority_score"] is None, -(x["priority_score"] or 0), x["skill"]))
    return {
        "run_id": str(run.id),
        "job_role_id": run.job_role_id,
        "job_role": run.job_role.title,
        "trigger": run.trigger,
        "created_at": run.created_at.isoformat(),
        "summary": summary,
        "skills": skills_out,
    }


class SkillGapAnalysisView(APIView):
    permission_classes = [IsStudent]

    def get(self, request):
        sp = request.user.student_profile
        if not sp.target_role:
            return api_ok({"has_target_role": False, "skills": [], "summary": {"strong": 0, "moderate": 0, "high": 0, "not_assessed": 0}}, "Select a target role first.")
        run = SkillGapRun.objects.filter(student=sp, job_role=sp.target_role).order_by("-created_at").first()
        if not run:
            run = run_skill_gap_analysis(sp, sp.target_role, trigger="MANUAL")
        payload = _serialize_gap_run(run)
        payload["has_target_role"] = True
        return api_ok(payload)

    def post(self, request):
        sp = request.user.student_profile
        if not sp.target_role:
            return api_error("Select a target job role first.")
        run = run_skill_gap_analysis(sp, sp.target_role, trigger="MANUAL")
        payload = _serialize_gap_run(run)
        payload["has_target_role"] = True
        return api_ok(payload, "Skill gap analysis refreshed.")


class SkillGapHistoryView(APIView):
    permission_classes = [IsStudent]

    def get(self, request):
        sp = request.user.student_profile
        runs = SkillGapRun.objects.select_related("job_role").filter(student=sp).order_by("-created_at")[:25]
        return api_ok({"results": [_serialize_gap_run(r) for r in runs]})
