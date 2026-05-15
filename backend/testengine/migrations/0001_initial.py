from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    initial = True

    dependencies = [
        ("accounts", "0001_initial"),
    ]

    operations = [
        migrations.CreateModel(
            name="TestDraft",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("title", models.CharField(max_length=255)),
                ("topic", models.CharField(blank=True, max_length=128)),
                ("difficulty", models.CharField(blank=True, max_length=64)),
                ("source_text_snapshot", models.TextField(blank=True)),
                (
                    "status",
                    models.CharField(
                        choices=[("draft", "Черновик"), ("published", "Опубликован")],
                        default="draft",
                        max_length=16,
                    ),
                ),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                (
                    "teacher",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="test_drafts",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
            ],
            options={
                "db_table": "test_drafts",
                "ordering": ("-created_at",),
            },
        ),
        migrations.CreateModel(
            name="Question",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("question_text", models.TextField()),
                ("topic", models.CharField(blank=True, max_length=128)),
                ("explanation", models.TextField(blank=True)),
                ("correct_option_index", models.IntegerField()),
                ("ordering", models.PositiveIntegerField(default=0)),
                ("question_type", models.CharField(default="mcq", max_length=16)),
                (
                    "draft",
                    models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="questions", to="testengine.testdraft"),
                ),
            ],
            options={
                "db_table": "test_questions",
                "ordering": ("ordering", "id"),
            },
        ),
        migrations.CreateModel(
            name="MCQOption",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("option_index", models.PositiveIntegerField()),
                ("option_text", models.TextField()),
                (
                    "question",
                    models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="options", to="testengine.question"),
                ),
            ],
            options={
                "db_table": "mcq_options",
                "ordering": ("option_index", "id"),
            },
        ),
        migrations.AddConstraint(
            model_name="mcqoption",
            constraint=models.UniqueConstraint(fields=("question", "option_index"), name="uniq_question_option_index"),
        ),
    ]

