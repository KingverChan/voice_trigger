"""Try VAD (+ ASR) on a file or the microphone.

  python scripts/try_vad.py some_audio.wav        # cut a file into segments
  python scripts/try_vad.py --mic                 # live microphone, Ctrl+C to stop
  add --no-asr to only cut and save audio without calling the ASR API

Segments are saved as .opus under LifeRecordData/vault/media/YYYY/MM/DD/.
"""
import argparse
import queue
import sys
from datetime import datetime
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from liferecord.core.config import load_config
from liferecord.processors.asr import create_asr
from liferecord.processors.speech import SpeechPipeline
from liferecord.processors.vad import SAMPLE_RATE, SileroVAD, VADSegmenter


def build(cfg, use_asr):
    v = dict(cfg.get("vad", {}))
    model = ROOT / v.pop("model_path", "models/silero_vad.onnx")
    seg = VADSegmenter(SileroVAD(model), **v)
    asr = create_asr(cfg["asr"]) if use_asr else None
    data_dir = Path(cfg.get("paths", {}).get("data_dir", "LifeRecordData"))
    vault = (data_dir if data_dir.is_absolute() else ROOT / data_dir) / "vault"
    return SpeechPipeline(seg, asr, vault)


def show(results):
    for t in results:
        cut = " [forced cut]" if t.forced_cut else ""
        print(f"{t.start:%H:%M:%S}-{t.end:%H:%M:%S}{cut}  {t.audio_path.name}  {t.text}")


def run_file(pipe, path):
    import soundfile as sf
    audio, sr = sf.read(path, dtype="float32", always_2d=True)
    audio = audio[:, 0]
    if sr != SAMPLE_RATE:  # simple linear resample, fine for a test
        n = int(len(audio) * SAMPLE_RATE / sr)
        audio = np.interp(np.linspace(0, len(audio) - 1, n), np.arange(len(audio)), audio).astype(np.float32)
    pipe.segmenter.reset(stream_start=datetime.now())
    for i in range(0, len(audio), SAMPLE_RATE):  # feed 1 s at a time, like a live stream
        show(pipe.feed(audio[i:i + SAMPLE_RATE]))
    show(pipe.flush())


def run_mic(pipe):
    import sounddevice as sd
    q = queue.Queue()
    pipe.segmenter.reset(stream_start=datetime.now())
    with sd.InputStream(samplerate=SAMPLE_RATE, channels=1, dtype="float32", blocksize=512,
                        callback=lambda data, *_: q.put(data[:, 0].copy())):
        print("Listening... Ctrl+C to stop")
        try:
            while True:
                show(pipe.feed(q.get()))
        except KeyboardInterrupt:
            show(pipe.flush())


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("file", nargs="?")
    ap.add_argument("--mic", action="store_true")
    ap.add_argument("--no-asr", action="store_true")
    a = ap.parse_args()
    if not a.file and not a.mic:
        ap.error("give an audio file or --mic")
    pipe = build(load_config(), use_asr=not a.no_asr)
    run_mic(pipe) if a.mic else run_file(pipe, a.file)
