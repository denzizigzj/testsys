from rest_framework import serializers


class LLMQuestionInputSerializer(serializers.Serializer):
    question_text = serializers.CharField()
    options = serializers.ListField(child=serializers.CharField(), min_length=4, max_length=4)
    correct_option_index = serializers.IntegerField(min_value=0, max_value=3)
    explanation = serializers.CharField(required=False, allow_blank=True)
    topic = serializers.CharField(required=False, allow_blank=True)


class SaveDraftFromLLMSerializer(serializers.Serializer):
    title = serializers.CharField(min_length=1, max_length=255)
    topic = serializers.CharField(required=False, allow_blank=True, allow_null=True)
    difficulty = serializers.CharField(required=False, allow_blank=True, allow_null=True)
    time_limit_minutes = serializers.IntegerField(required=False, min_value=1, max_value=240, default=30)
    source_text = serializers.CharField(required=False, allow_blank=True)
    questions = LLMQuestionInputSerializer(many=True)

    def validate_questions(self, value):
        for idx, q in enumerate(value):
            if not q.get("question_text", "").strip():
                raise serializers.ValidationError(f"Вопрос #{idx + 1}: пустой текст.")
            opts = q.get("options", [])
            if len(opts) != 4:
                raise serializers.ValidationError(f"Вопрос #{idx + 1}: должно быть ровно 4 варианта.")
            for oi, opt in enumerate(opts):
                if not str(opt).strip():
                    raise serializers.ValidationError(f"Вопрос #{idx + 1}: вариант {oi + 1} пуст.")
        return value


class PublishDraftSerializer(serializers.Serializer):
    draft_id = serializers.IntegerField(min_value=1)


class TeacherTestItemSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    title = serializers.CharField()
    topic = serializers.CharField(allow_blank=True)
    difficulty = serializers.CharField(allow_blank=True)
    status = serializers.CharField()
    created_at = serializers.DateTimeField()
    questions_count = serializers.IntegerField()


class AnswerItemSerializer(serializers.Serializer):
    question_id = serializers.IntegerField(min_value=1)
    selected_option_index = serializers.IntegerField(min_value=0, max_value=3)


class SubmitAttemptSerializer(serializers.Serializer):
    answers = AnswerItemSerializer(many=True)


class CreateTestSerializer(serializers.Serializer):
    title = serializers.CharField(min_length=1, max_length=255)
    topic = serializers.CharField(required=False, allow_blank=True, allow_null=True)
    difficulty = serializers.CharField(required=False, allow_blank=True, allow_null=True)
    time_limit_minutes = serializers.IntegerField(required=False, min_value=1, max_value=240, default=30)


class AddQuestionSerializer(serializers.Serializer):
    question_text = serializers.CharField(min_length=1)
    topic = serializers.CharField(required=False, allow_blank=True, allow_null=True)
    explanation = serializers.CharField(required=False, allow_blank=True, allow_null=True)
    options = serializers.ListField(child=serializers.CharField(), min_length=4, max_length=4)
    correct_option_index = serializers.IntegerField(min_value=0, max_value=3)

