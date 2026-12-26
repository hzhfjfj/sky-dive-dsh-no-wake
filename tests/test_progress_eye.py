from __future__ import annotations

from PIL import Image

from voice_ring.progress_eye import (
    EyeProgressMonitor,
    sanitize_progress_text,
)

from conftest import wait_until


def test_progress_text_scrubs_sensitive_values():
    text = sanitize_progress_text(
        "已到恢复码页，邮箱 a@b.com，验证码 123456，代码 f519d-dce76"
    )
    assert "a@b.com" not in text
    assert "123456" not in text
    assert "f519d-dce76" not in text
    assert "[邮箱]" in text
    assert "[数字]" in text
    assert "[内容]" in text
    assert sanitize_progress_text("无明显变化") == ""


def test_eye_progress_emits_only_after_visual_change():
    frames = [
        Image.new("RGB", (80, 50), "white"),
        Image.new("RGB", (80, 50), "white"),
        Image.new("RGB", (80, 50), "black"),
        Image.new("RGB", (80, 50), "white"),
    ]
    state = {"i": 0}

    def capture():
        index = min(state["i"], len(frames) - 1)
        state["i"] += 1
        return frames[index]

    def analyze(image, task):
        assert task == "帮我处理这个任务"
        if image.getpixel((0, 0)) == (0, 0, 0):
            return "画面显示第二步"
        return "画面显示第一步"

    emitted: list[str] = []
    monitor = EyeProgressMonitor(
        emitted.append,
        should_run=lambda: True,
        get_task=lambda: "帮我处理这个任务",
        interval_s=0.01,
        capture_fn=capture,
        analyze_fn=analyze,
    )
    monitor.start()
    try:
        assert wait_until(lambda: len(emitted) >= 2, timeout=4.0)
    finally:
        monitor.stop()
    assert emitted == ["画面显示第二步", "画面显示第一步"]
