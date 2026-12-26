"""Bounded ring buffer for final ASR text chunks.

Each entry carries the audio segment's start/end time and duration in the
engine clock, so consumers can order it against the audio ring and the
dialogue without relying on wall-clock timestamps.
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass

from .. import config


@dataclass(frozen=True)
class TextChunk:
    seq: int
    text: str
    start_time_ms: float
    end_time_ms: float
    duration_ms: int


class TextRing:
    """Keep the most recent ASR text chunks, limited by count and characters."""

    def __init__(
        self,
        *,
        max_chunks: int = config.TEXT_RING_MAX_CHUNKS,
        max_chars: int = config.TEXT_RING_MAX_CHARS,
    ) -> None:
        self.max_chunks = max(1, int(max_chunks))
        self.max_chars = max(1, int(max_chars))
        self._items: deque[TextChunk] = deque()
        self._chars = 0
        self._next_seq = 0

    def __len__(self) -> int:
        return len(self._items)

    @property
    def chars(self) -> int:
        return self._chars

    def append(
        self,
        text: str,
        *,
        end_time_ms: float,
        duration_ms: int,
    ) -> TextChunk | None:
        value = (text or "").strip()
        if not value:
            return None
        duration = max(0, int(duration_ms))
        end_ms = float(end_time_ms)
        start_ms = max(0.0, end_ms - duration)
        chunk = TextChunk(
            seq=self._next_seq,
            text=value,
            start_time_ms=start_ms,
            end_time_ms=end_ms,
            duration_ms=duration,
        )
        self._next_seq += 1
        self._items.append(chunk)
        self._chars += len(value)
        self._evict()
        return chunk

    def _evict(self) -> None:
        while self._items and (
            len(self._items) > self.max_chunks or self._chars > self.max_chars
        ):
            old = self._items.popleft()
            self._chars -= len(old.text)

    def snapshot(self, limit: int | None = None) -> list[TextChunk]:
        items = list(self._items)
        if limit is not None and limit > 0:
            items = items[-int(limit):]
        return items

    def joined(self, limit: int | None = None) -> str:
        return "".join(chunk.text for chunk in self.snapshot(limit))

    def clear(self) -> None:
        self._items.clear()
        self._chars = 0
