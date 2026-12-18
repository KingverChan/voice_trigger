"""Shared event model written by every collector to the daily JSONL logs."""
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any


@dataclass
class Event:
    source: str            # e.g. "clipboard", "audio", "browser", "window"
    ts: datetime
    data: dict[str, Any] = field(default_factory=dict)
    device: str = "desktop"
