from rest_framework.throttling import UserRateThrottle


class LLMGenerationThrottle(UserRateThrottle):
    scope = "llm_generation"
    rate = "5/min"
