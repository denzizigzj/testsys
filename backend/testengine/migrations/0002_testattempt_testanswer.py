from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):

    dependencies = [
        ("accounts", "0001_initial"),
        ("testengine", "0001_initial"),
    ]

    operations = [
        migrations.CreateModel(
            name="TestAttempt",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                (
                    "status",
                    models.CharField(
                        choices=[("in_progress", "В процессе"), ("submitted", "Завершена")],
                        default="in_progress",
                        max_length=16,
                    ),
                ),
                ("started_at", models.DateTimeField(auto_now_add=True)),
                ("finished_at", models.DateTimeField(blank=True, null=True)),
                ("score_correct", models.PositiveIntegerField(blank=True, null=True)),
                ("score_total", models.PositiveIntegerField(blank=True, null=True)),
                (
                    "student",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="test_attempts",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
                (
                    "test",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="attempts",
                        to="testengine.testdraft",
                    ),
                ),
            ],
            options={
                "db_table": "test_attempts",
                "ordering": ("-started_at",),
            },
        ),
        migrations.CreateModel(
            name="TestAnswer",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("selected_option_index", models.IntegerField()),
                ("is_correct", models.BooleanField()),
                (
                    "attempt",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="answers",
                        to="testengine.testattempt",
                    ),
                ),
                (
                    "question",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="student_answers",
                        to="testengine.question",
                    ),
                ),
            ],
            options={
                "db_table": "test_answers",
                "unique_together": {("attempt", "question")},
            },
        ),
        migrations.AddIndex(
            model_name="testattempt",
            index=models.Index(fields=["student", "test", "status"], name="test_attempts_student_test_status_idx"),
        ),
    ]
