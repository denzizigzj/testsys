from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("testengine", "0002_testattempt_testanswer"),
    ]

    operations = [
        migrations.AddField(
            model_name="testdraft",
            name="time_limit_minutes",
            field=models.PositiveIntegerField(
                default=30,
                help_text="Максимальное время прохождения теста одним студентом (минуты).",
            ),
        ),
    ]
