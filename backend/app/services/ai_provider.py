"""Modular AI provider adapter for FORENSIQx.

Reads configuration exclusively from Flask app config / environment variables.
Never logs or exposes API keys, and raises ServiceUnavailableError transparently
when no AI provider is configured.
"""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from typing import Any

from flask import current_app

from app.errors import ServiceUnavailableError

DEFAULT_TIMEOUT_SECONDS = 30


def get_ai_status() -> dict[str, object]:
    """Return safe, key-free status of the configured AI provider."""
    provider = str(current_app.config.get("AI_PROVIDER", "none")).strip().lower()
    api_key = str(current_app.config.get("AI_API_KEY", "")).strip()
    model = str(current_app.config.get("AI_MODEL", "")).strip()
    configured = provider not in {"", "none"} and bool(api_key)
    return {
        "configured": configured,
        "provider": provider or "none",
        "model": model or None,
    }


def is_ai_configured() -> bool:
    return bool(get_ai_status()["configured"])


def call_text_completion(
    system_prompt: str,
    user_prompt: str,
    *,
    temperature: float = 0.1,
    timeout_seconds: int = DEFAULT_TIMEOUT_SECONDS,
) -> str:
    """Invoke the configured AI provider and return completion text.

    Supports OpenAI-compatible chat completion APIs (`AI_PROVIDER=openai` or
    `openai_compatible`, optional `AI_BASE_URL` env var) and Gemini REST
    (`AI_PROVIDER=gemini`). Raises ServiceUnavailableError if unconfigured or failing.
    """
    status = get_ai_status()
    if not status["configured"]:
        raise ServiceUnavailableError(
            "External AI provider is not configured. Set AI_PROVIDER and AI_API_KEY.",
            error_code="AI_SERVICE_UNAVAILABLE",
        )

    provider = str(status["provider"])
    api_key = str(current_app.config.get("AI_API_KEY", "")).strip()
    model = str(current_app.config.get("AI_MODEL", "")).strip()

    try:
        if provider in {"openai", "openai_compatible"}:
            base_url = os.getenv("AI_BASE_URL", "https://api.openai.com/v1").rstrip("/")
            url = f"{base_url}/chat/completions"
            body = json.dumps(
                {
                    "model": model or "gpt-4o-mini",
                    "temperature": temperature,
                    "messages": [
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompt},
                    ],
                }
            ).encode("utf-8")
            req = urllib.request.Request(
                url,
                data=body,
                method="POST",
                headers={
                    "Content-Type": "application/json",
                    "Authorization": f"Bearer {api_key}",
                },
            )
            with urllib.request.urlopen(req, timeout=timeout_seconds) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            return str(data["choices"][0]["message"]["content"]).strip()

        if provider == "gemini":
            chosen_model = model or "gemini-2.0-flash"
            url = (
                f"https://generativelanguage.googleapis.com/v1beta/models/"
                f"{chosen_model}:generateContent?key={api_key}"
            )
            body = json.dumps(
                {
                    "system_instruction": {"parts": [{"text": system_prompt}]},
                    "contents": [{"parts": [{"text": user_prompt}]}],
                    "generationConfig": {"temperature": temperature},
                }
            ).encode("utf-8")
            req = urllib.request.Request(
                url,
                data=body,
                method="POST",
                headers={"Content-Type": "application/json"},
            )
            with urllib.request.urlopen(req, timeout=timeout_seconds) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            return str(
                data["candidates"][0]["content"]["parts"][0]["text"]
            ).strip()

        raise ServiceUnavailableError(
            f"Unsupported AI provider '{provider}'.",
            error_code="AI_PROVIDER_UNSUPPORTED",
        )
    except ServiceUnavailableError:
        raise
    except (urllib.error.URLError, TimeoutError, KeyError, IndexError, ValueError, json.JSONDecodeError) as exc:
        # Never leak URLs (which could contain API keys) or upstream payloads.
        current_app.logger.warning("AI provider call failed: %s", type(exc).__name__)
        raise ServiceUnavailableError(
            "AI service request failed; try again later or inspect provider configuration.",
            error_code="AI_SERVICE_ERROR",
        ) from exc


def call_json_completion(
    system_prompt: str,
    user_prompt: str,
    *,
    temperature: float = 0.0,
) -> Any:
    """Invoke the configured AI provider and parse a JSON response strictly."""
    raw = call_text_completion(system_prompt, user_prompt, temperature=temperature)
    cleaned = raw.strip()
    if cleaned.startswith("```"):
        lines = cleaned.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        cleaned = "\n".join(lines).strip()
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError as exc:
        raise ServiceUnavailableError(
            "AI service returned malformed JSON output.",
            error_code="AI_MALFORMED_RESPONSE",
        ) from exc
