from datetime import timedelta

from django.db import transaction
from django.db.models import Max
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import MCQOption, Question, TestAnswer, TestAttempt, TestDraft
from .serializers import (
    AddQuestionSerializer,
    CreateTestSerializer,
    PublishDraftSerializer,
    SaveDraftFromLLMSerializer,
    SubmitAttemptSerializer,
)


def _serialize_questions_for_student(test: TestDraft):
    out = []
    for q in test.questions.prefetch_related("options").all():
        opts = sorted(q.options.all(), key=lambda o: o.option_index)
        out.append(
            {
                "id": q.id,
                "question_text": q.question_text,
                "topic": q.topic or "",
                "options": [{"index": o.option_index, "text": o.option_text} for o in opts],
            }
        )
    return out


class SaveDraftFromLLMView(APIView):
    """
    Сохраняет сгенерированные LLM вопросы как черновик теста.
    """

    permission_classes = [IsAuthenticated]

    def post(self, request):
        if getattr(request.user, "role", None) != "teacher":
            return Response({"detail": "Доступ запрещен."}, status=status.HTTP_403_FORBIDDEN)

        serializer = SaveDraftFromLLMSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        title = data["title"]
        topic = data.get("topic") or ""
        difficulty = data.get("difficulty") or ""
        time_limit_minutes = int(data.get("time_limit_minutes") or 30)
        questions = data["questions"]

        source_text = data.get("source_text") or ""
        with transaction.atomic():
            draft = TestDraft.objects.create(
                teacher=request.user,
                title=title,
                topic=topic,
                difficulty=difficulty,
                time_limit_minutes=time_limit_minutes,
                source_text_snapshot=source_text[:5000],
            )

            for idx, q in enumerate(questions):
                question = Question.objects.create(
                    draft=draft,
                    question_text=q["question_text"],
                    topic=q.get("topic") or "",
                    explanation=q.get("explanation") or "",
                    correct_option_index=q["correct_option_index"],
                    ordering=idx,
                    question_type="mcq",
                )

                for opt_idx, opt_text in enumerate(q["options"]):
                    MCQOption.objects.create(
                        question=question,
                        option_index=opt_idx,
                        option_text=opt_text,
                    )

        return Response({"draft_id": draft.id, "questions_count": len(questions)}, status=201)


class PublishDraftView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, draft_id: int):
        if getattr(request.user, "role", None) != "teacher":
            return Response({"detail": "Доступ запрещен."}, status=status.HTTP_403_FORBIDDEN)

        serializer = PublishDraftSerializer(data={"draft_id": draft_id})
        serializer.is_valid(raise_exception=True)

        draft = get_object_or_404(TestDraft, id=draft_id, teacher=request.user)
        if draft.status == TestDraft.STATUS_PUBLISHED:
            return Response({"detail": "Этот черновик уже опубликован."}, status=200)

        if draft.questions.count() == 0:
            return Response({"detail": "Нельзя опубликовать пустой черновик."}, status=400)

        draft.status = TestDraft.STATUS_PUBLISHED
        draft.save(update_fields=["status"])

        return Response({"draft_id": draft.id, "status": draft.status}, status=200)


class TeacherMyTestsView(APIView):
    """
    Список тестов преподавателя (черновики и опубликованные).
    """

    permission_classes = [IsAuthenticated]

    def get(self, request):
        from rest_framework.pagination import PageNumberPagination
        if getattr(request.user, "role", None) != "teacher":
            return Response({"detail": "Доступ запрещен."}, status=status.HTTP_403_FORBIDDEN)

        drafts = TestDraft.objects.filter(teacher=request.user).order_by("-created_at")
        paginator = PageNumberPagination()
        paginator.page_size = 20
        page = paginator.paginate_queryset(drafts, request)
        if page is not None:
            items = []
            for d in page:
                items.append(
                    {
                        "id": d.id,
                        "title": d.title,
                        "topic": d.topic,
                        "difficulty": d.difficulty,
                        "status": d.status,
                        "created_at": d.created_at,
                        "time_limit_minutes": d.time_limit_minutes,
                        "questions_count": d.questions.count(),
                    }
                )
            return paginator.get_paginated_response(items)

        items = []
        for d in drafts:
            items.append(
                {
                    "id": d.id,
                    "title": d.title,
                    "topic": d.topic,
                    "difficulty": d.difficulty,
                    "status": d.status,
                    "created_at": d.created_at,
                    "time_limit_minutes": d.time_limit_minutes,
                    "questions_count": d.questions.count(),
                }
            )

        return Response(items, status=200)


class StudentPublishedTestsView(APIView):
    """Список опубликованных тестов для студента."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        from rest_framework.pagination import PageNumberPagination
        if getattr(request.user, "role", None) != "student":
            return Response({"detail": "Доступ запрещен."}, status=status.HTTP_403_FORBIDDEN)

        tests = (
            TestDraft.objects.filter(status=TestDraft.STATUS_PUBLISHED)
            .select_related("teacher")
            .order_by("-created_at")
        )
        paginator = PageNumberPagination()
        paginator.page_size = 20
        page = paginator.paginate_queryset(tests, request)
        if page is not None:
            items = []
            for t in page:
                items.append(
                    {
                        "id": t.id,
                        "title": t.title,
                        "topic": t.topic,
                        "difficulty": t.difficulty,
                        "time_limit_minutes": t.time_limit_minutes,
                        "questions_count": t.questions.count(),
                        "teacher_username": t.teacher.username,
                    }
                )
            return paginator.get_paginated_response(items)

        items = []
        for t in tests:
            items.append(
                {
                    "id": t.id,
                    "title": t.title,
                    "topic": t.topic,
                    "difficulty": t.difficulty,
                    "time_limit_minutes": t.time_limit_minutes,
                    "questions_count": t.questions.count(),
                    "teacher_username": t.teacher.username,
                }
            )
        return Response(items, status=status.HTTP_200_OK)


class StudentMyResultsView(APIView):
    """История завершённых попыток студента."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        from rest_framework.pagination import PageNumberPagination
        if getattr(request.user, "role", None) != "student":
            return Response({"detail": "Доступ запрещен."}, status=status.HTTP_403_FORBIDDEN)

        qs = (
            TestAttempt.objects.filter(student=request.user, status=TestAttempt.STATUS_SUBMITTED)
            .select_related("test")
            .order_by("-finished_at")
        )
        paginator = PageNumberPagination()
        paginator.page_size = 20
        page = paginator.paginate_queryset(qs, request)
        if page is not None:
            items = []
            for a in page:
                total = a.score_total or 0
                correct = a.score_correct or 0
                pct = int(round(100 * correct / total)) if total else 0
                items.append(
                    {
                        "id": a.id,
                        "test_id": a.test_id,
                        "title": a.test.title,
                        "finished_at": a.finished_at,
                        "correct": correct,
                        "total": total,
                        "percent": pct,
                    }
                )
            return paginator.get_paginated_response(items)

        items = []
        for a in qs:
            total = a.score_total or 0
            correct = a.score_correct or 0
            pct = int(round(100 * correct / total)) if total else 0
            items.append(
                {
                    "id": a.id,
                    "test_id": a.test_id,
                    "title": a.test.title,
                    "finished_at": a.finished_at,
                    "correct": correct,
                    "total": total,
                    "percent": pct,
                }
            )
        return Response(items, status=status.HTTP_200_OK)


class StudentStartAttemptView(APIView):
    """Начать (или продолжить) попытку: возвращает вопросы без правильных ответов."""

    permission_classes = [IsAuthenticated]

    def post(self, request, test_id: int):
        if getattr(request.user, "role", None) != "student":
            return Response({"detail": "Доступ запрещен."}, status=status.HTTP_403_FORBIDDEN)

        test = get_object_or_404(TestDraft, id=test_id, status=TestDraft.STATUS_PUBLISHED)
        if test.questions.count() == 0:
            return Response({"detail": "В тесте нет вопросов."}, status=status.HTTP_400_BAD_REQUEST)

        existing = TestAttempt.objects.filter(
            student=request.user, test=test, status=TestAttempt.STATUS_IN_PROGRESS
        ).first()
        if existing:
            attempt = existing
        else:
            attempt = TestAttempt.objects.create(student=request.user, test=test)

        questions = _serialize_questions_for_student(test)
        deadline = attempt.started_at + timedelta(minutes=test.time_limit_minutes)
        return Response(
            {
                "attempt_id": attempt.id,
                "test_id": test.id,
                "title": test.title,
                "time_limit_minutes": test.time_limit_minutes,
                "deadline": deadline.isoformat(),
                "server_time": timezone.now().isoformat(),
                "questions": questions,
            },
            status=status.HTTP_200_OK,
        )


class StudentSubmitAttemptView(APIView):
    """Отправить ответы и завершить попытку (автопроверка MCQ). Учитывается таймер теста."""

    permission_classes = [IsAuthenticated]

    def post(self, request, attempt_id: int):
        if getattr(request.user, "role", None) != "student":
            return Response({"detail": "Доступ запрещен."}, status=status.HTTP_403_FORBIDDEN)

        attempt = get_object_or_404(TestAttempt, id=attempt_id, student=request.user)
        if attempt.status != TestAttempt.STATUS_IN_PROGRESS:
            return Response({"detail": "Попытка уже отправлена или недоступна."}, status=status.HTTP_400_BAD_REQUEST)

        test = attempt.test
        questions = {q.id: q for q in test.questions.all()}
        deadline = attempt.started_at + timedelta(minutes=test.time_limit_minutes)
        now = timezone.now()
        timed_out = bool(request.data.get("timed_out"))

        answers_raw = request.data.get("answers")
        if not isinstance(answers_raw, list):
            return Response({"detail": "Поле answers должно быть массивом."}, status=status.HTTP_400_BAD_REQUEST)

        if timed_out:
            if now <= deadline:
                return Response(
                    {"detail": "Флаг timed_out допустим только после истечения времени теста."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            answered = {}
            for item in answers_raw:
                if not isinstance(item, dict):
                    continue
                try:
                    qid = int(item["question_id"])
                    sel = int(item["selected_option_index"])
                except (KeyError, TypeError, ValueError):
                    continue
                if qid in questions and 0 <= sel <= 3:
                    answered[qid] = sel
            answers_in = []
            for qid, q in questions.items():
                if qid in answered:
                    sel = answered[qid]
                else:
                    sel = (q.correct_option_index + 1) % 4
                answers_in.append({"question_id": qid, "selected_option_index": sel})
        else:
            if now > deadline:
                return Response(
                    {"detail": "Время теста истекло. Отправьте ответы с timed_out=true."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            serializer = SubmitAttemptSerializer(data=request.data)
            serializer.is_valid(raise_exception=True)
            answers_in = serializer.validated_data["answers"]
            if len(answers_in) != len(questions):
                return Response(
                    {"detail": f"Нужно ответить на все вопросы ({len(questions)})."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

        seen = set()
        for a in answers_in:
            qid = a["question_id"]
            if qid in seen:
                return Response({"detail": "Дублируется question_id в ответах."}, status=status.HTTP_400_BAD_REQUEST)
            seen.add(qid)
            if qid not in questions:
                return Response({"detail": f"Вопрос {qid} не относится к этому тесту."}, status=status.HTTP_400_BAD_REQUEST)

        if len(answers_in) != len(questions):
            return Response({"detail": "Неполный набор ответов."}, status=status.HTTP_400_BAD_REQUEST)

        correct = 0
        total = len(questions)
        with transaction.atomic():
            TestAnswer.objects.filter(attempt=attempt).delete()
            for a in answers_in:
                q = questions[a["question_id"]]
                sel = a["selected_option_index"]
                ok = sel == q.correct_option_index
                if ok:
                    correct += 1
                TestAnswer.objects.create(
                    attempt=attempt,
                    question=q,
                    selected_option_index=sel,
                    is_correct=ok,
                )
            attempt.score_correct = correct
            attempt.score_total = total
            attempt.status = TestAttempt.STATUS_SUBMITTED
            attempt.finished_at = timezone.now()
            attempt.save(update_fields=["score_correct", "score_total", "status", "finished_at"])

        pct = int(round(100 * correct / total)) if total else 0
        return Response(
            {
                "attempt_id": attempt.id,
                "correct": correct,
                "total": total,
                "percent": pct,
                "timed_out": timed_out,
            },
            status=status.HTTP_200_OK,
        )


class CreateTestView(APIView):
    """Создать пустой черновик теста (ручное создание)."""

    permission_classes = [IsAuthenticated]

    def post(self, request):
        if getattr(request.user, "role", None) != "teacher":
            return Response({"detail": "Доступ запрещен."}, status=status.HTTP_403_FORBIDDEN)

        serializer = CreateTestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        draft = TestDraft.objects.create(
            teacher=request.user,
            title=data["title"],
            topic=data.get("topic") or "",
            difficulty=data.get("difficulty") or "",
            time_limit_minutes=int(data.get("time_limit_minutes") or 30),
        )
        return Response({"draft_id": draft.id}, status=status.HTTP_201_CREATED)


class TeacherDraftDetailView(APIView):
    """Детали черновика + вопросы (для преподавателя, с правильными ответами)."""

    permission_classes = [IsAuthenticated]

    def get(self, request, draft_id: int):
        if getattr(request.user, "role", None) != "teacher":
            return Response({"detail": "Доступ запрещен."}, status=status.HTTP_403_FORBIDDEN)

        draft = get_object_or_404(TestDraft, id=draft_id, teacher=request.user)
        qlist = []
        for q in draft.questions.prefetch_related("options").order_by("ordering", "id"):
            opts = sorted(q.options.all(), key=lambda o: o.option_index)
            qlist.append(
                {
                    "id": q.id,
                    "question_text": q.question_text,
                    "topic": q.topic or "",
                    "explanation": q.explanation or "",
                    "correct_option_index": q.correct_option_index,
                    "options": [{"index": o.option_index, "text": o.option_text} for o in opts],
                }
            )
        return Response(
            {
                "draft": {
                    "id": draft.id,
                    "title": draft.title,
                    "topic": draft.topic,
                    "difficulty": draft.difficulty,
                    "status": draft.status,
                    "time_limit_minutes": draft.time_limit_minutes,
                    "created_at": draft.created_at,
                },
                "questions": qlist,
            },
            status=status.HTTP_200_OK,
        )


class AddQuestionToDraftView(APIView):
    """Добавить MCQ-вопрос в черновик."""

    permission_classes = [IsAuthenticated]

    def post(self, request, draft_id: int):
        if getattr(request.user, "role", None) != "teacher":
            return Response({"detail": "Доступ запрещен."}, status=status.HTTP_403_FORBIDDEN)

        draft = get_object_or_404(TestDraft, id=draft_id, teacher=request.user)
        if draft.status != TestDraft.STATUS_DRAFT:
            return Response({"detail": "Можно добавлять вопросы только в черновик."}, status=status.HTTP_400_BAD_REQUEST)

        serializer = AddQuestionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        agg = draft.questions.aggregate(m=Max("ordering"))
        next_order = agg["m"]
        if next_order is None:
            next_order = -1
        next_order = int(next_order) + 1

        with transaction.atomic():
            question = Question.objects.create(
                draft=draft,
                question_text=data["question_text"],
                topic=data.get("topic") or "",
                explanation=data.get("explanation") or "",
                correct_option_index=data["correct_option_index"],
                ordering=next_order,
                question_type="mcq",
            )
            for opt_idx, opt_text in enumerate(data["options"]):
                MCQOption.objects.create(
                    question=question,
                    option_index=opt_idx,
                    option_text=opt_text,
                )

        return Response({"question_id": question.id}, status=status.HTTP_201_CREATED)


class TeacherTestReportView(APIView):
    """Отчёт по опубликованному тесту: попытки студентов и ошибки по вопросам."""

    permission_classes = [IsAuthenticated]

    def get(self, request, test_id: int):
        if getattr(request.user, "role", None) != "teacher":
            return Response({"detail": "Доступ запрещен."}, status=status.HTTP_403_FORBIDDEN)

        from django.db.models import Count, Q

        test = get_object_or_404(TestDraft, id=test_id, teacher=request.user)
        attempts_qs = (
            TestAttempt.objects.filter(test=test, status=TestAttempt.STATUS_SUBMITTED)
            .select_related("student")
            .order_by("-finished_at")
        )

        attempts_out = []
        for att in attempts_qs:
            total = att.score_total or 0
            correct = att.score_correct or 0
            pct = int(round(100 * correct / total)) if total else 0
            seconds_used = None
            if att.finished_at and att.started_at:
                seconds_used = int((att.finished_at - att.started_at).total_seconds())
            attempts_out.append(
                {
                    "attempt_id": att.id,
                    "student_username": att.student.username,
                    "finished_at": att.finished_at,
                    "correct": correct,
                    "total": total,
                    "percent": pct,
                    "seconds_used": seconds_used,
                }
            )

        q_ordered = list(test.questions.order_by("ordering", "id"))
        q_ids = [q.id for q in q_ordered]

        answer_stats = (
            TestAnswer.objects.filter(attempt__test=test, attempt__status=TestAttempt.STATUS_SUBMITTED, question_id__in=q_ids)
            .values("question_id")
            .annotate(
                answered_count=Count("id"),
                wrong_count=Count("id", filter=Q(is_correct=False)),
            )
        )
        stats_by_qid = {row["question_id"]: row for row in answer_stats}

        per_question = []
        for q in q_ordered:
            s = stats_by_qid.get(q.id, {})
            per_question.append({
                "question_id": q.id,
                "question_text": q.question_text,
                "wrong_count": s.get("wrong_count", 0) or 0,
                "answered_count": s.get("answered_count", 0) or 0,
            })

        n = len(attempts_out)
        avg_percent = int(round(sum(a["percent"] for a in attempts_out) / n)) if n else 0

        return Response(
            {
                "test": {
                    "id": test.id,
                    "title": test.title,
                    "status": test.status,
                    "time_limit_minutes": test.time_limit_minutes,
                    "questions_count": test.questions.count(),
                },
                "summary": {
                    "attempts_count": n,
                    "average_percent": avg_percent,
                },
                "attempts": attempts_out,
                "per_question": per_question,
            },
            status=status.HTTP_200_OK,
        )

