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

FALLBACK_MODELS = ["gemini-flash-latest", "gemini-3.5-flash"]

# Bound worst-case latency: a stalled/overloaded model must not hang the request.
# A single call gets REQUEST_TIMEOUT_MS; the whole retry/fallback sequence is
# capped by TOTAL_TIMEOUT_S so a chat request can never block for minutes.
REQUEST_TIMEOUT_MS = int(os.getenv("GEMINI_REQUEST_TIMEOUT_MS", "45000"))
TOTAL_TIMEOUT_S = float(os.getenv("GEMINI_TOTAL_TIMEOUT_S", "90"))
MAX_ATTEMPTS_PER_MODEL = 2


class GeminiModel:
    """Thin wrapper with retry and model fallback support."""

    def __init__(self, api_key: str, model_name: str):
        self._api_key = api_key
        self._client = genai.Client(
            api_key=api_key,
            http_options=types.HttpOptions(timeout=REQUEST_TIMEOUT_MS),
        )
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
        deadline = time.monotonic() + TOTAL_TIMEOUT_S

        for model in models_to_try:
            for attempt in range(MAX_ATTEMPTS_PER_MODEL):
                if time.monotonic() >= deadline:
                    logger.warning(f"⚠️ Gemini total time budget ({TOTAL_TIMEOUT_S}s) exceeded.")
                    raise last_exception or TimeoutError("Gemini request exceeded total time budget")
                try:
                    return self._client.models.generate_content(
                        model=model,
                        contents=prompt,
                        config=config,
                    )
                except Exception as exc:
                    err_str = str(exc).lower()
                    last_exception = exc
                    # Quota exhaustion (429) is per-model and won't recover by
                    # retrying, so skip straight to the next model (its own quota
                    # bucket may still have room).
                    quota_exhausted = (
                        "resource_exhausted" in err_str
                        or "quota" in err_str
                        or "429" in err_str
                    )
                    retryable = (not quota_exhausted) and any(k in err_str for k in (
                        "503", "unavailable", "high demand",
                        "504", "deadline", "timeout",
                    ))
                    if retryable and attempt < MAX_ATTEMPTS_PER_MODEL - 1:
                        wait_sec = attempt + 1
                        logger.warning(
                            f"⚠️ Gemini {model} error (attempt {attempt+1}/{MAX_ATTEMPTS_PER_MODEL}): {exc}. Retrying in {wait_sec}s..."
                        )
                        time.sleep(wait_sec)
                        continue
                    # Non-retryable, or attempts exhausted: try the next fallback model
                    logger.warning(f"⚠️ Gemini model {model} failed: {exc}. Trying fallback model...")
                    break

        raise last_exception or RuntimeError("All Gemini models failed")


def create_gemini_model(api_key: Optional[str] = None, model_name: Optional[str] = None) -> GeminiModel:
    key = api_key or os.getenv("GEMINI_API_KEY")
    if not key:
        raise ValueError("GEMINI_API_KEY is required")
    name = model_name or os.getenv("GEMINI_MODEL", "gemini-3.6-flash")
    return GeminiModel(key, name)

