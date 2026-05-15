from django.contrib.auth.models import AbstractUser
from django.core.validators import MinLengthValidator, RegexValidator
from django.db import models


class User(AbstractUser):
    ROLE_TEACHER = "teacher"
    ROLE_STUDENT = "student"

    ROLE_CHOICES = [
        (ROLE_TEACHER, "Учитель"),
        (ROLE_STUDENT, "Студент"),
    ]

    username = models.CharField(
        "логин",
        max_length=150,
        unique=True,
        validators=[MinLengthValidator(3, message="Имя пользователя должно содержать минимум 3 символа.")],
    )
    email = models.EmailField("email", unique=True)
    full_name = models.CharField("ФИО", max_length=255, blank=True)
    role = models.CharField(
        "роль",
        max_length=20,
        choices=ROLE_CHOICES,
        default=ROLE_STUDENT,
    )
    created_at = models.DateTimeField("дата создания", auto_now_add=True)

    password = models.CharField(
        "пароль",
        max_length=128,
        validators=[
            MinLengthValidator(8, message="Пароль должен содержать минимум 8 символов."),
            RegexValidator(
                regex=r".*\d",
                message="Пароль должен содержать хотя бы одну цифру.",
            ),
            RegexValidator(
                regex=r".*[A-Z]",
                message="Пароль должен содержать хотя бы одну заглавную букву.",
            ),
        ],
    )

    class Meta:
        db_table = "users"

    def __str__(self) -> str:
        return self.username

