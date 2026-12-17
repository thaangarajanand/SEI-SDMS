"""Configurable OpenAI-compatible local AI client for Colibrì."""
from __future__ import annotations

import time
from dataclasses import dataclass
import requests
from flask import current_app

from sei_sdis.models.core import AppSetting


@dataclass
class AIConfig:
    enabled: bool
    base_url: str
    api_key: str
    model_name: str
    timeout_seconds: int
    max_context_length: int
    batch_size: int
    concurrency: int
    confidence_threshold: float
    max_retries: int


def load_ai_config() -> AIConfig:
    """Load dynamic AI settings from database AppSetting, falling back to Flask Config."""
    settings = {s.key: s.value for s in AppSetting.query.filter_by(category="ai").all()}

    def _get(key: str, cfg_key: str, default: object) -> str:
        val = settings.get(key)
        if val is None:
            val = current_app.config.get(cfg_key, default)
        return str(default if val is None else val)

    enabled_raw = _get("ai_enabled", "AI_ENABLED", "false").strip().lower()
    return AIConfig(
        enabled=enabled_raw in {"1", "true", "yes", "on"},
        base_url=_get("ai_base_url", "AI_BASE_URL", "http://127.0.0.1:8000/v1").rstrip("/"),
        api_key=str(current_app.config.get("AI_API_KEY", "") or ""),
        model_name=_get("ai_model_name", "AI_MODEL_NAME", "").strip(),
        timeout_seconds=max(2, int(_get("ai_timeout_seconds", "AI_TIMEOUT_SECONDS", 30))),
        max_context_length=max(256, int(_get("ai_max_context_length", "AI_MAX_CONTEXT_LENGTH", 4096))),
        batch_size=max(1, int(_get("ai_batch_size", "AI_BATCH_SIZE", 5))),
        concurrency=max(1, int(_get("ai_concurrency", "AI_CONCURRENCY", 1))),
        confidence_threshold=float(_get("ai_confidence_threshold", "AI_CONFIDENCE_THRESHOLD", 0.70)),
        max_retries=max(0, int(_get("ai_max_retries", "AI_MAX_RETRIES", 2))),
    )


class ColibriClient:
    """OpenAI-compatible HTTP client with timeouts, retries, and graceful offline handling."""

    def __init__(self, cfg: AIConfig | None = None):
        self.cfg = cfg or load_ai_config()

    def _headers(self) -> dict[str, str]:
        headers = {"Content-Type": "application/json"}
        if self.cfg.api_key:
            headers["Authorization"] = f"Bearer {self.cfg.api_key}"
        return headers

    def check_health(self) -> dict:
        if not self.cfg.enabled:
            return {"enabled": False, "available": False, "reason": "AI is disabled in settings"}
        try:
            resp = requests.get(
                f"{self.cfg.base_url}/models",
                headers=self._headers(),
                timeout=min(5, self.cfg.timeout_seconds),
            )
            resp.raise_for_status()
            payload = resp.json() if resp.content else {}
            return {
                "enabled": True,
                "available": True,
                "model_name": self.cfg.model_name,
                "models": payload.get("data", []),
            }
        except Exception as exc:
            return {"enabled": True, "available": False, "reason": str(exc)}

    def chat_completion(self, system_prompt: str, user_prompt: str, temperature: float = 0.1) -> str:
        if not self.cfg.enabled:
            raise RuntimeError("Local AI is disabled")
        if not self.cfg.model_name:
            raise RuntimeError("AI model_name is not configured")

        # Enforce max context guard (~4 chars per token conservative cap)
        char_budget = self.cfg.max_context_length * 3
        trimmed_user = user_prompt[:char_budget]

        payload = {
            "model": self.cfg.model_name,
            "temperature": temperature,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": trimmed_user},
            ],
        }

        last_err: Exception | None = None
        for attempt in range(self.cfg.max_retries + 1):
            try:
                resp = requests.post(
                    f"{self.cfg.base_url}/chat/completions",
                    headers=self._headers(),
                    json=payload,
                    timeout=self.cfg.timeout_seconds,
                )
                resp.raise_for_status()
                data = resp.json()
                return data["choices"][0]["message"]["content"].strip()
            except Exception as exc:
                last_err = exc
                if attempt < self.cfg.max_retries:
                    time.sleep(0.5 * (attempt + 1))
        raise RuntimeError(f"Colibrì API unavailable: {last_err}")

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        if not self.cfg.enabled or not self.cfg.model_name:
            raise RuntimeError("Local AI is disabled or model_name not configured")
        resp = requests.post(
            f"{self.cfg.base_url}/embeddings",
            headers=self._headers(),
            json={"model": self.cfg.model_name, "input": [t[:4000] for t in texts]},
            timeout=self.cfg.timeout_seconds,
        )
        resp.raise_for_status()
        data = resp.json()
        return [item["embedding"] for item in data.get("data", [])]
