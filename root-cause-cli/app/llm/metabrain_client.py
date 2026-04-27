from typing import Optional, List, Any, Dict

import requests
from pydantic import Field
from langchain_core.language_models import LLM

from app.core.config import settings


class MetabrainLLM(LLM):
    endpoint_url: str = Field(...)
    api_key: str = Field(default="")
    model_name: str = Field(default="")
    max_tokens: int = Field(default=1024)

    @property
    def _llm_type(self) -> str:
        return "metabrain"

    @property
    def _identifying_params(self) -> Dict[str, Any]:
        return {
            "endpoint_url": self.endpoint_url,
            "model_name": self.model_name,
            "max_tokens": self.max_tokens,
        }

    def _call(
        self,
        prompt: str,
        stop: Optional[List[str]] = None,
        **kwargs: Any,
    ) -> str:
        payload: Dict[str, Any] = {
            "model": self.model_name,
            "messages": [{"role": "user", "content": prompt}],
            "max_tokens": self.max_tokens,
        }
        if stop:
            payload["stop"] = stop

        headers: Dict[str, str] = {
            "Content-Type": "application/json",
            "accept": "application/json",
        }
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"

        if settings.debug_llm:
            print(
                f"[debug] metabrain request model={self.model_name} url={self.endpoint_url} max_tokens={self.max_tokens}"
            )

        resp = requests.post(
            self.endpoint_url,
            json=payload,
            headers=headers,
            timeout=60,
            verify=False,
        )

        if settings.debug_llm:
            print(f"[debug] metabrain response status={resp.status_code}")

        resp.raise_for_status()
        data = resp.json()

        if settings.debug_llm:
            if isinstance(data, dict):
                print(f"[debug] metabrain response keys={list(data.keys())}")
            else:
                print(f"[debug] metabrain response type={type(data)}")

        if isinstance(data, dict) and data.get("choices"):
            return (
                data["choices"][0]
                .get("message", {})
                .get("content", "")
            )
        if isinstance(data, dict) and "response" in data:
            return str(data["response"])
        if isinstance(data, dict) and "output" in data:
            return str(data["output"])
        if isinstance(data, dict) and "text" in data:
            return str(data["text"])
        return str(data)


def get_metabrain_llm() -> MetabrainLLM:
    return MetabrainLLM(
        endpoint_url=settings.metabrain_endpoint_url,
        api_key=settings.metabrain_api_key,
        model_name=settings.metabrain_model_name,
        max_tokens=settings.metabrain_max_tokens,
    )
