from app.ai.providers import AIProvider, LocalRuleBasedAIProvider, OpenAIProvider
from app.core.config import get_settings


def get_ai_provider(name: str | None = None) -> AIProvider:
    provider_name = (name or get_settings().default_ai_provider).strip().lower()
    if provider_name == "openai":
        return OpenAIProvider()
    return LocalRuleBasedAIProvider()
