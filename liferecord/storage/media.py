"""Save media files into the vault: vault/media/YYYY/MM/DD/."""
from __future__ import annotations

from pathlib import Path

import numpy as np
import soundfile as sf

from liferecord.processors.vad import SAMPLE_RATE, SpeechSegment


def media_dir(vault: Path, seg_start) -> Path:
    d = Path(vault) / "media" / seg_start.strftime("%Y/%m/%d")
    d.mkdir(parents=True, exist_ok=True)
    return d


def save_segment_opus(segment: SpeechSegment, vault: Path) -> Path:
    """Write a speech segment as Ogg Opus (small, plays in Obsidian, accepted by DeepSeek ASR)."""
    path = media_dir(vault, segment.start) / f"audio_{segment.start:%H%M%S}_{segment.start.microsecond // 1000:03d}.opus"
    audio = np.clip(segment.audio, -1.0, 1.0)
    sf.write(str(path), audio, SAMPLE_RATE, format="OGG", subtype="OPUS")
    return path
