from django.urls import path

from .views import (
    AddQuestionToDraftView,
    CreateTestView,
    PublishDraftView,
    SaveDraftFromLLMView,
    StudentMyResultsView,
    StudentPublishedTestsView,
    StudentStartAttemptView,
    StudentSubmitAttemptView,
    TeacherDraftDetailView,
    TeacherMyTestsView,
    TeacherTestReportView,
)

urlpatterns = [
    path("save-from-llm/", SaveDraftFromLLMView.as_view(), name="save-draft-from-llm"),
    path("draft/<int:draft_id>/publish/", PublishDraftView.as_view(), name="publish-draft"),
    path("my-tests/", TeacherMyTestsView.as_view(), name="teacher-my-tests"),
    path("tests/create/", CreateTestView.as_view(), name="create-test"),
    path("draft/<int:draft_id>/", TeacherDraftDetailView.as_view(), name="teacher-draft-detail"),
    path("draft/<int:draft_id>/questions/", AddQuestionToDraftView.as_view(), name="add-question-to-draft"),
    path("reports/test/<int:test_id>/", TeacherTestReportView.as_view(), name="teacher-test-report"),
    path("student/available/", StudentPublishedTestsView.as_view(), name="student-available-tests"),
    path("student/my-results/", StudentMyResultsView.as_view(), name="student-my-results"),
    path("student/test/<int:test_id>/start/", StudentStartAttemptView.as_view(), name="student-start-attempt"),
    path("student/attempt/<int:attempt_id>/submit/", StudentSubmitAttemptView.as_view(), name="student-submit-attempt"),
]

