"""VAD + ASR in one object: feed audio, get transcribed segments back.

Kept free of microphone and scheduler code so it can later be wrapped as a
standalone local voice-input service.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

import numpy as np

from liferecord.processors.asr import ASREngine
from liferecord.processors.vad import SpeechSegment, VADSegmenter
from liferecord.storage.media import save_segment_opus


@dataclass
class Transcript:
    start: datetime
    end: datetime
    text: str
    audio_path: Path
    forced_cut: bool = False


class SpeechPipeline:
    def __init__(self, segmenter: VADSegmenter, asr: ASREngine | None, vault: Path):
        self.segmenter = segmenter
        self.asr = asr          # None = only cut and save audio, no transcription
        self.vault = Path(vault)

    def feed(self, pcm: np.ndarray) -> list[Transcript]:
        return [self._handle(s) for s in self.segmenter.feed(pcm)]

    def flush(self) -> list[Transcript]:
        return [self._handle(s) for s in self.segmenter.flush()]

    def _handle(self, seg: SpeechSegment) -> Transcript:
        path = save_segment_opus(seg, self.vault)
        text = self.asr.transcribe(path) if self.asr else ""
        return Transcript(seg.start, seg.end, text, path, seg.forced_cut)
