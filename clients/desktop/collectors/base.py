"""Base class for laptop collectors. Each one appends Events to its own JSONL file per day."""
from abc import ABC, abstractmethod


class Collector(ABC):
    name: str = ""

    @abstractmethod
    def start(self) -> None: ...

    @abstractmethod
    def stop(self) -> None: ...
