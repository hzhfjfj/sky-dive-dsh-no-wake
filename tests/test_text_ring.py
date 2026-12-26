from __future__ import annotations

from voice_ring.core.text_ring import TextRing


def test_text_ring_keeps_time_labels_and_bounded_history():
    ring = TextRing(max_chunks=2, max_chars=100)
    first = ring.append("第一段", end_time_ms=1800, duration_ms=800)
    second = ring.append("第二段", end_time_ms=3600, duration_ms=1200)
    assert first is not None and second is not None
    assert first.start_time_ms == 1000
    assert first.end_time_ms == 1800
    assert second.start_time_ms == 2400
    assert second.end_time_ms == 3600
    assert ring.snapshot() == [first, second]

    third = ring.append("第三段", end_time_ms=5200, duration_ms=500)
    assert third is not None
    assert len(ring) == 2
    assert ring.snapshot() == [second, third]
    assert ring.joined() == "第二段第三段"

    ring.clear()
    assert len(ring) == 0
    assert ring.snapshot() == []
