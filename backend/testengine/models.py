from django.conf import settings
from django.db import models


class TestDraft(models.Model):
    teacher = models.ForeignKey(settings.AUTH_USER_MODEL, related_name="test_drafts", on_delete=models.CASCADE)
    title = models.CharField(max_length=255)
    topic = models.CharField(max_length=128, blank=True)
    difficulty = models.CharField(max_length=64, blank=True)
    source_text_snapshot = models.TextField(blank=True)

    STATUS_DRAFT = "draft"
    STATUS_PUBLISHED = "published"
    STATUS_CHOICES = [
        (STATUS_DRAFT, "Черновик"),
        (STATUS_PUBLISHED, "Опубликован"),
    ]
    status = models.CharField(max_length=16, choices=STATUS_CHOICES, default=STATUS_DRAFT)

    time_limit_minutes = models.PositiveIntegerField(
        default=30,
        help_text="Максимальное время прохождения теста одним студентом (минуты).",
    )

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "test_drafts"
        ordering = ("-created_at",)

    def __str__(self) -> str:
        return f"{self.title} ({self.status})"


class Question(models.Model):
    draft = models.ForeignKey(TestDraft, related_name="questions", on_delete=models.CASCADE)
    question_text = models.TextField()
    topic = models.CharField(max_length=128, blank=True)
    explanation = models.TextField(blank=True)
    correct_option_index = models.IntegerField()
    ordering = models.PositiveIntegerField(default=0)
    question_type = models.CharField(max_length=16, default="mcq")

    class Meta:
        db_table = "test_questions"
        ordering = ("ordering", "id")

    def __str__(self) -> str:
        return f"Q{self.ordering + 1}: {self.question_text[:50]}"


class MCQOption(models.Model):
    question = models.ForeignKey(Question, related_name="options", on_delete=models.CASCADE)
    option_index = models.PositiveIntegerField()
    option_text = models.TextField()

    class Meta:
        db_table = "mcq_options"
        ordering = ("option_index", "id")
        unique_together = (("question", "option_index"),)

    def __str__(self) -> str:
        return f"Option {self.option_index + 1}"


class TestAttempt(models.Model):
    """Попытка прохождения опубликованного теста студентом."""

    STATUS_IN_PROGRESS = "in_progress"
    STATUS_SUBMITTED = "submitted"
    STATUS_CHOICES = [
        (STATUS_IN_PROGRESS, "В процессе"),
        (STATUS_SUBMITTED, "Завершена"),
    ]

    student = models.ForeignKey(settings.AUTH_USER_MODEL, related_name="test_attempts", on_delete=models.CASCADE)
    test = models.ForeignKey(TestDraft, related_name="attempts", on_delete=models.CASCADE)
    status = models.CharField(max_length=16, choices=STATUS_CHOICES, default=STATUS_IN_PROGRESS)
    started_at = models.DateTimeField(auto_now_add=True)
    finished_at = models.DateTimeField(null=True, blank=True)
    score_correct = models.PositiveIntegerField(null=True, blank=True)
    score_total = models.PositiveIntegerField(null=True, blank=True)

    class Meta:
        db_table = "test_attempts"
        ordering = ("-started_at",)
        indexes = [
            models.Index(fields=["student", "test", "status"]),
        ]

    def __str__(self) -> str:
        return f"Attempt {self.id} ({self.status})"


class TestAnswer(models.Model):
    """Ответ студента на один вопрос в рамках попытки."""

    attempt = models.ForeignKey(TestAttempt, related_name="answers", on_delete=models.CASCADE)
    question = models.ForeignKey(Question, related_name="student_answers", on_delete=models.CASCADE)
    selected_option_index = models.IntegerField()
    is_correct = models.BooleanField()

    class Meta:
        db_table = "test_answers"
        unique_together = (("attempt", "question"),)

    def __str__(self) -> str:
        return f"Answer {self.attempt_id} Q{self.question_id}"

