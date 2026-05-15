from functools import wraps

from rest_framework import status
from rest_framework.response import Response


def role_required(role):
    """Декоратор для view: проверяет request.user.role == role."""
    def decorator(view_method):
        @wraps(view_method)
        def wrapper(self, request, *args, **kwargs):
            if getattr(request.user, "role", None) != role:
                return Response({"detail": "Доступ запрещен."}, status=status.HTTP_403_FORBIDDEN)
            return view_method(self, request, *args, **kwargs)
        return wrapper
    return decorator
