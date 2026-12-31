"""Helpers for incremental streaming ASR transcript assembly."""

from __future__ import annotations


def merge_stream_text(previous: str, new: str, *, dedupe: bool = True) -> str:
    """Merge an overlapping ASR slice into the accumulated transcript.

    Consecutive streaming slices overlap in audio, so their text often shares
    a suffix/prefix at the boundary. The largest such overlap is removed to
    avoid duplicating words. Punctuation/whitespace differences do not need a
    special case here; ASR chunks are consumed as returned.
    """
    old = (previous or "").strip()
    part = (new or "").strip()
    if not old:
        return part
    if not part:
        return old
    if not dedupe:
        return old + part
    max_overlap = min(len(old), len(part), 48)
    for size in range(max_overlap, 0, -1):
        if old.endswith(part[:size]):
            return old + part[size:]
    return old + part
