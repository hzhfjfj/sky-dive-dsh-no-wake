"""Local-cerebellum takeover mode.

When the host says they are stepping away and the cerebellum should take
over, this service has the local cerebellum invent a topic, speaks it, sends
it to DSH's main brain as a user turn, waits for the main brain's reply, and
then invents the next topic.  The host can end the mode by saying they are
back.
"""

from __future__ import annotations

import logging
import re
import threading
import time

LOGGER = logging.getLogger("voice_ring.takeover")

FALLBACK_TOPICS = (
    "最近 AI 圈最值得聊的变化是什么？",
    "普通人现在最该学的一个 AI 工具是什么？",
    "AI 做内容越来越强，创作者该怎么找到自己的位置？",
    "你觉得 AI 接下来一年会先改变哪个普通人的工作？",
    "AI 助手越来越能自动干活，安全边界应该怎么划？",
    "如果让你挑一个今年最被低估的 AI 进展，你会选哪个？",
)


def _compact(text: str) -> str:
    value = re.sub(r"[\s,，。.!！?？:：;；、\"'“”‘’]+", "", str(text or ""))
    return value.strip().lower()


_TRIGGER_PHRASES = (
    "小脑接管",
    "小脑你接管",
    "小脑你来接管",
    "小脑来接管",
    "你接管",
    "你接管一下",
)
_TRIGGER_LEAVE_RE = re.compile(
    r"我(?:要|得)?(?:离开|走开)(?:一下|一会儿|一会|了)?$"
)
_EXIT_PHRASES = (
    "小脑退出",
    "小脑下线",
    "小脑退下",
    "结束接管",
    "停止接管",
    "取消接管",
    "不用接管",
)
_EXIT_RETURN_RE = re.compile(r"我回来(?:了|啦)?$")


def is_takeover_trigger(text: str) -> bool:
    value = _compact(text)
    if not value:
        return False
    if any(
        phrase in value
        for phrase in (
            "不要小脑接管",
            "别小脑接管",
            "不用小脑接管",
            "取消小脑接管",
        )
    ):
        return False
    if any(phrase in value for phrase in _TRIGGER_PHRASES):
        return True
    return bool(_TRIGGER_LEAVE_RE.search(value))


def is_takeover_exit(text: str) -> bool:
    value = _compact(text)
    if not value:
        return False
    if any(phrase in value for phrase in _EXIT_PHRASES):
        return True
    return bool(_EXIT_RETURN_RE.search(value))


def _clean_topic(text: str, limit: int = 180) -> str:
    value = re.sub(r"\s+", " ", str(text or "")).strip()
    value = value.strip("\"'“”‘’")
    if len(value) > limit:
        value = value[:limit].rstrip()
    return value


class CerebellumTakeover:
    """Keep a local-cerebellum <-> DSH-main-brain conversation going."""

    def __init__(
        self,
        runtime,
        local_cerebellum,
        *,
        pause_seconds: float = 3.0,
        max_seconds: float = 900.0,
    ) -> None:
        self.runtime = runtime
        self._local = local_cerebellum
        self._pause_s = max(0.2, float(pause_seconds))
        self._max_s = max(15.0, float(max_seconds))
        self._stop = threading.Event()
        self._active = False
        self._thread: threading.Thread | None = None
        self._started_at = 0.0
        self._topics: list[str] = []
        self._last_topic = ""
        self._last_error = ""

    @property
    def active(self) -> bool:
        return self._active

    @property
    def last_topic(self) -> str:
        return self._last_topic

    def start(self) -> None:
        if self._active:
            return
        self._active = True
        self._stop.clear()
        self._started_at = time.monotonic()
        self._topics = []
        self._last_topic = ""
        self._last_error = ""
        self._thread = threading.Thread(
            target=self._run,
            name="voice-ring-cerebellum-takeover",
            daemon=True,
        )
        self._thread.start()

    def stop(self) -> None:
        self._active = False
        self._stop.set()
        thread, self._thread = self._thread, None
        if thread is not None and thread.is_alive():
            thread.join(timeout=1.0)

    def _tts(self):
        announcer = getattr(self.runtime.conversation, "announcer", None)
        if announcer is None or getattr(announcer, "enabled", True) is False:
            return None
        return getattr(announcer, "tts", None)

    def _quiet(self) -> bool:
        if self.runtime.awaiting_dsh_reply():
            return False
        if self.runtime.voice_active():
            return False
        tts = self._tts()
        if tts is not None:
            if bool(getattr(tts, "priority_busy", lambda: False)()):
                return False
            if bool(getattr(tts, "warmup_busy", lambda: False)()):
                return False
        return True

    def _wait_quiet(self, timeout_s: float = 45.0) -> bool:
        deadline = time.monotonic() + timeout_s
        while self._active and not self._stop.is_set():
            if self._quiet():
                return True
            if time.monotonic() > deadline:
                return False
            self._stop.wait(0.2)
        return False

    def _next_topic(self) -> str:
        history = []
        snapshot = getattr(self.runtime, "dialogue_snapshot", None)
        if callable(snapshot):
            try:
                history, _ = snapshot(6)
            except Exception:  # noqa: BLE001
                history = []
        if self._local is not None and history:
            try:
                text = self._local.generate_warmup(
                    history, previous=list(self._topics[-4:])
                )
                text = _clean_topic(text)
                if text:
                    return text
            except Exception as exc:  # noqa: BLE001
                self._last_error = str(exc)
        for candidate in FALLBACK_TOPICS:
            if candidate not in self._topics:
                return candidate
        return ""

    def _run(self) -> None:
        try:
            while self._active and not self._stop.is_set():
                if time.monotonic() - self._started_at > self._max_s:
                    self._last_error = "小脑接管超时"
                    break
                # Wait for the acknowledgement or the previous answer to finish.
                if not self._wait_quiet():
                    if not self._active:
                        break
                    continue
                topic = self._next_topic()
                if not self._active or self._stop.is_set():
                    break
                if not topic:
                    self._last_error = self._last_error or "小脑没有生成可用话题"
                    self._stop.wait(2.0)
                    continue
                self._last_topic = topic
                try:
                    if not self.runtime.speak_takeover_question(topic):
                        self._last_error = "小脑话题未能进入语音播报"
                        self._stop.wait(2.0)
                        continue
                    if not self._active or self._stop.is_set():
                        break
                    if self.runtime.publish_takeover_topic(topic) is None:
                        self._last_error = "主脑未连接，接管停止"
                        break
                except Exception as exc:  # noqa: BLE001
                    self._last_error = str(exc)
                    break
                self._topics.append(topic)
                # Wait for the main brain to answer this topic.
                deadline = time.monotonic() + 185.0
                while (
                    self._active
                    and not self._stop.is_set()
                    and self.runtime.awaiting_dsh_reply()
                ):
                    if time.monotonic() > deadline:
                        break
                    self._stop.wait(0.2)
                if not self._active or self._stop.is_set():
                    break
                # Let the main-brain answer finish before the next topic.
                self._wait_quiet()
                self._stop.wait(self._pause_s)
        finally:
            self._active = False
