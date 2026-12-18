"""Swappable ASR interface: cloud now, local faster-whisper / SenseVoice later."""
from abc import ABC, abstractmethod
from pathlib import Path


class ASREngine(ABC):
    @abstractmethod
    def transcribe(self, audio_path: Path) -> str:
        """Return the transcript of one audio segment."""
