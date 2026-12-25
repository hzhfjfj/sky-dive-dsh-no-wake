"""Conversational post-ASR processing.

This intentionally does NOT apply command-specific cleanup (repeated-character
collapsing, direction/distance conversion, unit completion or command
whitelists) to the content sent to the model. Only:
  * textual garbage/looping-hallucination detection,
  * wake word detection,
  * wake-word removal (content), and
  * length-based semantic completeness for a conversational turn
are applied.
"""

from __future__ import annotations

from dataclasses import dataclass

from . import post
from .wake import WakeMatch, compact, extract_content, find_wake, has_wake


@dataclass(frozen=True)
class ChatTextResult:
    raw: str
    content: str
    wake_found: bool
    garbage: bool
    complete: bool
    display: str


class ChatTextPipeline:
    def __init__(self, min_turn_chars: int = 2, *, require_wake: bool = True) -> None:
        self.min_turn_chars = max(1, int(min_turn_chars))
        self.require_wake = bool(require_wake)

    def evaluate(self, raw: str) -> ChatTextResult:
        raw = raw or ""
        garbage = post.is_garbage(raw)
        match: WakeMatch | None = find_wake(raw)
        if self.require_wake:
            content = extract_content(raw, match) if match is not None else ""
        elif match is not None:
            content = extract_content(raw, match)
        else:
            content = raw.strip()
        complete = len(compact(content)) >= self.min_turn_chars
        return ChatTextResult(
            raw=raw,
            content=content,
            wake_found=match is not None,
            garbage=garbage,
            complete=complete,
            display=content,
        )

    def has_wake_preprocessed(self, raw: str) -> bool:
        """Same wake test used by the newest-to-oldest suffix scan."""
        return has_wake(raw or "")


__all__ = ["ChatTextPipeline", "ChatTextResult"]
