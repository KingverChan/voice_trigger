"""DeepSeek cloud ASR: https://api.deepseek.com/v1/tools/asr

Limits: 16-bit PCM WAV or Ogg Opus, max 120 s and 8 MiB per request,
no streaming, language detected automatically.
"""
from __future__ import annotations

import time
from pathlib import Path

import requests

from .base import ASREngine

API_URL = "https://api.deepseek.com/v1/tools/asr"
MAX_BYTES = 8 * 1024 * 1024
RETRY_STATUS = {429, 503, 504}


class ASRError(RuntimeError):
    pass


class DeepSeekASR(ASREngine):
    def __init__(self, api_key: str, timeout: float = 120.0, max_retries: int = 3):
        if not api_key:
            raise ValueError("DeepSeek API key is empty; set [asr].api_key in config.toml")
        self.api_key = api_key
        self.timeout = timeout
        self.max_retries = max_retries
        self.last_duration_ms: int | None = None

    def transcribe(self, audio_path: Path) -> str:
        audio_path = Path(audio_path)
        size = audio_path.stat().st_size
        if size > MAX_BYTES:
            raise ASRError(f"{audio_path.name} is {size} bytes; DeepSeek allows at most 8 MiB")

        for attempt in range(self.max_retries + 1):
            with audio_path.open("rb") as f:
                resp = requests.post(
                    API_URL,
                    headers={"Authorization": f"Bearer {self.api_key}"},
                    files={"file": (audio_path.name, f)},
                    timeout=self.timeout,
                )
            if resp.status_code == 200:
                body = resp.json()
                self.last_duration_ms = body.get("duration_ms")
                return body.get("text", "")
            if resp.status_code in RETRY_STATUS and attempt < self.max_retries:
                time.sleep(2 ** attempt)
                continue
            raise ASRError(f"DeepSeek ASR failed ({resp.status_code}): {resp.text[:300]}")
        raise ASRError("unreachable")
