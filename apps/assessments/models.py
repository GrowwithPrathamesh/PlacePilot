import uuid
from django.db import models


class Assessment(models.Model):
    CATEGORY_CHOICES = [
        ("TECHNICAL", "Technical"),
        ("APTITUDE", "Aptitude"),
        ("COMPANY", "Company"),
        ("SKILL_QUIZ", "Skill Quiz"),
    ]
    DIFFICULTY_CHOICES = [
        ("EASY", "Easy"),
        ("MEDIUM", "Medium"),
        ("HARD", "Hard"),
    ]
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    title = models.CharField(max_length=160)
    description = models.TextField(blank=True, default="")
    category = models.CharField(max_length=20, choices=CATEGORY_CHOICES, db_index=True)
    topic = models.CharField(max_length=80)
    job_role = models.ForeignKey("skills.JobRole", null=True, blank=True, on_delete=models.SET_NULL, related_name="assessments")
    company = models.ForeignKey("companies.Company", null=True, blank=True, on_delete=models.SET_NULL, related_name="assessments")
    difficulty = models.CharField(max_length=12, choices=DIFFICULTY_CHOICES, default="MEDIUM")
    duration_minutes = models.IntegerField(default=20)
    total_marks = models.DecimalField(max_digits=7, decimal_places=2, default=0)
    negative_marking = models.DecimalField(max_digits=5, decimal_places=2, default=0)
    is_published = models.BooleanField(default=True)
    is_demo = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "assessments"
        ordering = ["category", "title"]

    def __str__(self):
        return self.title


class Question(models.Model):
    TYPE_CHOICES = [
        ("MCQ_SINGLE", "Single Choice MCQ"),
        ("MCQ_MULTIPLE", "Multiple Choice MCQ"),
        ("SHORT_ANSWER", "Short Answer"),
        ("CODING", "Coding Explanation"),
    ]
    DIFFICULTY_CHOICES = [
        ("EASY", "Easy"),
        ("MEDIUM", "Medium"),
        ("HARD", "Hard"),
    ]
    assessment = models.ForeignKey(Assessment, on_delete=models.CASCADE, related_name="questions")
    question_text = models.TextField()
    question_type = models.CharField(max_length=16, choices=TYPE_CHOICES, default="MCQ_SINGLE")
    topic = models.CharField(max_length=80)
    difficulty = models.CharField(max_length=12, choices=DIFFICULTY_CHOICES, default="MEDIUM")
    marks = models.DecimalField(max_digits=5, decimal_places=2, default=1)
    explanation = models.TextField(blank=True, default="")
    expected_answer = models.TextField(blank=True, default="")

    class Meta:
        db_table = "questions"


class QuestionOption(models.Model):
    question = models.ForeignKey(Question, on_delete=models.CASCADE, related_name="options")
    option_text = models.TextField()
    is_correct = models.BooleanField(default=False)

    class Meta:
        db_table = "question_options"


class QuestionSkill(models.Model):
    question = models.ForeignKey(Question, on_delete=models.CASCADE, related_name="skill_links")
    skill = models.ForeignKey("skills.Skill", on_delete=models.PROTECT)

    class Meta:
        db_table = "question_skills"
        constraints = [
            models.UniqueConstraint(fields=["question", "skill"], name="uniq_question_skill"),
        ]


class AssessmentAttempt(models.Model):
    STATUS_CHOICES = [
        ("IN_PROGRESS", "In Progress"),
        ("SUBMITTED", "Submitted"),
        ("AUTO_SUBMITTED", "Auto Submitted"),
        ("ABANDONED", "Abandoned"),
    ]
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    student = models.ForeignKey("students.StudentProfile", on_delete=models.CASCADE, related_name="assessment_attempts")
    assessment = models.ForeignKey(Assessment, on_delete=models.CASCADE, related_name="attempts")
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="IN_PROGRESS")
    started_at = models.DateTimeField()
    deadline_at = models.DateTimeField()
    submitted_at = models.DateTimeField(null=True, blank=True)
    total_score = models.DecimalField(max_digits=7, decimal_places=2, default=0)
    score_percentage = models.DecimalField(max_digits=5, decimal_places=1, default=0)
    accuracy_percentage = models.DecimalField(max_digits=5, decimal_places=1, default=0)
    correct_count = models.IntegerField(default=0)
    attempted_count = models.IntegerField(default=0)
    is_valid_for_readiness = models.BooleanField(default=False)
    time_taken_seconds = models.IntegerField(default=0)
    recommendation = models.CharField(max_length=24, blank=True, null=True)
    question_order = models.JSONField(default=list)

    class Meta:
        db_table = "assessment_attempts"
        ordering = ["-started_at"]
        indexes = [models.Index(fields=["student", "started_at"])]


class StudentAnswer(models.Model):
    attempt = models.ForeignKey(AssessmentAttempt, on_delete=models.CASCADE, related_name="answers")
    question = models.ForeignKey(Question, on_delete=models.CASCADE)
    selected_option_ids = models.JSONField(default=list)
    text_answer = models.TextField(blank=True, default="")
    evaluated_score = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    is_correct = models.BooleanField(null=True, blank=True)
    feedback = models.TextField(blank=True, default="")

    class Meta:
        db_table = "student_answers"
        constraints = [
            models.UniqueConstraint(fields=["attempt", "question"], name="uniq_attempt_question"),
        ]
