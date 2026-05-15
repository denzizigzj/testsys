from django.contrib.auth import authenticate
from django.utils.translation import gettext_lazy as _
from rest_framework import serializers

from .models import User


class RegisterSerializer(serializers.ModelSerializer):
    password = serializers.CharField(
        write_only=True,
        style={"input_type": "password"},
        error_messages={
            "blank": "Пароль обязателен.",
            "required": "Пароль обязателен.",
        },
    )
    password_confirm = serializers.CharField(
        write_only=True,
        style={"input_type": "password"},
        error_messages={
            "blank": "Подтверждение пароля обязательно.",
            "required": "Подтверждение пароля обязательно.",
        },
    )

    class Meta:
        model = User
        fields = ("username", "email", "password", "password_confirm", "full_name", "role")

        extra_kwargs = {
            "username": {
                "error_messages": {
                    "blank": "Имя пользователя обязательно.",
                    "required": "Имя пользователя обязательно.",
                    "unique": "Пользователь с таким именем уже существует.",
                }
            },
            "email": {
                "error_messages": {
                    "blank": "Email обязателен.",
                    "required": "Email обязателен.",
                    "invalid": "Неверный формат email.",
                    "unique": "Пользователь с таким email уже существует.",
                }
            },
            "role": {
                "error_messages": {
                    "invalid_choice": "Недопустимая роль.",
                    "blank": "Роль обязательна.",
                    "required": "Роль обязательна.",
                }
            },
        }

    def validate(self, attrs):
        password = attrs.get("password")
        password_confirm = attrs.pop("password_confirm", None)

        if password != password_confirm:
            raise serializers.ValidationError({"password_confirm": "Пароли не совпадают."})

        return attrs

    def create(self, validated_data):
        password = validated_data.pop("password")
        user = User(**validated_data)
        user.set_password(password)
        user.full_clean()
        user.save()
        return user


class LoginSerializer(serializers.Serializer):
    email = serializers.EmailField(
        error_messages={
            "blank": "Email обязателен.",
            "required": "Email обязателен.",
            "invalid": "Неверный формат email.",
        }
    )
    password = serializers.CharField(
        style={"input_type": "password"},
        error_messages={
            "blank": "Пароль обязателен.",
            "required": "Пароль обязателен.",
        },
    )

    def validate(self, attrs):
        email = attrs.get("email")
        password = attrs.get("password")

        if email and password:
            try:
                user_obj = User.objects.get(email=email)
                username = user_obj.username
            except User.DoesNotExist:
                username = None

            user = authenticate(request=self.context.get("request"), username=username, password=password)
            if not user:
                msg = _("Неверный email или пароль.")
                raise serializers.ValidationError(msg, code="authorization")
        else:
            msg = _("Необходимо указать email и пароль.")
            raise serializers.ValidationError(msg, code="authorization")

        attrs["user"] = user
        return attrs


class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ("id", "username", "email", "full_name", "role", "created_at")
