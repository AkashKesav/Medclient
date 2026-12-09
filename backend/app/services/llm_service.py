from __future__ import annotations

import json
import logging
from typing import Any

import httpx

from app.core.config import get_settings

logger = logging.getLogger(__name__)

# Set whenever the most recent generate() call had to fall back. Services read this
# to tell the client the output is degraded rather than a real model response.
_last_fallback_reason: str | None = None
# True when the provider stopped because it hit max_tokens, so the content is incomplete.
_last_truncated: bool = False


def take_fallback_reason() -> str | None:
    """Return and clear the fallback reason for the most recent generate() call."""
    global _last_fallback_reason
    reason, _last_fallback_reason = _last_fallback_reason, None
    return reason


def take_truncated() -> bool:
    """Return whether the most recent generate() call was cut off by max_tokens."""
    global _last_truncated
    value, _last_truncated = _last_truncated, False
    return value


class LLMService:
    def __init__(self) -> None:
        self.settings = get_settings()

    @property
    def provider(self) -> str:
        provider = (self.settings.llm_provider or "openrouter").strip().lower()
        return provider if provider in ("openrouter", "nim") else "openrouter"

    @property
    def _base_url(self) -> str:
        if self.provider == "nim":
            return self.settings.nim_base_url.rstrip("/")
        return self.settings.openrouter_base_url.rstrip("/")

    @property
    def _api_key(self) -> str:
        if self.provider == "nim":
            return self.settings.nim_api_key
        return self.settings.openrouter_api_key

    @property
    def _model(self) -> str:
        if self.provider == "nim":
            return self.settings.nim_model
        return self.settings.openrouter_model

    @property
    def _timeout(self) -> int:
        if self.provider == "nim":
            return self.settings.nim_timeout_seconds
        return self.settings.openrouter_timeout_seconds

    @property
    def is_configured(self) -> bool:
        return bool(self._api_key)

    async def generate(
        self,
        messages: list[dict[str, str]],
        *,
        temperature: float = 0.7,
        max_tokens: int = 700,
        response_format: dict[str, Any] | None = None,
    ) -> str:
        """Generate a chat completion via the configured provider (OpenAI-compatible).

        Falls back to a deterministic local response when no API key is configured,
        so the boilerplate can be exercised locally without external credentials.
        """
        global _last_fallback_reason, _last_truncated
        _last_fallback_reason = None
        _last_truncated = False
        if not self.is_configured:
            _last_fallback_reason = "unconfigured"
            return self._fallback_response(messages, reason="unconfigured")

        headers = {
            "Authorization": f"Bearer {self._api_key}",
            "Content-Type": "application/json",
        }
        if self.provider == "openrouter":
            # OpenRouter recommended headers (optional but harmless)
            headers["HTTP-Referer"] = "http://localhost:3000"
            headers["X-Title"] = self.settings.app_name
        payload: dict[str, Any] = {
            "model": self._model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        if response_format and self.provider != "nim":
            # NVIDIA NIM accepts response_format but then emits the entire budget as
            # reasoning_content and returns empty content. We rely on the prompt instead.
            payload["response_format"] = response_format
        if self.provider == "nim":
            # Reasoning models spend a large slice of the budget thinking before they
            # emit content; a small max_tokens yields an empty string.
            payload["max_tokens"] = max(max_tokens, self.settings.nim_max_tokens)

        url = f"{self._base_url}/chat/completions"
        try:
            async with httpx.AsyncClient(timeout=self._timeout) as client:
                resp = await client.post(url, headers=headers, json=payload)
                resp.raise_for_status()
                data = resp.json()
            content = self._extract_content(data)
            if content:
                _last_truncated = self._is_truncated(data)
                return content
            # Some reasoning models may consume tokens for reasoning and return empty content.
            # Retry once with higher max_tokens and an explicit format nudge.
            retry_payload = dict(payload)
            retry_payload["max_tokens"] = max(max_tokens, 1600)
            retry_messages = list(messages)
            wants_json = bool(response_format) or any("json" in (m.get("content") or "").lower() for m in messages)
            retry_messages.append({
                "role": "user",
                "content": "Return the final answer now as valid JSON only." if wants_json else "Respond with the final answer only."
            })
            retry_payload["messages"] = retry_messages
            async with httpx.AsyncClient(timeout=self._timeout) as client:
                resp = await client.post(url, headers=headers, json=retry_payload)
                resp.raise_for_status()
                data = resp.json()
            content = self._extract_content(data)
            if content:
                _last_truncated = self._is_truncated(data)
                return content
            # If provider ignores response_format, retry without it.
            if response_format and "response_format" in retry_payload:
                retry_payload.pop("response_format", None)
                async with httpx.AsyncClient(timeout=self._timeout) as client:
                    resp = await client.post(url, headers=headers, json=retry_payload)
                    resp.raise_for_status()
                    data = resp.json()
                content = self._extract_content(data)
                if content:
                    _last_truncated = self._is_truncated(data)
                    return content
            logger.warning("OpenRouter returned empty content; using local fallback.")
            _last_fallback_reason = "empty_content"
            return self._fallback_response(messages, reason="empty_content")
        except Exception as exc:  # noqa: BLE001
            logger.warning("OpenRouter call failed, using local fallback: %s", exc)
            _last_fallback_reason = "provider_error"
            return self._fallback_response(messages, reason="provider_error")

    @staticmethod
    def _is_truncated(data: dict[str, Any]) -> bool:
        """True when the provider stopped at max_tokens, so the content may be incomplete."""
        try:
            return data["choices"][0].get("finish_reason") == "length"
        except Exception:  # noqa: BLE001
            return False

    def _extract_content(self, data: dict[str, Any]) -> str:
        try:
            message = data["choices"][0]["message"]
        except Exception:
            return ""
        content = message.get("content")
        if isinstance(content, str) and content.strip():
            return content.strip()
        # Some providers return structured content parts.
        if isinstance(content, list):
            parts: list[str] = []
            for part in content:
                if isinstance(part, dict):
                    text = part.get("text")
                    if isinstance(text, str) and text.strip():
                        parts.append(text.strip())
            if parts:
                return "\n".join(parts).strip()
        # Some reasoning models place usable output in the reasoning field when content is empty.
        # OpenRouter uses "reasoning"; NVIDIA NIM uses "reasoning_content".
        for field in ("reasoning", "reasoning_content"):
            reasoning = message.get(field)
            if isinstance(reasoning, str) and reasoning.strip():
                # Try to extract a JSON object if present (useful for evaluator calls).
                start = reasoning.find("{")
                end = reasoning.rfind("}")
                if start != -1 and end > start:
                    candidate = reasoning[start : end + 1].strip()
                    if candidate.startswith("{") and candidate.endswith("}"):
                        return candidate
        return ""

    def _fallback_response(self, messages: list[dict[str, str]], *, reason: str = "unconfigured") -> str:
        """Safe local fallback. Keeps the end-to-end flow working without an API key or on provider failure."""
        joined = " ".join(m.get("content", "") for m in messages).lower()
        if reason == "empty_content":
            feedback = "Automatic evaluation fallback: model returned empty/unparseable content. Please retry or use a different model."
        elif reason == "provider_error":
            feedback = "Automatic evaluation fallback: LLM provider call failed. Please retry."
        else:
            feedback = "Mock evaluation (no OPENROUTER_API_KEY configured). Provide an API key for real LLM-based dynamic scoring."

        # If evaluator expects JSON, return a minimal structured rubric.
        if "return json" in joined and "rubric" in joined:
            return json.dumps(
                {
                    "is_correct": False,
                    "diagnosis_score": 50,
                    "process_score": 50,
                    "total_score": 50,
                    "feedback": feedback,
                    "rubric": {
                        "history_taking": {"score": 50, "comment": "Fallback score."},
                        "question_quality": {"score": 50, "comment": "Fallback score."},
                        "clinical_reasoning": {"score": 50, "comment": "Fallback score."},
                        "communication": {"score": 50, "comment": "Fallback score."},
                        "diagnosis_accuracy": {"score": 50, "comment": "Fallback score."},
                    },
                    "strengths": [],
                    "areas_for_improvement": ["Retry evaluation with a stable model/output format."],
                }
            )
        # Never echo the prompt here: it contains the case context and ground-truth diagnosis.
        logger.warning("Patient simulation fallback used (reason=%s); returning neutral in-role reply.", reason)
        return "I'm sorry, I'm a bit overwhelmed right now. Could you ask me that again a little more simply?"


llm_service = LLMService()
