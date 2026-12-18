"""Silero VAD (ONNX) and a streaming segmenter that cuts audio into speech segments.

Feed 16 kHz mono audio in chunks of any size; get back finished SpeechSegments.
No microphone or file I/O here, so the same code works for the desktop collector,
a file importer, or a standalone voice-input service.
"""
from __future__ import annotations

import urllib.request
from collections import deque
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path

import numpy as np

SAMPLE_RATE = 16000
FRAME = 512        # samples per Silero frame at 16 kHz (32 ms)
CONTEXT = 64       # samples of the previous frame the model expects in front
MODEL_URL = "https://raw.githubusercontent.com/snakers4/silero-vad/master/src/silero_vad/data/silero_vad.onnx"


def ensure_model(path: Path) -> Path:
    """Download the Silero ONNX model on first use."""
    path = Path(path)
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".download")
        urllib.request.urlretrieve(MODEL_URL, tmp)
        tmp.replace(path)
    return path


class SileroVAD:
    """Speech probability for each 512-sample frame. Keeps state between calls."""

    def __init__(self, model_path: Path):
        import onnxruntime

        opts = onnxruntime.SessionOptions()
        opts.inter_op_num_threads = 1
        opts.intra_op_num_threads = 1
        self.session = onnxruntime.InferenceSession(
            str(ensure_model(model_path)), sess_options=opts, providers=["CPUExecutionProvider"]
        )
        self.reset()

    def reset(self) -> None:
        self._state = np.zeros((2, 1, 128), dtype=np.float32)
        self._context = np.zeros((1, CONTEXT), dtype=np.float32)

    def __call__(self, frame: np.ndarray) -> float:
        x = np.concatenate([self._context, frame.reshape(1, FRAME).astype(np.float32)], axis=1)
        out, self._state = self.session.run(
            None, {"input": x, "state": self._state, "sr": np.array(SAMPLE_RATE, dtype=np.int64)}
        )
        self._context = x[:, -CONTEXT:]
        return float(out[0][0])


@dataclass
class SpeechSegment:
    start: datetime
    end: datetime
    audio: np.ndarray          # float32 mono, 16 kHz, range -1..1
    forced_cut: bool = False   # True when cut at max length instead of at a pause

    @property
    def duration(self) -> float:
        return len(self.audio) / SAMPLE_RATE


class VADSegmenter:
    """Streaming state machine: silence -> speech -> silence emits one segment.

    max_segment_s keeps every segment under the ASR limit (DeepSeek: 120 s).
    """

    def __init__(
        self,
        vad: SileroVAD,
        threshold: float = 0.5,
        min_silence_ms: int = 800,
        min_speech_ms: int = 300,
        pad_ms: int = 300,
        max_segment_s: float = 115.0,
    ):
        ms = lambda v: max(1, round(v * SAMPLE_RATE / 1000 / FRAME))
        self.vad = vad
        self.threshold = threshold
        self.neg_threshold = max(threshold - 0.15, 0.01)
        self.min_silence_frames = ms(min_silence_ms)
        self.min_speech_frames = ms(min_speech_ms)
        self.pad_frames = ms(pad_ms)
        self.max_frames = int(max_segment_s * SAMPLE_RATE / FRAME)
        self.reset()

    def reset(self, stream_start: datetime | None = None) -> None:
        self.vad.reset()
        self.stream_start = stream_start or datetime.now()
        self._pos = 0                     # frames processed since stream_start
        self._buf = np.zeros(0, dtype=np.float32)
        self._preroll: deque[np.ndarray] = deque(maxlen=self.pad_frames)
        self._seg: list[np.ndarray] = []
        self._seg_start = 0
        self._speech_frames = 0
        self._silence = 0
        self._in_speech = False

    def feed(self, pcm: np.ndarray) -> list[SpeechSegment]:
        """Feed audio (float32 -1..1 or int16). Returns segments finished in this chunk."""
        if pcm.dtype == np.int16:
            pcm = pcm.astype(np.float32) / 32768.0
        self._buf = np.concatenate([self._buf, pcm.astype(np.float32).ravel()])
        out: list[SpeechSegment] = []
        n = len(self._buf) // FRAME
        for i in range(n):
            seg = self._step(self._buf[i * FRAME:(i + 1) * FRAME])
            if seg:
                out.append(seg)
        self._buf = self._buf[n * FRAME:]
        return out

    def flush(self) -> list[SpeechSegment]:
        """End of stream: emit whatever speech is still open."""
        seg = self._emit(forced=False) if self._in_speech else None
        self._in_speech = False
        return [seg] if seg else []

    def _step(self, frame: np.ndarray) -> SpeechSegment | None:
        p = self.vad(frame)
        result = None
        if not self._in_speech:
            if p >= self.threshold:
                self._in_speech = True
                self._seg = list(self._preroll) + [frame]
                self._seg_start = self._pos - len(self._preroll)
                self._speech_frames, self._silence = 1, 0
                self._preroll.clear()
            else:
                self._preroll.append(frame)
        else:
            self._seg.append(frame)
            if p < self.neg_threshold:
                self._silence += 1
            else:
                self._silence = 0
                self._speech_frames += 1
            if self._silence >= self.min_silence_frames:
                drop = max(self._silence - self.pad_frames, 0)
                if drop:
                    del self._seg[-drop:]
                result = self._emit(forced=False)
                self._in_speech = False
            elif len(self._seg) >= self.max_frames:
                result = self._emit(forced=True)
                self._seg, self._seg_start = [], self._pos + 1
                self._speech_frames = self._silence = 0
        self._pos += 1
        return result

    def _emit(self, forced: bool) -> SpeechSegment | None:
        if not self._seg or self._speech_frames < self.min_speech_frames and not forced:
            return None
        to_time = lambda f: self.stream_start + timedelta(seconds=f * FRAME / SAMPLE_RATE)
        audio = np.concatenate(self._seg)
        return SpeechSegment(
            start=to_time(self._seg_start),
            end=to_time(self._seg_start + len(self._seg)),
            audio=audio,
            forced_cut=forced,
        )
