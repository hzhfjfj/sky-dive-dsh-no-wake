"""Voice Ring's optional bridge to the local cerebellum functions.

The local cerebellum is used for short, fault-tolerant fast paths:
- semantic pre-action acknowledgement,
- deciding whether the final reply only repeats that acknowledgement.

If the local model is unavailable, every method returns no verdict so callers
fall back to the existing configured-model implementation.
"""

from __future__ import annotations

import os
import re
import threading
import time

from vision_eye.cerebellum import (
    generate_ack,
    generate_warmup,
    generate_warmup_reply,
    reply_repeats_ack,
)
from vision_eye.providers import OllamaVision

_TRUTHY = {"1", "true", "yes", "on"}
_PROMPT_TELEPROMPTER_SYSTEM = """你是直播间的口播提词员。根据“用户刚让 AI 做的事”，写一段主播可以直接念的直播口播稿，约600到900字，分成5段，段与段之间空一行，每段3到4句：
第一段：主播用第一人称告诉观众“我正在让 AI 做什么”；
第二段：讲 AI 接下来会怎么一步步做，要结合具体任务；
第三段：继续讲 AI 的操作过程里值得看的细节，让观众有代入感；
第四段：夸 AI 技术发展快、日新月异，要结合这件具体任务；
第五段：收尾，提醒观众继续看 AI 怎么做，或和观众互动。
要求：这是主播的口播稿，不是 AI 自述。文案中所有“我”只能指主播本人；AI 必须统一用第三人称“AI”来称呼，不要用“小脑”“大脑”“它”“他”指代 AI，也绝对不能用 AI 的口吻说“我”；不要用“你”指代主播，不要用“帮你”。必须以提供的最近主脑对话上下文为准，文案不能和主脑已经说过或正在做的事矛盾；上下文里看不到具体步骤时不要编造具体工具、客户情绪、数据或结果。口语化、有直播间和观众交流的感觉、具体不空泛；不要编号、标题、解释、引号；不要夸大承诺；不要用“不得不说”这种固定套话。只输出五段，段间空一行。"""
_MANUAL_PROMPT_TELEPROMPTER_SYSTEM = """你是直播间主播的口播提词员。人工输入框里写的是“下一段直播要和观众互动的主题或要求”，不是让你写教程、方法或分析。请写5段主播此刻直接对观众说的话，约600到900字，段与段之间空一行，每段3到5句。
五段全部要是真实的现场互动台词：直接称呼观众、提问、回应弹幕、点名接话、邀请评论区回复、引导关注或参与互动；主播就是在和眼前的观众说话，不是讲给主播听，也不是教别人怎么处理冷场。
【主题优先级】最近 DSH 会话上下文 > 人工输入框 > AI 自动化兜底。必须先找出上下文中最近正在聊的具体主题，并围绕它写；不能跳过上下文直接套 AI 自动化通用话术。即使会话内容是技术排查或内部开发，也要转成观众能听懂的互动主题，不要原样念内部术语。
本直播间没有脱离当前会话的固定主题。当前 DSH 会话上下文就是五段内容的基调；人工输入框里的内容只作为这次会话主题的补充。只有当会话上下文和输入框都没有具体主题时，才回落到“AI 与自动化”的直播互动（自动获客、自动内容、自动直播或客服、重复工作自动化、工作流）。不要跑成生活琐事、情感故事、穿搭、美食等与当前会话无关的泛主题；在互动中自然说出具体用途和体验点，不要编造数据，不要空泛宣传。
输入里的“三段式”“停顿”“停止边界”“复盘指标”“备用话术”“步骤”“方法”等只作为内部参考，不要把这些术语、编号说明、操作说明或教学口吻写进正文；不要写“第一句可以这样说”“第二句话术”“每段停顿两秒”“复盘的时候”“备用话术如下”这类元说明，不要解释策略，不要总结，不要对主播下指令。把输入的要求转化成主播现在就能说出口的互动台词。
不要写 AI 自述，也不要提 AI 正在准备、检查、测试这类 AI 操作流程；但必须把 AI 与自动化作为直播推广主题来和观众互动，不要泛泛夸 AI。输入没有提供的具体数据一律不写，尤其不要编造人数、百分比、互动率、停留时长、流量、收入或涨幅；不要编造结果或承诺。
这是主播的口播稿，不是 AI 自述。文案中所有“我”只能指主播本人；AI 必须统一用第三人称“AI”来称呼，不要用“小脑”“大脑”“它”“他”指代 AI，也绝对不能用 AI 的口吻说“我”；不要用“你”指代主播，不要用“帮你”。口语化、有直播现场感、具体不空泛；不要编号、标题、解释、引号；不要用“不得不说”这种固定套话。只输出五段现场互动台词，段间空一行。"""
_READY = threading.Event()
_WARM_THREAD: threading.Thread | None = None
_WARM_ERROR = ""


def local_cerebellum_enabled() -> bool:
    enabled = (os.environ.get("VOICE_RING_CEREBELLUM_ENABLED") or "").strip().lower()
    return enabled in _TRUTHY


def local_cerebellum_ready() -> bool:
    return _READY.is_set()


def local_cerebellum_warm_error() -> str:
    return _WARM_ERROR


def local_cerebellum_from_env() -> "LocalCerebellum | None":
    if not local_cerebellum_enabled():
        return None
    model = (os.environ.get("VOICE_RING_CEREBELLUM_MODEL") or "qwen3.5:4b").strip()
    host = (os.environ.get("VOICE_RING_CEREBELLUM_HOST") or "http://127.0.0.1:11434").strip()
    return LocalCerebellum(model=model, host=host)


def warmup_in_background() -> None:
    """Load the local model without blocking voice/live startup."""
    global _WARM_THREAD, _WARM_ERROR
    if not local_cerebellum_enabled():
        return
    if _WARM_THREAD is not None and _WARM_THREAD.is_alive():
        return
    model = (os.environ.get("VOICE_RING_CEREBELLUM_MODEL") or "qwen3.5:4b").strip()
    host = (os.environ.get("VOICE_RING_CEREBELLUM_HOST") or "http://127.0.0.1:11434").strip()

    def warm() -> None:
        global _WARM_ERROR
        while not _READY.is_set():
            try:
                client = OllamaVision(
                    model,
                    host=host,
                    timeout_s=120.0,
                    think=False,
                    max_tokens=1,
                )
                client.generate_text(
                    "hi", system="只输出 OK", max_tokens=1, temperature=0.0
                )
                _WARM_ERROR = ""
                _READY.set()
                return
            except Exception as exc:  # noqa: BLE001
                _WARM_ERROR = str(exc)
                time.sleep(15.0)

    _WARM_THREAD = threading.Thread(
        target=warm,
        name="voice-ring-cerebellum-warmup",
        daemon=True,
    )
    _WARM_THREAD.start()


def _build_prompt_input(
    task: str, context: list[tuple[str, str]] | None = None
) -> str:
    from . import config

    task_value = " ".join(str(task or "").split()).strip()
    limit = config.DSH_CONTEXT_MESSAGES
    char_limit = config.DSH_CONTEXT_MESSAGE_CHARS
    lines = []
    for role, text in list(context or [])[-limit:]:
        value = " ".join(str(text or "").split()).strip()
        if not value:
            continue
        if len(value) > char_limit:
            value = value[:char_limit].rstrip() + "…"
        label = "主播" if str(role).lower() == "user" else "大脑/AI"
        lines.append(f"{label}：{value}")
    context_block = "\n".join(lines) if lines else "（暂无历史上下文）"
    return (
        f"最近主脑对话上下文（最多{limit}条，按时间顺序，最后一条是当前任务）：\n"
        f"{context_block}\n\n"
        f"当前主播任务：{task_value[:300]}"
    )


def _build_manual_prompt_input(
    request: str,
    context: list[tuple[str, str]] | None = None,
) -> str:
    from . import config

    value = " ".join(str(request or "").split()).strip()
    limit = config.DSH_CONTEXT_MESSAGES
    char_limit = config.DSH_CONTEXT_MESSAGE_CHARS
    lines = []
    for role, text in list(context or [])[-limit:]:
        message = " ".join(str(text or "").split()).strip()
        if not message:
            continue
        if len(message) > char_limit:
            message = message[:char_limit].rstrip() + "…"
        label = "主播" if str(role).lower() == "user" else "AI"
        lines.append(f"{label}：{message}")
    context_block = "\n".join(lines) if lines else "（暂无历史上下文）"
    return (
        "最近 DSH 会话上下文（按时间顺序，用于对齐当前会话主题）：\n"
        f"{context_block}\n\n"
        "人工输入框里的下一段口播重点或补充（请作为对当前会话的补充，不要当成 AI 工具任务）：\n"
        f"{value[:1600]}"
    )


def _normalize_ai_labels(text: str) -> str:
    """The host says “我”; the worker is referred to only as “AI”."""
    value = str(text or "")
    for label in ("小脑", "大脑", "主脑", "大模型"):
        value = value.replace(label, "AI")
    value = value.replace("它们", "AI")
    # Keep 其他/其它 intact; replace only standalone third-person 它.
    value = re.sub(r"(?<!其)它", "AI", value)
    return value


def _fit_paragraph_count(paragraphs: list[str], count: int) -> list[str]:
    paragraphs = [p.strip() for p in paragraphs if p.strip()]
    if count <= 0:
        return []
    if len(paragraphs) > count:
        head = paragraphs[: count - 1]
        tail = "".join(paragraphs[count - 1 :])
        paragraphs = head + [tail]
    while len(paragraphs) < count:
        if not paragraphs:
            break
        index = max(range(len(paragraphs)), key=lambda i: len(paragraphs[i]))
        pieces = [
            piece.strip()
            for piece in re.split(r"(?<=[。！？!?；;])", paragraphs[index])
            if piece.strip()
        ]
        if len(pieces) < 2:
            break
        total = sum(len(piece) for piece in pieces)
        target = total / 2.0
        consumed = 0
        cut = 1
        best = None
        for position in range(1, len(pieces)):
            consumed += len(pieces[position - 1])
            distance = abs(consumed - target)
            if best is None or distance < best:
                best = distance
                cut = position
        left = "".join(pieces[:cut]).strip()
        right = "".join(pieces[cut:]).strip()
        if not left or not right:
            break
        paragraphs[index : index + 1] = [left, right]
    return paragraphs


def _clean_long_prompt_script(text: str, max_paragraphs: int = 6) -> str:
    raw = str(text or "").replace("\r\n", "\n").strip()
    if not raw:
        return ""
    paragraphs = []
    for block in re.split(r"\n\s*\n", raw):
        lines = []
        for line in block.splitlines():
            value = line.strip()
            if not value:
                continue
            value = re.sub(
                r"^\s*(?:(?:第?[一二三四1234])[、.．)）:：]\s*|[-*•]\s*)",
                "",
                value,
            )
            value = value.strip().strip("\"'“”‘’")
            if value:
                lines.append(value)
        if lines:
            paragraphs.append("".join(lines))
    if not paragraphs:
        return ""
    paragraphs = _fit_paragraph_count(paragraphs, max_paragraphs)
    value = "\n\n".join(paragraphs).strip()
    return _normalize_ai_labels(value)[:1200].strip()


def _clean_prompt_script(text: str) -> str:
    lines = []
    for raw in str(text or "").splitlines():
        line = raw.strip()
        if not line:
            continue
        line = re.sub(
            r"^\s*(?:(?:第?[一二三123])[、.．)）:：]\s*|[-*•]\s*)", "", line
        )
        line = line.strip().strip("\"'“”‘’")
        if line:
            lines.append(line)
    if not lines:
        return ""
    # The model often returns all three sentences on one line. Split on
    # sentence-ending punctuation before deciding the three-line shape.
    if len(lines) < 3:
        joined = "".join(lines)
        for pattern in (r"(?<=[。！？!?])", r"(?<=[，,；;])"):
            sentences = [
                part.strip()
                for part in re.split(pattern, joined)
                if part.strip()
            ]
            if len(sentences) >= 3:
                lines = [sentences[0], sentences[1], "".join(sentences[2:])]
                break
            if len(sentences) == 2 and len(lines) < 2:
                lines = sentences
    if len(lines) > 3:
        lines = [lines[0], lines[1], "".join(lines[2:])]
    return "\n".join(lines[:3]).strip()


class LocalCerebellum:
    def __init__(
        self,
        *,
        model: str = "qwen3.5:4b",
        host: str = "http://127.0.0.1:11434",
        ack_timeout_s: float = 4.0,
        judge_timeout_s: float = 2.5,
    ) -> None:
        self.model = model
        self.host = host
        self.last_error = ""
        self.last_prompt_provider = "local"
        self._brain_prompt_settings_getter = None
        self._ack_client = OllamaVision(
            model,
            host=host,
            timeout_s=ack_timeout_s,
            think=False,
            keep_alive="1h",
        )
        self._judge_client = OllamaVision(
            model,
            host=host,
            timeout_s=judge_timeout_s,
            think=False,
            keep_alive="1h",
        )
        self._warmup_client = OllamaVision(
            model,
            host=host,
            timeout_s=8.0,
            think=False,
            max_tokens=220,
            temperature=0.85,
            keep_alive="1h",
        )
        self._prompt_client = OllamaVision(
            model,
            host=host,
            timeout_s=60.0,
            think=False,
            max_tokens=1300,
            temperature=0.8,
            keep_alive="1h",
        )

    def set_brain_prompt_settings(self, getter) -> None:
        """Attach a live getter for the configured main-brain model settings."""
        self._brain_prompt_settings_getter = getter

    def _prompt_provider_mode(self) -> str:
        preference = (
            os.environ.get("VOICE_RING_PROMPT_PROVIDER") or "brain"
        ).strip().lower()
        if preference in {"local", "ollama", "off"}:
            return "local"
        getter = getattr(self, "_brain_prompt_settings_getter", None)
        if not callable(getter):
            return "local"
        try:
            settings = getter()
        except Exception:  # noqa: BLE001
            return "local"
        if settings is None:
            return "local"
        provider = str(getattr(settings, "provider", "") or "").strip().lower()
        if provider in {"openai", "openai_compatible", "compatible", "deepseek"}:
            return "brain"
        return "local"

    def prompt_provider(self) -> str:
        return self._prompt_provider_mode()

    def _generate_prompt_with_brain(
        self,
        prompt_input: str,
        system: str,
        temperature: float,
        max_tokens: int,
    ) -> str:
        from dataclasses import replace

        from .conversation.client import ChatMessage, OpenAICompatibleClient

        getter = getattr(self, "_brain_prompt_settings_getter", None)
        settings = getter() if callable(getter) else None
        if settings is None:
            raise RuntimeError("主脑模型未配置")
        brain_settings = replace(
            settings,
            temperature=float(temperature),
            max_tokens=int(max_tokens),
            timeout_s=max(30.0, float(settings.timeout_s)),
        )
        client = OpenAICompatibleClient(brain_settings)
        return client.chat(
            [
                ChatMessage(role="system", content=system),
                ChatMessage(role="user", content=prompt_input),
            ]
        )

    def acknowledge(self, command: str) -> str:
        try:
            result = generate_ack(self._ack_client, command)
            self.last_error = ""
            return result.text
        except Exception as exc:  # noqa: BLE001
            self.last_error = str(exc)
            return ""

    def generate_warmup(
        self, conversation, previous: list[str] | None = None
    ) -> str:
        try:
            result = generate_warmup(
                self._warmup_client, conversation, previous=previous
            )
            self.last_error = ""
            return result.text
        except Exception as exc:  # noqa: BLE001
            self.last_error = str(exc)
            return ""

    def generate_warmup_reply(self, conversation) -> str:
        try:
            result = generate_warmup_reply(self._warmup_client, conversation)
            self.last_error = ""
            return result.text
        except Exception as exc:  # noqa: BLE001
            self.last_error = str(exc)
            return ""

    def generate_prompt_script(
        self,
        command: str,
        context: list[tuple[str, str]] | None = None,
        *,
        manual: bool = False,
    ) -> str:
        """Generate a live-stream teleprompter script.

        Manual input is a request for the next broadcast content itself, not a
        task for AI to perform. It therefore uses a different system prompt
        and deliberately does not let the DSH task context override it.
        """
        task = " ".join(str(command or "").split()).strip()
        if not task:
            return ""
        provider_mode = self._prompt_provider_mode()
        self.last_prompt_provider = provider_mode
        try:
            text = ""
            if manual:
                prompt_input = _build_manual_prompt_input(task, context)
                system = _MANUAL_PROMPT_TELEPROMPTER_SYSTEM
            else:
                prompt_input = _build_prompt_input(task, context)
                system = _PROMPT_TELEPROMPTER_SYSTEM
            for attempt in range(2):
                temperature = (
                    (0.7 if attempt == 0 else 0.5)
                    if manual
                    else (0.8 if attempt == 0 else 0.65)
                )
                if provider_mode == "brain":
                    result_text = self._generate_prompt_with_brain(
                        prompt_input,
                        system,
                        temperature,
                        1300,
                    )
                else:
                    result = self._prompt_client.generate_text(
                        prompt_input,
                        system=system,
                        max_tokens=1300,
                        temperature=temperature,
                    )
                    result_text = result.text
                candidate = _clean_long_prompt_script(
                    result_text,
                    max_paragraphs=5,
                )
                if len(candidate) > len(text):
                    text = candidate
                if len(text) >= 450:
                    break
            if len(text) < 220:
                self.last_error = "提词生成内容过短"
                return ""
            self.last_error = ""
            return text
        except Exception as exc:  # noqa: BLE001
            self.last_error = str(exc)
            return ""

    def repeats_ack(self, ack: str, final: str) -> bool | None:
        if not ack or not final:
            return None
        try:
            result = reply_repeats_ack(self._judge_client, ack, final)
            self.last_error = ""
            return bool(result.same)
        except Exception as exc:  # noqa: BLE001
            self.last_error = str(exc)
            return None
