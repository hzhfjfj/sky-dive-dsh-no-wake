"""Floating live-stream teleprompter overlay.

The overlay is a borderless, always-on-top Tk window. It is not sent to TTS;
it is a visual prompt for the host to read to viewers. Opening it pauses
microphone listening, and closing it resumes listening automatically.
"""

from __future__ import annotations

import json
import queue
import re
import threading
from pathlib import Path
from typing import Callable

from .config import default_data_dir


DEFAULT_FONT_SIZE = 24
DEFAULT_SCROLL_SPEED = 6
MIN_FONT_SIZE = 14
MAX_FONT_SIZE = 96
MIN_SCROLL_SPEED = 0
MAX_SCROLL_SPEED = 120
SETTINGS_FILENAME = "prompt_overlay.json"


def _clamp(value: object, minimum: int, maximum: int, default: int) -> int:
    try:
        number = int(value)
    except (TypeError, ValueError):
        return default
    return max(minimum, min(maximum, number))


def load_overlay_settings(path: Path | None = None) -> tuple[int, int]:
    target = Path(path) if path is not None else default_data_dir() / SETTINGS_FILENAME
    font_size = DEFAULT_FONT_SIZE
    scroll_speed = DEFAULT_SCROLL_SPEED
    try:
        data = json.loads(target.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return font_size, scroll_speed
    if not isinstance(data, dict):
        return font_size, scroll_speed
    font_size = _clamp(
        data.get("font_size"), MIN_FONT_SIZE, MAX_FONT_SIZE, DEFAULT_FONT_SIZE
    )
    scroll_speed = _clamp(
        data.get("scroll_speed"),
        MIN_SCROLL_SPEED,
        MAX_SCROLL_SPEED,
        DEFAULT_SCROLL_SPEED,
    )
    return font_size, scroll_speed


def _load_settings_dict(path: Path) -> dict:
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return {}
    return data if isinstance(data, dict) else {}


def _save_settings_dict(path: Path, data: dict) -> None:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(
        json.dumps(data, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def save_overlay_settings(
    path: Path, font_size: int, scroll_speed: int
) -> None:
    target = Path(path)
    data = _load_settings_dict(target)
    data["font_size"] = _clamp(
        font_size, MIN_FONT_SIZE, MAX_FONT_SIZE, DEFAULT_FONT_SIZE
    )
    data["scroll_speed"] = _clamp(
        scroll_speed,
        MIN_SCROLL_SPEED,
        MAX_SCROLL_SPEED,
        DEFAULT_SCROLL_SPEED,
    )
    _save_settings_dict(target, data)


def load_overlay_position(path: Path | None = None) -> tuple[int, int] | None:
    target = Path(path) if path is not None else default_data_dir() / SETTINGS_FILENAME
    data = _load_settings_dict(target)
    x = data.get("x")
    y = data.get("y")
    if x is None or y is None:
        return None
    try:
        return int(x), int(y)
    except (TypeError, ValueError):
        return None


def save_overlay_position(path: Path, x: int, y: int) -> None:
    target = Path(path)
    data = _load_settings_dict(target)
    data["x"] = int(x)
    data["y"] = int(y)
    _save_settings_dict(target, data)


def load_overlay_speak_enabled(path: Path | None = None) -> bool:
    target = Path(path) if path is not None else default_data_dir() / SETTINGS_FILENAME
    data = _load_settings_dict(target)
    value = data.get("speak_enabled", False)
    if isinstance(value, str):
        return value.strip().lower() in {"1", "true", "yes", "on"}
    return bool(value)


def save_overlay_speak_enabled(path: Path, enabled: bool) -> None:
    target = Path(path)
    data = _load_settings_dict(target)
    data["speak_enabled"] = bool(enabled)
    _save_settings_dict(target, data)


def load_overlay_enabled(path: Path | None = None) -> bool:
    target = Path(path) if path is not None else default_data_dir() / SETTINGS_FILENAME
    data = _load_settings_dict(target)
    value = data.get("enabled", True)
    if isinstance(value, str):
        return value.strip().lower() in {"1", "true", "yes", "on"}
    return bool(value)


def save_overlay_enabled(path: Path, enabled: bool) -> None:
    target = Path(path)
    data = _load_settings_dict(target)
    data["enabled"] = bool(enabled)
    _save_settings_dict(target, data)


def load_overlay_manual_input(path: Path | None = None) -> str:
    target = Path(path) if path is not None else default_data_dir() / SETTINGS_FILENAME
    data = _load_settings_dict(target)
    return str(data.get("manual_input", "") or "")


def save_overlay_manual_input(path: Path, text: str) -> None:
    target = Path(path)
    data = _load_settings_dict(target)
    data["manual_input"] = str(text or "")
    _save_settings_dict(target, data)


_PUNCTUATION_RE = re.compile(
    r"([，。；：！？、,.;:!?…])([”’」』）》】]*)"
)


def break_at_punctuation(text: str) -> str:
    """Put each clause on its own display line after punctuation."""
    value = _PUNCTUATION_RE.sub(r"\1\2\n", str(text or ""))
    return "\n".join(line.strip() for line in value.splitlines() if line.strip())


class PromptOverlay:
    """A borderless, scrollable, adjustable live-stream teleprompter."""

    def __init__(
        self,
        *,
        on_error: Callable[[str], None] | None = None,
        on_hide: Callable[[], None] | None = None,
        on_speak: Callable[[str], None] | None = None,
        on_stop_speak: Callable[[], None] | None = None,
        on_rewrite: Callable[[str], None] | None = None,
        on_prefetch: Callable[[str], None] | None = None,
        position: tuple[int, int] | None = None,
        settings_path: Path | None = None,
    ) -> None:
        self._on_error = on_error
        self._on_hide = on_hide
        self._on_speak = on_speak
        self._on_stop_speak = on_stop_speak
        self._on_rewrite = on_rewrite
        self._on_prefetch = on_prefetch
        self._position = position
        self._current_prompt: str | None = None
        self._current_task: str | None = None
        self._visible = False
        self._settings_path = (
            Path(settings_path)
            if settings_path is not None
            else default_data_dir() / SETTINGS_FILENAME
        )
        self._font_size, self._scroll_speed = load_overlay_settings(
            self._settings_path
        )
        self._saved_position = load_overlay_position(self._settings_path)
        self._speak_enabled = load_overlay_speak_enabled(self._settings_path)
        self._manual_input = load_overlay_manual_input(self._settings_path)
        self._commands: queue.Queue = queue.Queue()
        self._thread = threading.Thread(
            target=self._run, name="voice-ring-prompt-overlay", daemon=True
        )
        self._thread.start()

    def show_text(self, task: str, text: str) -> None:
        """Show only the model-generated script (there is no fallback text)."""
        value = (text or "").strip()
        if not value:
            return
        self._current_task = task
        self._current_prompt = value
        self._visible = True
        self._commands.put(("show", value))

    def update(self, task: str, text: str) -> None:
        """Replace the visible prompt with the model-generated script."""
        if not self._visible or task != self._current_task or not text.strip():
            return
        self._current_prompt = text
        self._commands.put(("update", text))

    def set_speech_progress(self, progress: float) -> None:
        """Advance the visible prompt according to actual speech playback."""
        if not self._visible:
            return
        self._commands.put(("speech_progress", float(progress)))

    def hide(self) -> None:
        self._visible = False
        self._current_task = None
        self._current_prompt = None
        self._commands.put(("hide", None))

    def close(self) -> None:
        self._visible = False
        self._current_task = None
        self._current_prompt = None
        self._commands.put(("close", None))

    @property
    def visible(self) -> bool:
        return self._visible

    @property
    def manual_input(self) -> str:
        return self._manual_input

    @property
    def speaking(self) -> bool:
        return bool(getattr(self, "_speak_enabled", False))

    def _report(self, message: str) -> None:
        if self._on_error is not None:
            try:
                self._on_error(message)
            except Exception:  # noqa: BLE001
                pass

    def _run(self) -> None:
        try:
            import tkinter as tk
            import tkinter.font as tkfont
        except Exception as exc:  # noqa: BLE001
            self._report(f"直播提词浮窗不可用：{exc}")
            return
        try:
            root = tk.Tk()
            root.withdraw()
            window = tk.Toplevel(root)
            window.withdraw()
            window.overrideredirect(True)
            window.configure(bg="#0d1117")
            window.wm_attributes("-topmost", False)
            try:
                window.wm_attributes("-toolwindow", True)
            except Exception:  # noqa: BLE001
                pass
            width = 1000
            height = min(920, max(460, window.winfo_screenheight() - 80))
            if self._position is not None:
                x, y = self._position
            elif self._saved_position is not None:
                screen_width = window.winfo_screenwidth()
                screen_height = window.winfo_screenheight()
                x = max(0, min(max(0, screen_width - width), self._saved_position[0]))
                y = max(0, min(max(0, screen_height - height), self._saved_position[1]))
            else:
                x = max(0, (window.winfo_screenwidth() - width) // 2)
                y = 40
            window.geometry(f"{width}x{height}+{x}+{y}")

            frame = tk.Frame(
                window,
                bg="#0d1117",
                highlightbackground="#4dd0e1",
                highlightthickness=2,
            )
            frame.pack(fill="both", expand=True)

            topbar = tk.Frame(frame, bg="#0d1117")
            topbar.pack(fill="x", padx=16, pady=(10, 2))
            title = tk.Label(
                topbar,
                text="直播提词",
                bg="#0d1117",
                fg="#4dd0e1",
                font=("Microsoft YaHei UI", 14, "bold"),
                anchor="w",
            )
            title.pack(side="left")

            manual_var = tk.StringVar(value=self._manual_input)
            input_bar = tk.Frame(frame, bg="#0d1117")
            input_bar.pack(side="bottom", fill="x", padx=16, pady=(0, 8))
            tk.Label(
                input_bar,
                text="人工换稿",
                bg="#0d1117",
                fg="#9aa4b2",
                font=("Microsoft YaHei UI", 11),
            ).pack(side="left", padx=(0, 7))
            manual_entry = tk.Entry(
                input_bar,
                textvariable=manual_var,
                width=1,
                bg="#1b2733",
                fg="#cfe8f3",
                insertbackground="#cfe8f3",
                relief="flat",
                font=("Microsoft YaHei UI", 12),
            )
            manual_entry.pack(side="left", fill="x", expand=True, ipady=4)
            rewrite_btn = tk.Label(
                input_bar,
                text="重新生成",
                bg="#1b2733",
                fg="#cfe8f3",
                font=("Microsoft YaHei UI", 12),
                padx=9,
                pady=4,
                cursor="hand2",
            )
            rewrite_btn.pack(side="left", padx=(6, 0))
            rewrite_btn.bind(
                "<Button-1>", lambda _event: submit_manual_rewrite()
            )
            manual_entry.bind(
                "<Return>", lambda _event: submit_manual_rewrite()
            )
            manual_entry.bind(
                "<KP_Enter>", lambda _event: submit_manual_rewrite()
            )
            manual_entry.bind(
                "<FocusOut>", lambda _event: save_manual_now()
            )

            body_frame = tk.Frame(frame, bg="#0d1117")
            body_frame.pack(fill="both", expand=True, padx=8, pady=(2, 8))
            text_widget = tk.Text(
                body_frame,
                bg="#0d1117",
                fg="#ffffff",
                insertbackground="#cfe8f3",
                relief="flat",
                borderwidth=0,
                highlightthickness=0,
                wrap="none",
                font=("Microsoft YaHei UI", self._font_size),
                padx=24,
                pady=0,
                cursor="arrow",
                takefocus=False,
                state="disabled",
            )
            scrollbar = tk.Scrollbar(
                body_frame,
                orient="vertical",
                command=lambda *args: scrollbar_command(*args),
            )
            text_widget.configure(yscrollcommand=scrollbar.set)
            scrollbar.pack(side="right", fill="y")
            text_widget.pack(side="left", fill="both", expand=True)
            self._text_widget = text_widget

            paragraph_ys: list[int] = []
            paragraph_heights: list[int] = []
            paragraph_chars: list[int] = []
            paragraph_label_text = {"value": ""}
            current_content = {"value": ""}
            current_scroll = {"top": 0.0}
            scroll_metrics = {
                "line_height": 1.0,
                "end_top": 0.0,
                "total_height": 1.0,
            }

            def split_paragraphs(text: str) -> list[str]:
                raw = str(text or "").strip()
                if not raw:
                    return []
                if "\n\n" in raw:
                    parts = re.split(r"\n\s*\n", raw)
                else:
                    parts = raw.splitlines()
                return [part.strip() for part in parts if part.strip()]

            def current_paragraph_index() -> int:
                if not paragraph_ys:
                    return 0
                top = float(current_scroll["top"])
                index = 0
                for position, y in enumerate(paragraph_ys):
                    if y <= top + 8:
                        index = position
                    else:
                        break
                return index

            def update_paragraph_label() -> None:
                if not paragraph_ys:
                    value = "段 -/-"
                else:
                    value = (
                        f"段 {current_paragraph_index() + 1}/"
                        f"{len(paragraph_ys)}"
                    )
                if value == paragraph_label_text["value"]:
                    return
                paragraph_label_text["value"] = value
                para_label.configure(text=value)

            def sync_current_scroll() -> None:
                try:
                    line_number = int(text_widget.index("@0,0").split(".")[0])
                    current_scroll["top"] = max(
                        0.0,
                        (line_number - 1)
                        * float(scroll_metrics["line_height"]),
                    )
                except Exception:  # noqa: BLE001
                    pass

            def scrollbar_command(*args) -> None:
                text_widget.yview(*args)
                sync_current_scroll()

            def draw_text(text: str, reset_scroll: bool = True) -> None:
                paragraph_ys.clear()
                paragraph_heights.clear()
                paragraph_chars.clear()
                current_content["value"] = str(text or "")
                parts = split_paragraphs(text)
                try:
                    font = tkfont.Font(
                        root=root,
                        family="Microsoft YaHei UI",
                        size=self._font_size,
                    )
                    line_height = max(1, int(font.metrics("linespace")))
                except Exception:  # noqa: BLE001
                    font = ("Microsoft YaHei UI", self._font_size)
                    line_height = max(1, int(self._font_size * 1.5))
                scroll_metrics["line_height"] = float(line_height)
                text_width = width - 140
                lines: list[str] = ["", ""]
                y = line_height * 2
                for index, part in enumerate(parts):
                    paragraph_lines: list[str] = []
                    for raw_line in break_at_punctuation(part).splitlines():
                        line = raw_line.strip()
                        if not line:
                            continue
                        current = ""
                        for ch in line:
                            trial = current + ch
                            if (
                                current
                                and font.measure(trial) > text_width
                            ):
                                paragraph_lines.append(current)
                                current = ch
                            else:
                                current = trial
                        if current:
                            paragraph_lines.append(current)
                    paragraph_ys.append(y)
                    paragraph_heights.append(
                        max(1, len(paragraph_lines)) * line_height
                    )
                    paragraph_chars.append(
                        sum(1 for ch in part if not ch.isspace())
                    )
                    lines.extend(paragraph_lines)
                    y += max(1, len(paragraph_lines)) * line_height
                    if index < len(parts) - 1:
                        lines.append("")
                        y += line_height
                if paragraph_ys and paragraph_heights:
                    scroll_metrics["end_top"] = float(
                        max(
                            0,
                            paragraph_ys[-1]
                            + paragraph_heights[-1]
                            - line_height,
                        )
                    )
                else:
                    scroll_metrics["end_top"] = 0.0
                tail_lines = max(
                    1,
                    (int(height) + line_height - 1) // line_height + 2,
                )
                lines.extend([""] * tail_lines)
                content = "\n".join(lines)
                text_widget.configure(state="normal")
                text_widget.configure(font=font, wrap="none")
                text_widget.delete("1.0", "end")
                text_widget.insert("1.0", content)
                text_widget.configure(state="disabled")
                scroll_metrics["total_height"] = float(
                    max(len(lines) * line_height, 1)
                )
                if reset_scroll:
                    text_widget.yview_moveto(0.0)
                    current_scroll["top"] = 0.0
                update_paragraph_label()

            def apply_speech_progress(progress: float) -> None:
                if not paragraph_ys or not paragraph_heights:
                    return
                if progress <= 0.0:
                    speech_target["value"] = 0.0
                    return
                total_chars = sum(paragraph_chars)
                if total_chars <= 0:
                    return
                target = max(0.0, min(1.0, float(progress))) * total_chars
                consumed = 0
                index = 0
                for position, count in enumerate(paragraph_chars):
                    if (
                        target <= consumed + count
                        or position == len(paragraph_chars) - 1
                    ):
                        index = position
                        break
                    consumed += count
                count = max(1, paragraph_chars[index])
                fraction = max(0.0, min(1.0, (target - consumed) / count))
                y = paragraph_ys[index] + fraction * paragraph_heights[index]
                speech_target["value"] = max(
                    0.0,
                    min(
                        float(scroll_metrics["end_top"]),
                        y - float(scroll_metrics["line_height"]),
                    ),
                )

            def control(text: str, command: Callable[[], None]):
                label = tk.Label(
                    topbar,
                    text=text,
                    bg="#1b2733",
                    fg="#cfe8f3",
                    font=("Microsoft YaHei UI", 12),
                    padx=9,
                    pady=4,
                    cursor="hand2",
                )
                label.pack(side="right", padx=(5, 0), pady=4)
                label.bind("<Button-1>", lambda _event, fn=command: fn())
                return label

            close = control("×", lambda: hide_window())
            pause_btn = control("暂停", lambda: toggle_pause())
            control("快", lambda: adjust_speed(2))
            control("慢", lambda: adjust_speed(-2))
            control("A+", lambda: adjust_font(2))
            control("A-", lambda: adjust_font(-2))
            speed_label = tk.Label(
                topbar,
                text=f"速度 {self._scroll_speed}",
                bg="#0d1117",
                fg="#9aa4b2",
                font=("Microsoft YaHei UI", 11),
            )
            speed_label.pack(side="right", padx=(7, 0))
            para_label = tk.Label(
                topbar,
                text="段 -/-",
                bg="#0d1117",
                fg="#9aa4b2",
                font=("Microsoft YaHei UI", 11),
            )
            para_label.pack(side="right", padx=(7, 0))
            control("上段", lambda: jump_paragraph(-1))
            control("下段", lambda: jump_paragraph(1))
            control("左移", lambda: move_window(-120))
            control("右移", lambda: move_window(120))
            speak_btn = control(
                "插件读:开" if self._speak_enabled else "插件读:关",
                lambda: toggle_speaking(),
            )
            if self._speak_enabled:
                speak_btn.configure(bg="#b45309")

            drag = {"x": 0, "y": 0}

            def start_drag(event) -> None:
                drag["x"] = event.x_root - window.winfo_x()
                drag["y"] = event.y_root - window.winfo_y()

            def on_drag(event) -> None:
                window.geometry(f"+{event.x_root - drag['x']}+{event.y_root - drag['y']}")

            def end_drag(_event=None) -> None:
                try:
                    save_overlay_position(
                        self._settings_path,
                        window.winfo_x(),
                        window.winfo_y(),
                    )
                except Exception:  # noqa: BLE001
                    pass

            def move_window(delta: int) -> None:
                max_x = max(0, window.winfo_screenwidth() - window.winfo_width())
                x = max(0, min(max_x, window.winfo_x() + delta))
                window.geometry(f"+{x}+{window.winfo_y()}")
                try:
                    save_overlay_position(
                        self._settings_path, x, window.winfo_y()
                    )
                except Exception:  # noqa: BLE001
                    pass

            for widget in (topbar, title):
                widget.bind("<ButtonPress-1>", start_drag)
                widget.bind("<B1-Motion>", on_drag)
                widget.bind("<ButtonRelease-1>", end_drag)

            paused = {"value": False}
            speaking = {"value": bool(self._speak_enabled)}
            speech_sync = {"value": bool(self._speak_enabled)}
            speech_target = {"value": 0.0}
            scroll_accum = {"value": 0.0}
            root_closed = {"value": False}

            font_var = tk.StringVar(value=str(self._font_size))

            def apply_font_size(value: object) -> None:
                try:
                    number = int(str(value).strip())
                except (TypeError, ValueError):
                    number = self._font_size
                new_value = max(
                    MIN_FONT_SIZE,
                    min(MAX_FONT_SIZE, number),
                )
                font_var.set(str(new_value))
                if new_value == self._font_size:
                    return
                first = float(current_scroll["top"])
                self._font_size = new_value
                draw_text(current_content["value"], reset_scroll=False)
                target = min(first, float(scroll_metrics["end_top"]))
                text_widget.yview_moveto(0.0)
                if target > 0:
                    text_widget.yview_scroll(int(round(target)), "pixels")
                current_scroll["top"] = max(0.0, target)
                update_paragraph_label()
                save_overlay_settings(
                    self._settings_path, self._font_size, self._scroll_speed
                )

            def adjust_font(delta: int) -> None:
                apply_font_size(self._font_size + delta)

            def commit_font(_event=None) -> str:
                apply_font_size(font_var.get())
                return "break"

            font_entry = tk.Entry(
                topbar,
                textvariable=font_var,
                width=4,
                justify="center",
                bg="#1b2733",
                fg="#cfe8f3",
                insertbackground="#cfe8f3",
                relief="flat",
                font=("Microsoft YaHei UI", 12),
            )
            font_entry.pack(side="right", padx=(3, 0), pady=4)
            font_entry.bind("<Return>", commit_font)
            font_entry.bind("<KP_Enter>", commit_font)
            font_entry.bind("<FocusOut>", commit_font)
            font_label = tk.Label(
                topbar,
                text="字号",
                bg="#0d1117",
                fg="#9aa4b2",
                font=("Microsoft YaHei UI", 11),
            )
            font_label.pack(side="right", padx=(7, 0))

            def adjust_speed(delta: int) -> None:
                self._scroll_speed = max(
                    MIN_SCROLL_SPEED,
                    min(MAX_SCROLL_SPEED, self._scroll_speed + delta),
                )
                speed_label.configure(text=f"速度 {self._scroll_speed}")
                save_overlay_settings(
                    self._settings_path, self._font_size, self._scroll_speed
                )

            def toggle_pause() -> None:
                paused["value"] = not paused["value"]
                pause_btn.configure(text="继续" if paused["value"] else "暂停")

            def stop_speaking_audio() -> None:
                if self._on_stop_speak is not None:
                    try:
                        self._on_stop_speak()
                    except Exception as exc:  # noqa: BLE001
                        self._report(f"停止提词朗读失败：{exc}")

            def set_speaking(value: bool) -> None:
                speaking["value"] = bool(value)
                speech_sync["value"] = speaking["value"]
                if speaking["value"]:
                    speech_target["value"] = 0.0
                self._speak_enabled = speaking["value"]
                speak_btn.configure(
                    text="插件读:开" if speaking["value"] else "插件读:关",
                    bg="#b45309" if speaking["value"] else "#1b2733",
                )
                try:
                    save_overlay_speak_enabled(
                        self._settings_path, self._speak_enabled
                    )
                except Exception:  # noqa: BLE001
                    pass
                if speaking["value"]:
                    text = current_content["value"].strip()
                    if text and self._on_speak is not None:
                        try:
                            self._on_speak(text)
                        except Exception as exc:  # noqa: BLE001
                            self._report(f"插件朗读提词失败：{exc}")
                else:
                    stop_speaking_audio()

            def toggle_speaking() -> None:
                set_speaking(not speaking["value"])

            def save_manual_now() -> None:
                text = manual_var.get()
                self._manual_input = text
                try:
                    save_overlay_manual_input(self._settings_path, text)
                except Exception:  # noqa: BLE001
                    pass

            input_prefetch_job = {"id": None}

            def cancel_input_prefetch() -> None:
                job = input_prefetch_job["id"]
                input_prefetch_job["id"] = None
                if job is not None:
                    try:
                        window.after_cancel(job)
                    except Exception:  # noqa: BLE001
                        pass

            def run_input_prefetch() -> None:
                input_prefetch_job["id"] = None
                if self._on_prefetch is None:
                    return
                try:
                    self._on_prefetch(manual_var.get().strip())
                except Exception as exc:  # noqa: BLE001
                    self._report(f"下一段提词预生成失败：{exc}")

            def schedule_input_prefetch(*_args) -> None:
                self._manual_input = manual_var.get()
                cancel_input_prefetch()
                input_prefetch_job["id"] = window.after(
                    1200, run_input_prefetch
                )

            def submit_manual_rewrite(_event=None) -> str:
                text = manual_var.get().strip()
                if not text:
                    self._report("人工换稿输入为空")
                    return "break"
                if self._on_rewrite is None:
                    self._report("当前运行时不支持人工换稿")
                    return "break"
                cancel_input_prefetch()
                save_manual_now()
                try:
                    self._on_rewrite(text)
                except Exception as exc:  # noqa: BLE001
                    self._report(f"人工换稿提交失败：{exc}")
                return "break"

            manual_var.trace_add("write", schedule_input_prefetch)

            def jump_paragraph(delta: int) -> None:
                if not paragraph_ys:
                    return
                target = max(
                    0,
                    min(
                        len(paragraph_ys) - 1,
                        current_paragraph_index() + delta,
                    ),
                )
                target_y = float(paragraph_ys[target])
                delta_px = target_y - float(current_scroll["top"])
                if abs(delta_px) >= 1:
                    text_widget.yview_scroll(int(round(delta_px)), "pixels")
                current_scroll["top"] = target_y
                update_paragraph_label()

            def hide_window(*_args) -> None:
                was_visible = self._visible
                cancel_input_prefetch()
                save_manual_now()
                if speaking["value"]:
                    stop_speaking_audio()
                if was_visible:
                    try:
                        save_overlay_position(
                            self._settings_path,
                            window.winfo_x(),
                            window.winfo_y(),
                        )
                    except Exception:  # noqa: BLE001
                        pass
                self._visible = False
                self._current_task = None
                self._current_prompt = None
                window.withdraw()
                if was_visible and self._on_hide is not None:
                    try:
                        self._on_hide()
                    except Exception:  # noqa: BLE001
                        pass

            close.bind("<Button-1>", lambda _event: hide_window())

            def on_wheel(event) -> None:
                text_widget.yview_scroll(
                    -90 if event.delta > 0 else 90,
                    "pixels",
                )
                sync_current_scroll()

            text_widget.bind("<MouseWheel>", on_wheel)

            frame_ms = 80
            def scroll_tick() -> None:
                if root_closed["value"]:
                    return
                try:
                    end_top = float(scroll_metrics["end_top"])
                    if self._visible and speech_sync["value"]:
                        target = max(
                            0.0,
                            min(end_top, speech_target["value"]),
                        )
                        current = float(current_scroll["top"])
                        delta = target - current
                        if abs(delta) > 0.5:
                            step = max(
                                -44.0,
                                min(44.0, delta * 0.32),
                            )
                            move = int(round(step))
                            if move:
                                text_widget.yview_scroll(move, "pixels")
                                current_scroll["top"] = max(
                                    0.0,
                                    min(end_top, current + move),
                                )
                    elif (
                        self._visible
                        and not paused["value"]
                        and not speech_sync["value"]
                        and self._scroll_speed > 0
                    ):
                        current = float(current_scroll["top"])
                        if current < end_top - 0.5:
                            scroll_accum["value"] += (
                                self._scroll_speed * frame_ms / 1000.0
                            )
                            step = int(scroll_accum["value"])
                            step = min(
                                step,
                                max(0, int(end_top - current)),
                            )
                            if step:
                                text_widget.yview_scroll(step, "pixels")
                                current_scroll["top"] = current + step
                                scroll_accum["value"] -= step
                    update_paragraph_label()
                except Exception:  # noqa: BLE001
                    pass
                window.after(frame_ms, scroll_tick)

            topmost_job = {"id": None}

            def bring_window_to_front() -> None:
                try:
                    window.focus_force()
                except Exception:  # noqa: BLE001
                    pass
                try:
                    import ctypes

                    user32 = ctypes.windll.user32
                    kernel32 = ctypes.windll.kernel32
                    hwnd = int(window.winfo_id())
                    parent = user32.GetParent(hwnd)
                    while parent:
                        hwnd = parent
                        parent = user32.GetParent(hwnd)
                    foreground = user32.GetForegroundWindow()
                    foreground_thread = user32.GetWindowThreadProcessId(
                        foreground, None
                    )
                    current_thread = kernel32.GetCurrentThreadId()
                    attached = False
                    if foreground_thread and foreground_thread != current_thread:
                        attached = bool(
                            user32.AttachThreadInput(
                                current_thread,
                                foreground_thread,
                                True,
                            )
                        )
                    try:
                        user32.ShowWindow(hwnd, 5)
                        user32.BringWindowToTop(hwnd)
                        user32.SetForegroundWindow(hwnd)
                    finally:
                        if attached:
                            user32.AttachThreadInput(
                                current_thread,
                                foreground_thread,
                                False,
                            )
                except Exception:  # noqa: BLE001
                    pass

            def release_topmost() -> None:
                topmost_job["id"] = None
                if root_closed["value"]:
                    return
                try:
                    window.wm_attributes("-topmost", False)
                except Exception:  # noqa: BLE001
                    pass

            def poll() -> None:
                if root_closed["value"]:
                    return
                try:
                    while True:
                        command, payload = self._commands.get_nowait()
                        if command == "show":
                            paused["value"] = False
                            speech_target["value"] = 0.0
                            pause_btn.configure(text="暂停")
                            draw_text(payload, reset_scroll=True)
                            window.deiconify()
                            window.lift()
                            try:
                                window.wm_attributes("-topmost", True)
                                window.update_idletasks()
                                bring_window_to_front()
                            except Exception:  # noqa: BLE001
                                pass
                            job = topmost_job["id"]
                            if job is not None:
                                try:
                                    window.after_cancel(job)
                                except Exception:  # noqa: BLE001
                                    pass
                            topmost_job["id"] = window.after(
                                250, release_topmost
                            )
                            if speaking["value"] and self._on_speak is not None:
                                try:
                                    self._on_speak(payload)
                                except Exception as exc:  # noqa: BLE001
                                    self._report(f"插件朗读提词失败：{exc}")
                        elif command == "update":
                            speech_target["value"] = 0.0
                            draw_text(payload, reset_scroll=True)
                            if speaking["value"] and self._on_speak is not None:
                                try:
                                    self._on_speak(payload)
                                except Exception as exc:  # noqa: BLE001
                                    self._report(f"插件朗读提词失败：{exc}")
                        elif command == "hide":
                            hide_window()
                        elif command == "speech_progress":
                            if speech_sync["value"]:
                                apply_speech_progress(float(payload))
                        elif command == "close":
                            cancel_input_prefetch()
                            save_manual_now()
                            if speaking["value"]:
                                stop_speaking_audio()
                            try:
                                save_overlay_position(
                                    self._settings_path,
                                    window.winfo_x(),
                                    window.winfo_y(),
                                )
                            except Exception:  # noqa: BLE001
                                pass
                            root_closed["value"] = True
                            root.destroy()
                            return
                except queue.Empty:
                    pass
                except Exception as exc:  # noqa: BLE001
                    self._report(f"直播提词浮窗异常：{exc}")
                root.after(100, poll)

            root.after(100, poll)
            window.after(50, scroll_tick)
            root.mainloop()
        except Exception as exc:  # noqa: BLE001
            self._report(f"直播提词浮窗启动失败：{exc}")
