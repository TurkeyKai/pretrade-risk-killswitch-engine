"""Zero-dependency LM Studio local OpenAI-compatible client with graceful offline fallback."""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from typing import Any, Dict

DEFAULT_LM_STUDIO_URL = "http://localhost:1234/v1"
DEFAULT_MODEL = "local-model"


def query_lm_studio(
    system_prompt: str,
    user_prompt: str,
    fallback_text: str,
    base_url: str = DEFAULT_LM_STUDIO_URL,
    model: str = DEFAULT_MODEL,
    timeout: float = 12.0,
) -> Dict[str, Any]:
    endpoint = base_url.rstrip("/") + "/chat/completions"
    payload = {
        "model": model,
        "temperature": 0.22,
        "max_tokens": 520,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
    }
    req = urllib.request.Request(
        endpoint,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            parsed = json.loads(resp.read().decode("utf-8"))
        content = parsed["choices"][0]["message"]["content"].strip()
        if not content:
            raise ValueError("Empty content from LM Studio")
        return {
            "mode": "lm_studio_live",
            "endpoint": endpoint,
            "model": parsed.get("model", model),
            "commentary": content,
        }
    except (urllib.error.URLError, TimeoutError, KeyError, IndexError, ValueError, OSError) as exc:
        return {
            "mode": "offline_deterministic_fallback",
            "endpoint": endpoint,
            "model": model,
            "fallback_reason": str(exc),
            "commentary": fallback_text,
        }
