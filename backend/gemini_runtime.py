"""Shared Gemini client using the current google-genai SDK."""

from __future__ import annotations

import os
from typing import Any, Optional

from dotenv import load_dotenv
from google import genai
from google.genai import types


def load_project_env() -> None:
    """Load root .env, then backend/.env so the backend key wins."""
    backend_dir = os.path.dirname(os.path.abspath(__file__))
    root_dir = os.path.dirname(backend_dir)
    load_dotenv(os.path.join(root_dir, ".env"))
    load_dotenv(os.path.join(backend_dir, ".env"), override=True)


import time
import logging

logger = logging.getLogger(__name__)

FALLBACK_MODELS = ["gemini-3.7-flash", "gemini-flash-latest", "gemini-3.5-flash"]


class GeminiModel:
    """Thin wrapper with retry and model fallback support."""

    def __init__(self, api_key: str, model_name: str):
        self._api_key = api_key
        self._client = genai.Client(api_key=api_key)
        self._model_name = model_name

    def generate_content(
        self,
        prompt: str,
        generation_config: Optional[Any] = None,
    ):
        temperature = 0.7
        max_output_tokens = 1500
        if generation_config is not None:
            temperature = getattr(generation_config, "temperature", temperature)
            max_output_tokens = getattr(
                generation_config, "max_output_tokens", max_output_tokens
            )

        config = types.GenerateContentConfig(
            temperature=temperature,
            max_output_tokens=max_output_tokens,
            automatic_function_calling=types.AutomaticFunctionCallingConfig(
                disable=True
            ),
        )

        models_to_try = [self._model_name] + [m for m in FALLBACK_MODELS if m != self._model_name]
        last_exception = None

        for model in models_to_try:
            for attempt in range(3):
                try:
                    return self._client.models.generate_content(
                        model=model,
                        contents=prompt,
                        config=config,
                    )
                except Exception as exc:
                    err_str = str(exc).lower()
                    last_exception = exc
                    if "503" in err_str or "unavailable" in err_str or "high demand" in err_str or "429" in err_str or "quota" in err_str:
                        wait_sec = (attempt + 1) * 2
                        logger.warning(
                            f"⚠️ Gemini {model} error (attempt {attempt+1}/3): {exc}. Retrying in {wait_sec}s..."
                        )
                        time.sleep(wait_sec)
                        continue
                    else:
                        # Non-retryable error for this model (e.g. 404), break to try fallback model
                        logger.warning(f"⚠️ Gemini model {model} failed: {exc}. Trying fallback model...")
                        break

        raise last_exception or RuntimeError("All Gemini models failed")


def create_gemini_model(api_key: Optional[str] = None, model_name: Optional[str] = None) -> GeminiModel:
    key = api_key or os.getenv("GEMINI_API_KEY")
    if not key:
        raise ValueError("GEMINI_API_KEY is required")
    name = model_name or os.getenv("GEMINI_MODEL", "gemini-3.6-flash")
    return GeminiModel(key, name)

