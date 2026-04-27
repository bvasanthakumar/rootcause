from typing import Optional, List, Any, Dict

import requests
from pydantic import Field
from langchain_core.language_models import LLM

from app.core.config import settings


class GeminiLLM(LLM):
    api_key: str = Field(...)
    model_name: str = Field(default="gemini-2.5-flash")

    @property
    def _llm_type(self) -> str:
        return "gemini"

    @property
    def _identifying_params(self) -> Dict[str, Any]:
        return {
            "model_name": self.model_name,
        }

    def _call(
        self,
        prompt: str,
        stop: Optional[List[str]] = None,
        **kwargs: Any,
    ) -> str:
        # Minimal REST call; keep it simple and avoid extra SDK dependencies.
        # Endpoint follows Google Generative Language API style.
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{self.model_name}:generateContent"
        params = {"key": self.api_key}
        payload: Dict[str, Any] = {
            "contents": [
                {"role": "user", "parts": [{"text": prompt}]}
            ]
        }

        if settings.debug_llm:
            print(f"[debug] gemini request model={self.model_name} url={url}")

        resp = requests.post(url, params=params, json=payload, timeout=60)

        if settings.debug_llm:
            print(f"[debug] gemini response status={resp.status_code}")

        resp.raise_for_status()
        data = resp.json()

        if settings.debug_llm:
            if isinstance(data, dict):
                print(f"[debug] gemini response keys={list(data.keys())}")
            else:
                print(f"[debug] gemini response type={type(data)}")

        # Try to extract text
        try:
            candidates = data.get("candidates") or []
            if candidates:
                content = candidates[0].get("content") or {}
                parts = content.get("parts") or []
                if parts and isinstance(parts[0], dict) and "text" in parts[0]:
                    return str(parts[0]["text"])
        except Exception:
            pass

        return str(data)


def get_gemini_llm() -> GeminiLLM:
    return GeminiLLM(api_key=settings.gemini_api_key, model_name=settings.gemini_model_name)
