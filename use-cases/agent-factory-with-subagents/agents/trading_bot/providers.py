"""Model providers for Trading Bot Multi-Agent System."""

from typing import Optional

from pydantic_ai.providers.openai import OpenAIProvider
from pydantic_ai.models.openai import OpenAIModel

from .settings import load_settings


def get_llm_model(model_choice: Optional[str] = None) -> OpenAIModel:
    """Get LLM model configuration based on environment variables.

    Supports any OpenAI-compatible API provider (OpenAI, Anthropic via proxy,
    Ollama, Together, etc.).

    Args:
        model_choice: Optional override for model choice.

    Returns:
        OpenAIModel: Configured OpenAI-compatible model.
    """
    settings = load_settings()

    llm_choice = model_choice or settings.llm_model
    base_url = settings.llm_base_url
    api_key = settings.llm_api_key

    provider = OpenAIProvider(base_url=base_url, api_key=api_key)

    return OpenAIModel(llm_choice, provider=provider)
