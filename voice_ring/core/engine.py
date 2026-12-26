"""Ring recognition for conversational turns.

Pipeline in this file:
  ring chunks -> newest-to-oldest suffix scan (wake anchoring by default;
  open-mic mode starts at the current speech segment)
  -> accumulated ASR -> optional wake removal + completeness + garbage check
  -> 12s semantic-segment time validity -> 300ms valid-result dedupe
  -> hand the user's text to the asynchronous conversation manager

There is no command whitelist, direction/distance conversion or device-frame
generation. The ring is reset only by reset() at start/stop.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

from ..asr.base import AsrEngine, recognize_pcm
from ..config import BYTES_PER_MS, SAMPLE_RATE, EngineConfig
from ..text.pipeline import ChatTextPipeline, ChatTextResult
from .ring import Chunk, ChunkRing
from .scheduler import Clock, MonotonicClock, TimerScheduler
from .text_ring import TextRing


@dataclass
class Pending:
    raw: str
    content: str
    end_seq: int
    at_ms: float
    generation: int


class VoiceEngine:
    def __init__(
        self,
        asr: AsrEngine,
        scheduler: TimerScheduler,
        clock: Clock | None = None,
        events=None,
        dispatch: Callable[[Callable[[], None]], None] | None = None,
        config: EngineConfig | None = None,
        pipeline: ChatTextPipeline | None = None,
        on_user_text: Callable[[str], None] | None = None,
        on_wake: Callable[[], None] | None = None,
    ) -> None:
        self.asr = asr
        self.scheduler = scheduler
        self.clock = clock or MonotonicClock()
        self.events = events
        self.dispatch = dispatch or (lambda fn: fn())
        self.config = config or EngineConfig()
        self.pipeline = pipeline or ChatTextPipeline(
            self.config.min_turn_chars,
            require_wake=self.config.wake_word_required,
        )
        self.on_user_text = on_user_text
        self.on_wake = on_wake
        # Runtime lifecycle gate: when False (stopped), nothing is submitted.
        self.enabled = True

        self.ring = ChunkRing(
            max_chunks=self.config.ring_max_chunks,
            max_audio_bytes=self.config.ring_max_audio_ms * BYTES_PER_MS,
        )
        # Final ASR text is kept separately from the audio ring; each entry has
        # its audio-segment start/end time so it can be consumed or stitched by
        # time. The ring is cleared with the audio ring at start/stop.
        self.text_ring = TextRing()
        self.next_seq = 0
        self.read_seq = 0
        self.active_start_seq = -1
        self._pending: Pending | None = None
        self._generation = 0
        # Last recognition result for local diagnostics (shown in the DSH UI).
        self.last_recognition: dict | None = None

    # ---------------------------------------------------------------- lifecycle
    def reset(self) -> None:
        """Only lifecycle reset (start/stop) clears the ring and pending result."""
        self.ring.reset()
        self.text_ring.clear()
        self.next_seq = 0
        self.read_seq = 0
        self.active_start_seq = -1
        self._pending = None
        self._generation += 1
        self.last_recognition = None
        self._emit("log", "环形缓存与去重窗口已重置（服务启动/停止）")

    @property
    def pending(self) -> Pending | None:
        return self._pending

    @property
    def generation(self) -> int:
        return self._generation

    # ---------------------------------------------------------------- helpers
    def _emit(self, kind: str, message: str = "", **data) -> None:
        if self.events is not None:
            self.events.emit(kind, message, **data)

    def _emit_ring(self) -> None:
        self._emit(
            "ring",
            chunks=len(self.ring),
            read_seq=self.read_seq,
            active_start_seq=self.active_start_seq,
            next_seq=self.next_seq,
            audio_ms=self.ring.audio_bytes * 1000 // (SAMPLE_RATE * 2),
        )

    def _note_wake(self) -> None:
        if self.on_wake is not None:
            try:
                self.on_wake()
            except Exception:  # noqa: BLE001
                pass

    def _remember_asr_text(
        self,
        text: str,
        *,
        end_time_ms: float,
        duration_ms: int,
    ) -> None:
        chunk = self.text_ring.append(
            text,
            end_time_ms=end_time_ms,
            duration_ms=duration_ms,
        )
        if chunk is not None:
            self._emit(
                "asr_text",
                f"ASR 文本入环：{chunk.text}",
                text=chunk.text,
                seq=chunk.seq,
                start_time_ms=chunk.start_time_ms,
                end_time_ms=chunk.end_time_ms,
                duration_ms=chunk.duration_ms,
                ring_chunks=len(self.text_ring),
            )

    def _emit_recognition(
        self,
        result: ChatTextResult,
        *,
        valid: bool,
        stage: str,
        reason: str,
    ) -> None:
        self.last_recognition = {
            "raw": result.raw,
            "normalized": result.display,
            "valid": bool(valid),
            "stage": stage,
            "wake": bool(result.wake_found),
            "reason": reason,
            "garbage": bool(result.garbage),
            "complete": bool(result.complete),
        }
        self._emit(
            "recognition",
            reason,
            raw=result.raw,
            normalized=result.display,
            valid=valid,
            stage=stage,
            wake=result.wake_found,
            garbage=result.garbage,
            complete=result.complete,
        )

    def _recognize_from(self, start_seq: int) -> str:
        pieces = [c.pcm for c in self.ring.iter_from(start_seq)]
        if not pieces:
            return ""
        pcm = b"".join(pieces)
        try:
            return recognize_pcm(self.asr, pcm)
        except Exception as exc:  # noqa: BLE001 - recognition failure is empty text
            self._emit("log", f"环形识别异常：{exc}")
            return ""

    # ---------------------------------------------------------------- input
    def on_chunk(self, pcm: bytes, end_time_ms: float | None = None) -> None:
        if not pcm:
            return
        try:
            self._on_chunk_inner(pcm, end_time_ms)
        finally:
            self._emit_ring()

    def _on_chunk_inner(self, pcm: bytes, end_time_ms: float | None) -> None:
        if end_time_ms is None:
            end_time_ms = self.clock.now_ms()
        chunk = Chunk(seq=self.next_seq, pcm=bytes(pcm), end_time_ms=float(end_time_ms))
        self.next_seq += 1
        evicted = self.ring.append(chunk)
        if evicted:
            # After overwriting, readSeq moves to the oldest physically present
            # chunk. Consumed blocks remain until naturally overwritten.
            oldest = self.ring.oldest
            if oldest is None:
                self.read_seq = self.next_seq
                self.active_start_seq = -1
            else:
                if self.read_seq < oldest.seq:
                    self.read_seq = oldest.seq
                if self.active_start_seq >= 0 and self.active_start_seq < oldest.seq:
                    # The wake chunk itself was overwritten: unlock naturally.
                    self.active_start_seq = -1

        if not self.config.wake_word_required:
            # No-wake mode: every VAD segment is a complete independent
            # command candidate. Never carry an old empty/incomplete ASR
            # fragment into a later utterance; otherwise a stale span can trip
            # the 12-second validity filter on a perfectly valid new command.
            self.active_start_seq = chunk.seq
            self.read_seq = chunk.seq
            self._note_wake()
            self._emit(
                "log",
                f"无唤醒模式：识别当前语音段 seq={chunk.seq}",
            )
            raw = self._recognize_from(self.active_start_seq)
            self._remember_asr_text(
                raw,
                end_time_ms=chunk.end_time_ms,
                duration_ms=len(pcm) * 1000 // (SAMPLE_RATE * 2),
            )
            self._evaluate(raw)
            if self.active_start_seq >= 0:
                self._consume_current()
            return

        if self.active_start_seq >= 0:
            raw = self._recognize_from(self.active_start_seq)
            self._remember_asr_text(
                raw,
                end_time_ms=chunk.end_time_ms,
                duration_ms=len(pcm) * 1000 // (SAMPLE_RATE * 2),
            )
            self._evaluate(raw)
            return

        # Newest-to-oldest suffix scan; the newest suffix containing the wake
        # word wins, discarding stale audio before the wake.
        last_raw = ""
        for candidate in self.ring.iter_reverse(self.read_seq):
            raw = self._recognize_from(candidate.seq)
            last_raw = raw
            if self.pipeline.has_wake_preprocessed(raw):
                self.read_seq = candidate.seq
                self.active_start_seq = candidate.seq
                self._remember_asr_text(
                    raw,
                    end_time_ms=chunk.end_time_ms,
                    duration_ms=len(pcm) * 1000 // (SAMPLE_RATE * 2),
                )
                self._note_wake()
                self._emit(
                    "log",
                    f"环形缓存：找到唤醒词，读取起点移到 seq={candidate.seq}，"
                    f"环形内保留 {len(self.ring)} 块",
                )
                self._evaluate(raw)
                return

        # No wake word: do not execute and drop this no-wake window from
        # recognition immediately. Keeping it around makes later suffix scans
        # progressively slower and can pull stale speech into a future attempt.
        # The physical ring slots are still only overwritten/reused; advancing
        # read_seq is what makes these chunks stop participating.
        if last_raw.strip():
            result = self.pipeline.evaluate(last_raw)
            self._emit_recognition(
                result,
                valid=False,
                stage="no_wake",
                reason="环形缓存：未找到唤醒词，丢弃本轮无唤醒音频块",
            )
        self.read_seq = self.next_seq
        self._emit(
            "log",
            f"环形缓存：未找到小D，丢弃无唤醒音频块，读取起点移到 seq={self.read_seq}",
        )

    # ---------------------------------------------------------------- evaluation
    def _within_validity(self) -> bool:
        times = [
            c.end_time_ms
            for c in self.ring.iter_from(self.active_start_seq)
            if self.active_start_seq >= 0
        ]
        if not times:
            return True
        return (max(times) - min(times)) <= self.config.validity_ms

    def _consume_current(self) -> None:
        """Consume the current semantic segment; never clear the whole ring."""
        self.read_seq = max(self.read_seq, self.next_seq)
        self.active_start_seq = -1

    def _evaluate(self, raw: str) -> None:
        if not raw or not raw.strip():
            return
        result = self.pipeline.evaluate(raw)

        if result.garbage:
            self._emit_recognition(
                result,
                valid=False,
                stage="garbage",
                reason="识别结果判为噪声幻觉/复读垃圾，消费当前段",
            )
            self._consume_current()
            return

        if self.config.wake_word_required and not result.wake_found:
            self._emit_recognition(
                result,
                valid=False,
                stage="no_wake",
                reason="环形缓存：未找到唤醒词，保持窗口",
            )
            return

        self._note_wake()

        if not result.complete:
            self._emit_recognition(
                result,
                valid=False,
                stage="incomplete",
                reason="环形缓存：唤醒词后的内容不足，继续等下一块",
            )
            return

        # The validity window uses max(endTime)-min(endTime) across the whole
        # semantic segment, not just adjacent chunks. It must be long enough
        # for natural DSH commands, not just short wake-word phrases.
        if not self._within_validity():
            seconds = self.config.validity_ms / 1000.0
            self._emit_recognition(
                result,
                valid=False,
                stage="time",
                reason=f"时间过滤：语义段内任意两块结束时间跨度超过{seconds:g}秒，整段丢弃",
            )
            self._consume_current()
            return

        # No command whitelist/converter: complete conversational content is
        # valid locally. The model request itself is asynchronous and cannot
        # change the voice-side validity decision.
        self._emit_recognition(
            result,
            valid=True,
            stage="candidate",
            reason=f"有效语音，进入 {self.config.dedupe_ms}ms 去重窗口",
        )
        end_seq = self.next_seq
        self._schedule_valid(result.raw, result.content, end_seq)
        # Consume the complete "小D+content" audio immediately. The dedupe
        # window delays only the text; it must never keep the old wake anchor
        # available to the following utterance. A new command needs a new 小D.
        self._consume_current()

    # ---------------------------------------------------------------- dedupe
    def _schedule_valid(self, raw: str, content: str, end_seq: int) -> None:
        now = self.clock.now_ms()
        if self._pending is not None:
            elapsed = now - self._pending.at_ms
            if elapsed < self.config.dedupe_ms:
                self._emit(
                    "log",
                    f"去重过滤：{elapsed:.0f}ms 内出现新的有效内容，取后者：{content}",
                )
            else:
                # Timer was not delivered before this result: execute the old
                # one first, then arm a fresh dedupe window for the new one.
                self._execute_pending(self._pending.generation)

        self._generation += 1
        gen = self._generation
        self._pending = Pending(
            raw=raw, content=content, end_seq=end_seq, at_ms=now, generation=gen
        )
        self._emit(
            "pending",
            f"去重窗口：有效内容等待{self.config.dedupe_ms}ms，待发送：{content}",
            content=content,
            end_seq=end_seq,
            at_ms=now,
            generation=gen,
            delay_ms=self.config.dedupe_ms,
        )
        self.scheduler.schedule(
            self.config.dedupe_ms,
            lambda g=gen: self.dispatch(lambda: self._execute_pending(g)),
        )

    def _execute_pending(self, generation: int) -> None:
        pending = self._pending
        if pending is None or pending.generation != generation:
            return
        self._pending = None
        # Invalidate any duplicate/stale timer immediately. The audio for this
        # command was already consumed when it was confirmed valid.
        self._generation += 1
        if not self.enabled:
            self._emit("log", "监听已停止，取消发送到模型")
            return
        self._emit(
            "voice_input",
            f"发送到模型：{pending.content}",
            content=pending.content,
            raw=pending.raw,
        )
        if self.on_user_text is None:
            self._emit("log", "未配置对话管理器，识别内容未发送")
        else:
            try:
                self.on_user_text(pending.content)
            except Exception as exc:  # noqa: BLE001
                self._emit("log", f"提交对话失败：{exc}")
