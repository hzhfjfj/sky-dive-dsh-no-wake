from __future__ import annotations

from types import SimpleNamespace

from voice_ring.audio.runtime import AudioRuntime
from voice_ring.cerebellum_takeover import (
    CerebellumTakeover,
    is_takeover_exit,
    is_takeover_trigger,
)

from conftest import wait_until


def test_takeover_phrases():
    assert is_takeover_trigger("我要离开了，小脑接管")
    assert is_takeover_trigger("我离开一下，小脑接管")
    assert is_takeover_trigger("我离开一下")
    assert is_takeover_trigger("小脑接管")
    assert not is_takeover_trigger("今天天气不错")
    assert is_takeover_exit("我回来了")
    assert is_takeover_exit("小脑退出")
    assert is_takeover_exit("结束接管")
    assert not is_takeover_exit("继续聊")


class _FakeLocal:
    def __init__(self):
        self.calls = 0

    def generate_warmup(self, history, previous=None):
        self.calls += 1
        return f"小脑话题{self.calls}？"


class _FakeRuntime:
    def __init__(self):
        self.conversation = SimpleNamespace(
            announcer=SimpleNamespace(tts=None)
        )
        self.spoken = []
        self.published = []
        self._awaiting = False
        self._voice_active = False
        self.dialogue = [("assistant", "前面聊到 AI 工具")]

    def awaiting_dsh_reply(self):
        return self._awaiting

    def voice_active(self):
        return self._voice_active

    def dialogue_snapshot(self, limit=6):
        return self.dialogue[-limit:], len(self.dialogue)

    def speak_takeover_question(self, text):
        self.spoken.append(text)
        return True

    def publish_takeover_topic(self, topic):
        self.published.append(topic)
        self._awaiting = True
        # Simulate a quick main-brain answer in the same tick.
        self._awaiting = False
        return len(self.published)


def test_takeover_voice_route_intercepts_and_exits():
    calls = []
    fake = object.__new__(AudioRuntime)
    fake._takeover = None
    fake._start_takeover = lambda: calls.append("start")
    fake._stop_takeover = lambda announce=False: calls.append(("stop", announce))
    AudioRuntime._route_user_text(fake, "我要离开了，小脑接管")
    assert calls == ["start"]

    calls.clear()
    fake._takeover = SimpleNamespace(active=True)
    AudioRuntime._route_user_text(fake, "我回来了")
    assert calls == [("stop", True)]


def test_takeover_alternates_local_topics_and_main_brain():
    fake = _FakeRuntime()
    local = _FakeLocal()
    service = CerebellumTakeover(
        fake, local, pause_seconds=0.05, max_seconds=30.0
    )
    service.start()
    try:
        assert wait_until(lambda: len(fake.published) >= 2, timeout=4.0)
        assert fake.spoken[:2] == ["小脑话题1？", "小脑话题2？"]
        assert fake.published[:2] == fake.spoken[:2]
    finally:
        service.stop()
    assert not service.active
