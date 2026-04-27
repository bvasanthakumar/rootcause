from functools import lru_cache

from langchain_core.language_models import LLM

from app.core.config import settings
from app.llm.metabrain_client import get_metabrain_llm
from app.llm.gemini_client import get_gemini_llm


@lru_cache
def get_llm() -> LLM | None:
    provider = (settings.llm_provider or "none").lower().strip()

    if provider == "none":
        return None

    if provider == "metabrain":
        return get_metabrain_llm()

    if provider == "gemini":
        return get_gemini_llm()

    raise ValueError(f"Unsupported LLM provider: {settings.llm_provider}")
