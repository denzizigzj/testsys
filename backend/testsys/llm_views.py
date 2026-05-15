import json
import logging
import os
import re
import urllib.error
import urllib.request

from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_protect
from rest_framework import permissions, serializers, status
from rest_framework.response import Response
from rest_framework.views import APIView


try:
    from PyPDF2 import PdfReader  # type: ignore

except Exception:  # pragma: no cover
    PdfReader = None


logger = logging.getLogger(__name__)


class LLMGenerateQuestionsSerializer(serializers.Serializer):
    source_text = serializers.CharField(required=False, allow_blank=True)
    topic = serializers.CharField(required=False, allow_blank=True, allow_null=True)
    num_questions = serializers.IntegerField(required=False, min_value=1, max_value=30, default=10)
    difficulty = serializers.CharField(required=False, allow_blank=True, allow_null=True)

    def validate(self, attrs):
        source_text = (attrs.get("source_text") or "").strip()
        topic = (attrs.get("topic") or "").strip()
        attrs["source_text"] = source_text
        attrs["topic"] = topic

        difficulty = (attrs.get("difficulty") or "").strip()
        attrs["difficulty"] = difficulty

        if not source_text and "pdf" not in self.context.get("request_files", {}):
            raise serializers.ValidationError({"source_text": "Либо `source_text`, либо `pdf` обязаны быть заполнены."})
        return attrs


def _extract_json_object(text: str):
    text = (text or "").strip()
    if text.startswith("```"):
        text = re.sub(r"^```[a-zA-Z0-9_-]*\s*", "", text)
        text = re.sub(r"\s*```$", "", text)
        text = text.strip()
    try:
        return json.loads(text)
    except Exception:
        pass

    match = re.search(r"(\{[\s\S]*\}|\[[\s\S]*\])", text)
    if not match:
        return None

    candidate = match.group(1)
    try:
        return json.loads(candidate)
    except Exception:
        return None


def _is_probably_local_llm_url(url: str) -> bool:
    u = (url or "").lower()
    return any(
        h in u
        for h in (
            "localhost",
            "127.0.0.1",
            "host.docker.internal",
            "0.0.0.0",
            ".local",
        )
    )


def _build_user_prompt(
    *,
    num_questions: int,
    source_text: str,
    topic: str,
    difficulty: str,
    avoid_questions: list[str] | None = None,
) -> str:
    topic_block = f"Тема/предмет: {topic}\n" if topic else ""
    difficulty_block = f"Уровень сложности: {difficulty}\n" if difficulty else ""
    avoid_block = ""
    if avoid_questions:
        lines = "\n".join(f"- {q}" for q in avoid_questions if str(q).strip())
        if lines:
            avoid_block = (
                "Уже сгенерированные вопросы (НЕ ПОВТОРЯЙ ИХ буквально или почти дословно):\n"
                f"{lines}\n"
            )

    return (
        f"{topic_block}{difficulty_block}"
        f"Сгенерируй ровно {num_questions} тестовых вопросов в формате MCQ с 4 вариантами ответа.\n"
        "Для каждого вопроса:\n"
        "- question_text: текст вопроса\n"
        "- options: массив из 4 строк (варианты ответов)\n"
        "- correct_option_index: индекс правильного варианта (0..3)\n"
        "- explanation: краткое объяснение (почему правильный вариант верный)\n"
        "- topic: краткая метка/подтема (1-3 слова)\n"
        "Требования:\n"
        "- Вопросы должны быть разнообразными, без повторов.\n"
        "- Правильный ответ должен соответствовать материалу.\n"
        "- Никаких дополнительных комментариев.\n"
        f"{avoid_block}"
        "КРИТИЧНО:\n"
        "- Верни ТОЛЬКО валидный JSON (без markdown, без ``` и без пояснений).\n"
        "- Ответ должен начинаться с символа { и заканчиваться символом }.\n"
        "- Используй только двойные кавычки в JSON.\n"
        '- Формат строго: {"questions":[{"question_text": "...", "options": ["A","B","C","D"], "correct_option_index": 0, "explanation":"...", "topic":"..."}]}.\n'
        '- Если не получается — верни {"questions": []}.\n\n'
        "Материал:\n"
        "-----------------\n"
        f"{source_text}\n"
        "-----------------"
    )


def _call_openai_compatible_chat_completions(
    *,
    api_url: str,
    api_key: str,
    model: str,
    messages: list,
    temperature: float,
    timeout_seconds: int,
    max_tokens: int | None,
    force_json_response: bool,
):
    payload = {
        "model": model,
        "messages": messages,
        "temperature": temperature,
    }
    if max_tokens is not None:
        payload["max_tokens"] = max_tokens
    if force_json_response:
        payload["response_format"] = {"type": "json_object"}

    body = json.dumps(payload).encode("utf-8")
    headers = {"Content-Type": "application/json"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"

    req = urllib.request.Request(api_url, data=body, headers=headers, method="POST")

    try:
        with urllib.request.urlopen(req, timeout=timeout_seconds) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
            return json.loads(raw)
    except urllib.error.HTTPError as e:
        err_body = e.read().decode("utf-8", errors="replace")
        msg = err_body
        try:
            err_json = json.loads(err_body)
            err = err_json.get("error")
            if isinstance(err, dict):
                msg = err.get("message") or err.get("code") or err_body
            elif isinstance(err, str):
                msg = err
        except Exception:
            pass
        logger.warning("LLM HTTP %s %s: %s", e.code, api_url, msg[:800])
        raise RuntimeError(f"HTTP {e.code}: {msg[:600]}") from e
    except urllib.error.URLError as e:
        hint = ""
        if _is_probably_local_llm_url(api_url) and "localhost" in api_url.lower():
            hint = (
                " Если backend в Docker, localhost — это контейнер, а не ваш ПК. "
                "Укажите LLM_API_URL=http://host.docker.internal:11434/v1/chat/completions (Ollama на Windows/Mac)."
            )
        logger.warning("LLM URLError %s: %s", api_url, e.reason)
        raise RuntimeError(f"Не удалось подключиться к LLM ({e.reason}).{hint}") from e


def _llm_failure_hint(error_text: str) -> str:
    low = error_text.lower()
    if "quota" in low or "billing" in low or "exceeded your current" in low:
        return (
            " Это лимит/баланс аккаунта у провайдера (OpenAI): пополните биллинг, проверьте план и лимиты на "
            "https://platform.openai.com/account/billing — смена LLM_API_URL не поможет."
        )
    if "401" in error_text or "invalid_api_key" in low or "incorrect api key" in low:
        return " Проверьте LLM_API_KEY."
    if "429" in error_text and "quota" not in low:
        return " Слишком много запросов (rate limit); подождите или снизьте частоту вызовов."
    if "не удалось подключиться" in low or "connection refused" in low or "name or service not known" in low:
        return " Проверьте LLM_API_URL и доступ с контейнера (для Ollama на хосте — host.docker.internal)."
    return " Проверьте LLM_API_URL, LLM_MODEL, ключ API и (в Docker) host.docker.internal для Ollama."


class QuestionGeneratorView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    @method_decorator(csrf_protect)
    def post(self, request):
        if getattr(request.user, "role", None) != "teacher":
            return Response({"detail": "Доступ запрещен."}, status=status.HTTP_403_FORBIDDEN)

        request_files = request.FILES
        serializer = LLMGenerateQuestionsSerializer(data=request.data, context={"request_files": request_files})
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        num_questions = int(data["num_questions"])
        topic = data.get("topic") or ""
        difficulty = data.get("difficulty") or ""

        source_text = data.get("source_text") or ""

        pdf_file = request_files.get("pdf")
        if pdf_file is not None:
            if PdfReader is None:
                return Response(
                    {"detail": "Поддержка PDF недоступна: не установлен PyPDF2."},
                    status=status.HTTP_500_INTERNAL_SERVER_ERROR,
                )
            reader = PdfReader(pdf_file)
            parts = []
            for page in reader.pages:
                extracted = page.extract_text() or ""
                if extracted.strip():
                    parts.append(extracted)
            source_text = "\n".join(parts).strip()
            if not source_text:
                return Response(
                    {"detail": "Не удалось извлечь текст из PDF."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

        llm_api_key = os.getenv("LLM_API_KEY", "").strip()
        llm_api_url = os.getenv("LLM_API_URL", "https://api.openai.com/v1/chat/completions").strip()
        llm_model = os.getenv("LLM_MODEL", "gpt-4o-mini").strip()
        temperature = float(os.getenv("LLM_TEMPERATURE", "0.2").strip() or "0.2")
        no_auth = os.getenv("LLM_NO_AUTH", "").strip().lower() in ("1", "true", "yes")
        timeout_seconds = int(os.getenv("LLM_TIMEOUT_SECONDS", "240").strip() or "240")
        force_json_response = os.getenv("LLM_FORCE_JSON_RESPONSE", "true").strip().lower() in ("1", "true", "yes")

        is_local = _is_probably_local_llm_url(llm_api_url)

        source_text = source_text.strip()
        source_limit = 8000 if is_local else 18000
        if len(source_text) > source_limit:
            source_text = source_text[:source_limit]

        max_tokens = None
        if is_local:
            base_max_tokens = int(os.getenv("LLM_MAX_TOKENS", "900").strip() or "900")
            estimated_needed = max(600, num_questions * 260)
            max_tokens = max(base_max_tokens, estimated_needed)

        need_key = not no_auth and not is_local
        if need_key and not llm_api_key:
            return Response(
                {"detail": "LLM_API_KEY не задан. Для OpenAI укажите ключ в backend/.env. Для Ollama в Docker задайте LLM_API_URL=...host.docker.internal... и при необходимости LLM_NO_AUTH=true."},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

        sys_prompt = (
            "Ты — ассистент преподавателя по созданию тестов. "
            "Генерируй только по предоставленному материалу. "
            "Если данных не хватает — переформулируй вопросы так, чтобы они опирались на материал."
        )

        user_prompt = _build_user_prompt(
            num_questions=num_questions,
            source_text=source_text,
            topic=topic,
            difficulty=difficulty,
        )

        messages = [{"role": "system", "content": sys_prompt}, {"role": "user", "content": user_prompt}]

        try:
            llm_raw = _call_openai_compatible_chat_completions(
                api_url=llm_api_url,
                api_key=llm_api_key,
                model=llm_model,
                messages=messages,
                temperature=temperature,
                timeout_seconds=timeout_seconds,
                max_tokens=max_tokens,
                force_json_response=force_json_response,
            )
        except Exception as e:
            logger.exception("LLM call failed")
            err = str(e)
            return Response(
                {
                    "detail": f"Ошибка вызова LLM: {err}.{_llm_failure_hint(err)} (model={llm_model}, url={llm_api_url})",
                    "error": err,
                },
                status=status.HTTP_502_BAD_GATEWAY,
            )

        try:
            content = llm_raw["choices"][0]["message"]["content"]
        except Exception as e:
            return Response(
                {"detail": "LLM вернула неожиданный формат.", "error": str(e), "llm_raw": llm_raw},
                status=status.HTTP_502_BAD_GATEWAY,
            )

        parsed = _extract_json_object(content)
        if parsed is None:
            return Response(
                {"detail": "Не удалось распарсить JSON из ответа LLM.", "llm_content": content},
                status=status.HTTP_502_BAD_GATEWAY,
            )

        if isinstance(parsed, dict) and isinstance(parsed.get("questions"), list):
            questions = parsed["questions"]
        elif isinstance(parsed, list):
            questions = parsed
        else:
            return Response(
                {"detail": "Структура JSON не соответствует ожиданиям.", "parsed": parsed, "llm_content": content},
                status=status.HTTP_502_BAD_GATEWAY,
            )

        if len(questions) < num_questions:
            missing = num_questions - len(questions)
            existing_titles = [str(q.get("question_text", "")).strip() for q in questions if isinstance(q, dict)]
            retry_prompt = _build_user_prompt(
                num_questions=missing,
                source_text=source_text,
                topic=topic,
                difficulty=difficulty,
                avoid_questions=existing_titles,
            )
            retry_messages = [{"role": "system", "content": sys_prompt}, {"role": "user", "content": retry_prompt}]
            try:
                retry_raw = _call_openai_compatible_chat_completions(
                    api_url=llm_api_url,
                    api_key=llm_api_key,
                    model=llm_model,
                    messages=retry_messages,
                    temperature=temperature,
                    timeout_seconds=timeout_seconds,
                    max_tokens=max_tokens,
                    force_json_response=force_json_response,
                )
                retry_content = retry_raw["choices"][0]["message"]["content"]
                retry_parsed = _extract_json_object(retry_content)
                if isinstance(retry_parsed, dict) and isinstance(retry_parsed.get("questions"), list):
                    questions.extend(retry_parsed["questions"])
                elif isinstance(retry_parsed, list):
                    questions.extend(retry_parsed)
            except Exception:
                logger.warning("LLM retry for missing questions failed", exc_info=True)

        questions = questions[:num_questions]
        return Response({"questions": questions}, status=status.HTTP_200_OK)

