from __future__ import annotations

import threading
from types import SimpleNamespace

import voice_ring.audio.runtime as runtime_module
from voice_ring.audio.runtime import AudioRuntime
from voice_ring.cerebellum_local import (
    LocalCerebellum,
    _build_manual_prompt_input,
    _build_prompt_input,
    _clean_long_prompt_script,
    _clean_prompt_script,
    _normalize_ai_labels,
)
from voice_ring.events import ListEventSink
from voice_ring.prompt_overlay import (
    break_at_punctuation,
    load_overlay_enabled,
    load_overlay_manual_input,
    load_overlay_position,
    load_overlay_settings,
    load_overlay_speak_enabled,
    save_overlay_enabled,
    save_overlay_manual_input,
    save_overlay_position,
    save_overlay_settings,
    save_overlay_speak_enabled,
)


def test_prompt_input_includes_recent_context():
    prompt = _build_prompt_input(
        "帮我回复客户微信",
        [
            ("user", "先看昨天那个客户"),
            ("assistant", "已经把他的需求整理好了"),
            ("user", "帮我回复客户微信"),
        ],
    )
    assert "先看昨天那个客户" in prompt
    assert "已经把他的需求整理好了" in prompt
    assert "帮我回复客户微信" in prompt


def test_ai_is_always_called_ai():
    assert (
        _normalize_ai_labels("小脑会看，它会改，大模型也会学，其他内容不变，它们会继续。")
        == "AI会看，AI会改，AI也会学，其他内容不变，AI会继续。"
    )


def test_each_punctuation_gets_its_own_display_line():
    assert break_at_punctuation("你好，世界。再见！") == "你好，\n世界。\n再见！"
    assert break_at_punctuation("确定吗？") == "确定吗？"


def test_overlay_settings_persist_and_are_clamped(tmp_path):
    path = tmp_path / "prompt_overlay.json"
    save_overlay_settings(path, 30, 12)
    assert load_overlay_settings(path) == (30, 12)
    save_overlay_settings(path, 999, -5)
    assert load_overlay_settings(path) == (96, 0)
    save_overlay_settings(path, 30, 999)
    assert load_overlay_settings(path) == (30, 120)


def test_overlay_position_persists_with_font_settings(tmp_path):
    path = tmp_path / "prompt_overlay.json"
    save_overlay_position(path, 240, 120)
    assert load_overlay_position(path) == (240, 120)
    save_overlay_settings(path, 60, 18)
    assert load_overlay_position(path) == (240, 120)
    assert load_overlay_settings(path) == (60, 18)


def test_overlay_manual_input_persists(tmp_path):
    path = tmp_path / "prompt_overlay.json"
    assert load_overlay_manual_input(path) == ""
    save_overlay_manual_input(path, "请做一次压力测试")
    save_overlay_settings(path, 60, 18)
    assert load_overlay_manual_input(path) == "请做一次压力测试"


def test_overlay_speak_switch_persists(tmp_path):
    path = tmp_path / "prompt_overlay.json"
    assert load_overlay_speak_enabled(path) is False
    save_overlay_speak_enabled(path, True)
    save_overlay_settings(path, 60, 18)
    assert load_overlay_speak_enabled(path) is True


def test_overlay_enabled_persists(tmp_path):
    path = tmp_path / "prompt_overlay.json"
    assert load_overlay_enabled(path) is True
    save_overlay_enabled(path, False)
    save_overlay_settings(path, 60, 18)
    assert load_overlay_enabled(path) is False
    save_overlay_enabled(path, True)
    assert load_overlay_enabled(path) is True


def test_runtime_overlay_switch_hides_and_persists(monkeypatch, tmp_path):
    monkeypatch.setattr(runtime_module.config, "PROMPT_OVERLAY", True)
    monkeypatch.setattr(runtime_module.config, "default_data_dir", lambda: tmp_path)
    saved = []
    monkeypatch.setattr(
        runtime_module,
        "save_overlay_enabled",
        lambda path, value: saved.append((path, value)),
    )
    overlay = SimpleNamespace(visible=True, hide_called=False)
    overlay.hide = lambda: setattr(overlay, "hide_called", True)
    resumed = []
    fake = SimpleNamespace(
        _prompt_overlay_enabled=True,
        _prompt_lifecycle_active=True,
        _prompt_request_id=3,
        _prompt_overlay=overlay,
        _cancel_auto_next_prompt=lambda: None,
        _cancel_next_prompt=lambda: None,
        _stop_prompt_text=lambda: None,
        _resume_listening_after_prompt=lambda: resumed.append(True),
        events=SimpleNamespace(emit=lambda *args, **kwargs: None),
    )
    result = AudioRuntime.set_prompt_overlay_enabled(fake, False)
    assert result["ok"] is True
    assert result["prompt_overlay_enabled"] is False
    assert fake._prompt_overlay_enabled is False
    assert overlay.hide_called is True
    assert resumed
    assert saved[-1][1] is False

    result = AudioRuntime.set_prompt_overlay_enabled(fake, True)
    assert result["prompt_overlay_enabled"] is True
    assert fake._prompt_overlay_enabled is True
    assert saved[-1][1] is True


def test_manual_rewrite_uses_manual_text_as_new_prompt_input():
    class FakeLocal:
        last_error = ""

        def __init__(self):
            self.commands: list[str] = []
            self.manual: list[bool] = []

        def generate_prompt_script(self, command, context=None, *, manual=False):
            self.commands.append(command)
            self.manual.append(manual)
            return "重新生成的五段长稿"

    class FakeOverlay:
        def __init__(self):
            self.updated: tuple[str, str] | None = None

        def update(self, task, text):
            self.updated = (task, text)

    local = FakeLocal()
    overlay = FakeOverlay()
    events = ListEventSink()
    runtime = SimpleNamespace(
        _prompt_request_id=7,
        _prompt_lifecycle_active=True,
        _local_cerebellum=local,
        _prompt_overlay=overlay,
        events=events,
        _log_prompt_history=lambda *args, **kwargs: None,
    )
    AudioRuntime._rewrite_prompt_with_text(
        runtime,
        "原直播任务",
        "观众朋友今天聊焊接机器人",
        7,
        [("user", "原任务")],
    )
    assert local.commands == ["观众朋友今天聊焊接机器人"]
    assert local.manual == [True]
    assert overlay.updated == ("原直播任务", "重新生成的五段长稿")
    assert events.of_kind("log")


def test_load_session_system_text_reads_persona(tmp_path):
    from voice_ring.dsh_session_context import load_session_system_text

    path = tmp_path / "session.v4.jsonl"
    path.write_text(
        '{"type":"system/message","data":{"message":{"content":[{"type":"text","text":"你是「玄机先生」"}]}}}\n',
        encoding="utf-8",
    )
    assert "玄机先生" in load_session_system_text(session_file=path)


def test_manual_prompt_input_includes_current_session_context():
    value = _build_manual_prompt_input(
        "直播间有点冷场",
        [("user", "当前会话主题：浮窗内容要贴合会话"), ("assistant", "已接入上下文")],
    )
    assert "当前会话主题：浮窗内容要贴合会话" in value
    assert "已接入上下文" in value


def test_prompt_provider_defaults_to_brain_api(monkeypatch):
    local = LocalCerebellum.__new__(LocalCerebellum)
    local._brain_prompt_settings_getter = lambda: SimpleNamespace(provider="openai")
    monkeypatch.delenv("VOICE_RING_PROMPT_PROVIDER", raising=False)
    assert local.prompt_provider() == "brain"
    monkeypatch.setenv("VOICE_RING_PROMPT_PROVIDER", "local")
    assert local.prompt_provider() == "local"


def test_auto_next_generation_uses_current_input_without_manual_edit():
    queued: list[str] = []

    class FakeOverlay:
        visible = True
        speaking = True
        manual_input = "直播间有点冷场，直接跟观众聊 AI 自动化"

    runtime = SimpleNamespace(
        _prompt_lifecycle_active=True,
        _prompt_overlay=FakeOverlay(),
        _next_prompt_pending=False,
        _next_prompt_ready=False,
        _state_lock=threading.Lock(),
        _auto_next_timer=None,
        _tts_prompt_busy=lambda: True,
        _queue_next_prompt_generation=queued.append,
    )
    AudioRuntime._run_auto_next_prompt(runtime)
    assert queued == ["直播间有点冷场，直接跟观众聊 AI 自动化"]


def test_auto_next_generation_falls_back_to_current_session_topic():
    queued: list[str] = []

    class FakeOverlay:
        visible = True
        speaking = True
        manual_input = ""

    runtime = SimpleNamespace(
        _prompt_lifecycle_active=True,
        _prompt_overlay=FakeOverlay(),
        _next_prompt_pending=False,
        _next_prompt_ready=False,
        _state_lock=threading.Lock(),
        _auto_next_timer=None,
        _tts_prompt_busy=lambda: True,
        _queue_next_prompt_generation=queued.append,
    )
    AudioRuntime._run_auto_next_prompt(runtime)
    assert len(queued) == 1
    assert "当前 DSH 会话主题" in queued[0]


def test_long_generated_script_keeps_five_paragraphs():
    raw = "\n\n".join(f"第{i}段内容，我正在让 AI 做事。" for i in range(1, 6))
    cleaned = _clean_long_prompt_script(raw)
    assert len(cleaned.split("\n\n")) == 5


def test_generated_script_is_split_into_three_lines():
    raw = (
        "我正在让 AI 帮我看这条客户消息，它会先读懂意思再组织回复，"
        "现在的 AI 技术真是日新月异。"
    )
    cleaned = _clean_prompt_script(raw)
    assert len(cleaned.splitlines()) == 3
    assert "AI 技术" in cleaned.splitlines()[-1]
