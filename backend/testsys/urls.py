from django.contrib import admin
from django.urls import include, path

from testsys.llm_views import QuestionGeneratorView

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/auth/", include("accounts.urls")),
    path("api/question-generator/generate/", QuestionGeneratorView.as_view()),
    path("api/testengine/", include("testengine.urls")),
]

