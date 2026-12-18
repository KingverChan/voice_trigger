"""Quick manual check of the configured ASR engine.

Usage: python scripts/try_asr.py path/to/audio.wav   (16-bit WAV or Ogg Opus, <=120 s)
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from liferecord.core.config import load_config
from liferecord.processors.asr import create_asr

if len(sys.argv) != 2:
    sys.exit(__doc__)
asr = create_asr(load_config()["asr"])
print(asr.transcribe(Path(sys.argv[1])))
