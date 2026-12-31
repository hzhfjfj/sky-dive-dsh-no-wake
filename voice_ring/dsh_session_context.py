"""Read recent main-brain messages from a DSH session store.

DSH persists each session as an append-only JSONL stream (optionally zstd
compressed). The local cerebellum does not receive the main brain's internal
tool calls, but it can recover the user/assistant conversation history from
this file without forcing the host to restate it.
"""

from __future__ import annotations

import io
import json
import os
from pathlib import Path

_TOOL_BLOCK_TYPES = {"tool-call", "tool_use", "tool_call"}


def _find_session_file(session_id: str | None = None) -> Path | None:
    home = Path(os.environ.get("DSH_HOME") or (Path.home() / ".dsh"))
    sessions = home / "sessions"
    if not sessions.is_dir():
        return None
    if session_id:
        value = str(session_id).strip()
        folders = [value]
        if not value.startswith("session-"):
            folders.append("session-" + value)
        for folder in folders:
            for root in sessions.glob(f"*/{folder}"):
                for name in ("session.v4.jsonl.zstd", "session.v4.jsonl"):
                    candidate = root / name
                    if candidate.is_file():
                        return candidate
    files = list(sessions.rglob("session.v4.jsonl.zstd")) + list(
        sessions.rglob("session.v4.jsonl")
    )
    if not files:
        return None
    return max(files, key=lambda item: item.stat().st_mtime)


def _iter_lines(path: Path):
    if path.suffix == ".zstd":
        import zstandard as zstd

        with path.open("rb") as handle:
            decompressor = zstd.ZstdDecompressor()
            with decompressor.stream_reader(handle) as reader:
                yield from io.TextIOWrapper(
                    reader, encoding="utf-8", errors="replace"
                )
        return
    with path.open("r", encoding="utf-8", errors="replace") as handle:
        yield from handle


def load_session_system_text(
    session_id: str | None = None,
    *,
    session_file: Path | None = None,
) -> str:
    """Return the first system prompt text saved for a DSH session."""
    path = Path(session_file) if session_file is not None else _find_session_file(session_id)
    if path is None or not path.is_file():
        return ""
    for obj in _read_records(path):
        if obj.get("type") != "system/message":
            continue
        data = obj.get("data") or {}
        message = data.get("message") if isinstance(data, dict) else None
        blocks = message.get("content") if isinstance(message, dict) else None
        text = _text_from_blocks(blocks)
        if text:
            return text
    return ""


def _text_from_blocks(blocks) -> str:
    if isinstance(blocks, str):
        return blocks.strip()
    if not isinstance(blocks, list):
        return ""
    parts = []
    for block in blocks:
        if isinstance(block, dict) and block.get("type") == "text":
            text = str(block.get("text") or "").strip()
            if text:
                parts.append(text)
    return "\n".join(parts).strip()


def _read_records(path: Path):
    try:
        for line in _iter_lines(path):
            line = line.strip()
            if not line:
                continue
            try:
                yield json.loads(line)
            except Exception:  # noqa: BLE001
                continue
    except Exception:  # noqa: BLE001
        return


def load_recent_dsh_messages(
    session_id: str | None = None,
    *,
    limit: int = 10,
    session_file: Path | None = None,
) -> list[tuple[str, str]]:
    path = Path(session_file) if session_file is not None else _find_session_file(session_id)
    if path is None or not path.is_file():
        return []
    user_messages: list[tuple[int, str]] = []
    assistant_turns: dict[object, tuple[int, list]] = {}
    for obj in _read_records(path):
        kind = obj.get("type")
        seq = int(obj.get("seq") or 0)
        data = obj.get("data") or {}
        if kind == "user/message":
            text = _text_from_blocks(data.get("content"))
            if text and not text.startswith(
                ("Time sampled while preparing turn", "Browser time zone")
            ):
                user_messages.append((seq, text))
        elif kind == "assistant/message":
            message = data.get("message") or {}
            blocks = message.get("content") if isinstance(message, dict) else None
            turn = data.get("turn")
            key = turn if turn is not None else seq
            assistant_turns[key] = (seq, blocks if isinstance(blocks, list) else [])
    completed: list[tuple[int, str]] = []
    for seq, blocks in assistant_turns.values():
        if any(
            isinstance(block, dict) and block.get("type") in _TOOL_BLOCK_TYPES
            for block in blocks
        ):
            continue
        text = _text_from_blocks(blocks)
        if text:
            completed.append((seq, text))
    if not completed:
        return []
    cutoff = max(seq for seq, _ in completed)
    items = [
        (seq, "user", text)
        for seq, text in user_messages
        if seq <= cutoff
    ]
    items += [(seq, "assistant", text) for seq, text in completed]
    items.sort(key=lambda item: item[0])
    recent = items[-max(1, int(limit)):]
    return [(role, text) for _seq, role, text in recent]
