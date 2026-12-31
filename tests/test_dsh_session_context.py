from __future__ import annotations

import json

from voice_ring.dsh_session_context import load_recent_dsh_messages


def _write_session(path, records):
    path.write_text(
        "\n".join(json.dumps(record, ensure_ascii=False) for record in records),
        encoding="utf-8",
    )


def test_loads_only_completed_dsh_turns(tmp_path):
    path = tmp_path / "session.v4.jsonl"
    records = [
        {
            "type": "user/message",
            "seq": 1,
            "data": {"role": "user", "content": [{"type": "text", "text": "先看客户"}]},
        },
        {
            "type": "assistant/message",
            "seq": 2,
            "data": {
                "turn": 1,
                "step": 1,
                "message": {
                    "role": "assistant",
                    "content": [
                        {"type": "reasoning", "text": "internal"},
                        {"type": "text", "text": "已经看完了"},
                    ],
                },
            },
        },
        {
            "type": "user/message",
            "seq": 3,
            "data": {"role": "user", "content": [{"type": "text", "text": "继续处理"}]},
        },
        {
            "type": "assistant/message",
            "seq": 4,
            "data": {
                "turn": 2,
                "step": 1,
                "message": {
                    "role": "assistant",
                    "content": [
                        {"type": "text", "text": "正在处理"},
                        {"type": "tool-call", "id": "x", "name": "read"},
                    ],
                },
            },
        },
    ]
    _write_session(path, records)
    messages = load_recent_dsh_messages(session_file=path, limit=10)
    assert messages == [("user", "先看客户"), ("assistant", "已经看完了")]


def test_recent_limit_keeps_last_messages(tmp_path):
    path = tmp_path / "session.v4.jsonl"
    records = []
    seq = 1
    for turn in range(1, 4):
        records.append(
            {
                "type": "user/message",
                "seq": seq,
                "data": {"content": [{"type": "text", "text": f"u{turn}"}]},
            }
        )
        seq += 1
        records.append(
            {
                "type": "assistant/message",
                "seq": seq,
                "data": {
                    "turn": turn,
                    "message": {
                        "content": [{"type": "text", "text": f"a{turn}"}]
                    },
                },
            }
        )
        seq += 1
    _write_session(path, records)
    assert load_recent_dsh_messages(session_file=path, limit=3) == [
        ("assistant", "a2"),
        ("user", "u3"),
        ("assistant", "a3"),
    ]
