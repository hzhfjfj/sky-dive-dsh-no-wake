from __future__ import annotations

import numpy as np

from voice_ring.audio.vad import EnergyVad, VadConfig
from voice_ring.core.streaming import merge_stream_text


def test_streaming_merge_removes_overlap():
    assert (
        merge_stream_text("我们正在介绍", "介绍一台焊接设备")
        == "我们正在介绍一台焊接设备"
    )
    assert merge_stream_text("一二三", "三四五") == "一二三四五"
    assert merge_stream_text("", "你好") == "你好"
    assert merge_stream_text("你好", "") == "你好"
    assert merge_stream_text("甲乙", "丙丁") == "甲乙丙丁"


def test_vad_exposes_speech_audio_only_up_to_last_voiced_frame():
    samples = np.zeros(16_000 * 5 // 2, dtype="<i2")
    tone = (np.sin(np.arange(16_000) / 16_000 * 2 * np.pi * 800) * 8000).astype(
        "<i2"
    )
    samples[16_000 : 16_000 * 2] = tone
    vad = EnergyVad(VadConfig(max_utter_ms=300_000))
    speech = []
    vad.on_speech_start = lambda: speech.append(True)
    vad.feed(samples.tobytes())
    assert speech
    # Tone has ended, so the streaming view excludes trailing silence.
    assert len(vad.speech_audio) <= 16_000 * 2 * 2
    assert len(vad.speech_audio) >= 16_000 * 2
