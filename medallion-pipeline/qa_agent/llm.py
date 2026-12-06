"""LLM provider factory supporting Databricks Foundation Model Serving and OpenAI."""

from __future__ import annotations

import os
from typing import Any

from langchain_openai import ChatOpenAI

DEFAULT_DATABRICKS_MODEL = "databricks-llama-4-maverick"
DEFAULT_OPENAI_MODEL = "gpt-4o-mini"


def create_chat_model(
    provider: str = "databricks",
    model: str | None = None,
    temperature: float = 0.0,
) -> Any:
    """Create a LangChain chat model for Databricks Model Serving or OpenAI."""
    if provider == "databricks":
        host = os.environ.get("DATABRICKS_HOST", "").rstrip("/")
        token = os.environ.get("DATABRICKS_TOKEN", "")
        if not host or not token:
            raise ValueError(
                "DATABRICKS_HOST and DATABRICKS_TOKEN must be set for provider='databricks'"
            )
        chosen_model = model or os.environ.get("DATABRICKS_LLM_MODEL", DEFAULT_DATABRICKS_MODEL)
        return ChatOpenAI(
            model=chosen_model,
            api_key=token,
            base_url=f"{host}/serving-endpoints",
            temperature=temperature,
        )

    if provider == "openai":
        api_key = os.environ.get("OPENAI_API_KEY", "")
        if not api_key:
            raise ValueError("OPENAI_API_KEY must be set for provider='openai'")
        chosen_model = model or DEFAULT_OPENAI_MODEL
        return ChatOpenAI(
            model=chosen_model,
            api_key=api_key,
            temperature=temperature,
        )

    raise ValueError(f"Unsupported LLM provider: {provider!r} (expected 'databricks' or 'openai')")
