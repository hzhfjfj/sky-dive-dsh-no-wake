# Changelog

All notable changes to this project are documented here. Versions follow
[Semantic Versioning](https://semver.org/).

## [1.3.13] - 2026-12-26

### Added

- Streaming incremental ASR for no-wake mode. While speech is still active,
  overlapping PCM slices are recognized on a dedicated stream-ASR worker.
  A separate brain-side assembly worker stitches the partial transcripts.
  When the 2.5-second silence rule ends the utterance, the final tail is
  recognized, merged, and submitted immediately without re-recognizing the
  whole utterance.

### Changed

- Streaming final submission bypasses the extra 300ms dedupe delay while
  keeping the garbage/completeness checks. Audio capture, streaming ASR,
  brain-side assembly, DSH send, TTS synthesis, and playback each have their
  own worker/queue.

## [1.3.12] - 2026-12-26

### Changed

- Split Edge TTS synthesis and playback into two dedicated workers:
  `EdgeNeuralTts` now synthesizes on its own thread and enqueues ready audio,
  while a separate playback thread (`voice-ring-tts-play`) drains the playback
  queue. Synthesis can therefore continue while playback runs, and no stage
  shares a thread with the recognition worker or DSH send worker.

## [1.3.11] - 2026-12-26

### Fixed

- Sending a command to DSH, including generating and waiting for the
  pre-action acknowledgement, no longer runs on the audio-recognition worker.
  A dedicated FIFO send worker handles acknowledgement plus bridge publish,
  so new speech is not held behind the hand-off to the main brain.

## [1.3.10] - 2026-12-26

### Removed

- Removed the ASR text ring buffer and its per-text timestamp integration,
  per the changed plan. The long-speech fix now relies only on the 1-second
  capture blocks and the 2.5-second silence rule; the 30-second hard split
  remains removed (practical limit 300 seconds).

## [1.3.9] - 2026-12-26

### Added

- Bounded ASR text ring buffer in the voice engine. Each text entry carries
  its ring sequence, audio start time, audio end time, and duration; the ring
  keeps the most recent 64 entries / 8000 characters. Text entries are written
  for the no-wake segment path and wake-anchored candidate path.

### Changed

- Microphone capture is back to 1-second PCM blocks, as requested for the
  host's capture plan.
- The VAD hard split at 30 seconds is removed for practical long speech:
  the segment limit is extended to 300 seconds, so speech beyond 30 seconds
  is ended by the 2.5-second silence rule rather than being cut mid-sentence.

## [1.3.8] - 2026-12-26

### Changed

- Microphone capture now delivers 20 ms PCM blocks instead of 1-second
  blocks. This matches the VAD frame size, so end-of-utterance detection and
  response latency are no longer rounded up to one-second boundaries.
- VAD maximum utterance length increased from 8 seconds to 30 seconds. Long
  sentences are no longer forced into separate 8-second segments mid-speech;
  the ASR's own 8-second splitter still handles long audio.

## [1.3.7] - 2026-12-26

### Added

- Listening switch in the Voice Ring status card. Turning it off stops only
  microphone capture; the HTTP bridge, DSH connection, TTS and progress remain
  available. Turning it on resumes listening.
- `POST /listen {"enabled": true|false}` for the same control.

## [1.3.6] - 2026-12-26

### Fixed

- Eye progress now follows the current task window instead of always
  capturing the right half of the screen. If the foreground window is the
  live companion or its teleprompter, it falls back to the DSH window. This
  fixes the case where the live panel occupied the right half and the eye had
  nothing relevant to narrate.

## [1.3.5] - 2026-12-26

### Fixed

- The plugin health monitor no longer restarts the entire backend when the
  microphone stops delivering audio. The HTTP bridge and DSH connection stay
  online; the backend input watchdog keeps retrying the microphone, and the
  UI can show “麦克风无数据” instead of cycling through “后台未连接”.

## [1.3.4] - 2026-12-26

### Added

- Local-cerebellum takeover: when the host says “我要离开了，小脑接管” (or
  “我离开一下，小脑接管”), the small local model invents a topic, speaks it,
  sends it to the DSH main brain for an answer, then invents the next topic
  after the answer finishes. Saying “我回来了” or “小脑退出” ends takeover.
- During takeover the automatic eye-progress and ordinary warm-up loops stay
  quiet so they do not compete with the small-brain/main-brain conversation.

## [1.3.3] - 2026-12-26

### Fixed

- New eye-progress lines no longer interrupt the progress line currently
  playing. The current sentence finishes, while older unplayed progress lines
  are replaced by the newest one.
- Viewer welcome phrases now pause warmup/progress playback through the
  playback gate and resume it afterwards, instead of cancelling the progress
  line mid-sentence.

## [1.3.2] - 2026-12-26

### Changed

- No-wake VAD trailing silence increased from 1.5 seconds to 2.5 seconds so
  natural pauses do not cut a sentence too early.
- Removed the automatic generic “还在处理，没卡住，稍等一下” progress line.
  `POST /progress` now speaks only actual, step-level updates; a final reply
  still cancels queued old progress.
- Added automatic eye monitoring: while a voice-triggered DSH task is running,
  the local vision model reviews the right-hand non-streaming screen every few
  seconds. Only meaningful visual changes are spoken, and sensitive values are
  scrubbed. Monitoring starts with the task and stops on the final reply.

## [1.3.1] - 2026-12-26

### Added

- Local `POST /progress` voice endpoint. Long-running work can narrate short
  progress updates without waiting for the final reply.
- Progress uses a low-priority TTS channel, so start acknowledgements and final
  replies are not interrupted; a final reply cancels queued old progress.
- 20-second heartbeat: while DSH is working and no progress has been spoken,
  the backend adds “还在处理，没卡住，稍等一下。” to keep the stream alive.

## [1.3.0] - 2026-12-26

### Added

- Separate **no-wake edition** repository: speech segments are sent directly
  to DSH without requiring a wake word; saying “小D” is still recognized and
  stripped.
- The wake-word gate can be restored with
  `VOICE_RING_WAKE_WORD_REQUIRED=1`.
- 1.5-second trailing silence for VAD utterance boundaries, so natural pauses
  do not end a sentence too early.

### Fixed

- No-wake mode no longer carries an old empty or incomplete ASR segment into
  a later utterance. This stale segment used to make a new command exceed the
  12-second validity window and be discarded as `stage=time`.

## [1.2.2] - 2026-12-24

### Fixed

- Long natural-language voice commands were being discarded by the ring
  engine's 3-second validity window. A 4.76-second request such as
  “小迪，根据他的名字你分析一下他是帮别人做什么” was recognized correctly but
  rejected as `stage=time`.
- Raised the validity window to 12 seconds, which covers normal multi-second
  DSH requests while still limiting stale ring audio. Added a regression test
  for commands longer than three seconds and updated the configuration test and
  documentation.

## [1.2.1] - 2026-12-24

### Added

- DSH host plugin now performs a **startup health check** after attaching or
  spawning the backend: `listening`, microphone blocks/restarts, cerebellum,
  and TTS are logged through the `[sky-dive-dsh] health(startup)` line.
- Continuous health monitoring watches for a wedged microphone stream. If input
  blocks stop progressing while the backend keeps reconnecting the mic, the
  host restarts the whole backend once (three-minute cooldown) so the audio
  stack is reopened.
- The DSH overlay now flags the microphone as unhealthy when input blocks are
  zero while automatic reconnects are already happening.

### Fixed

- Recovery from an audio-input stream that stayed alive but delivered no
  callbacks (the backend's own five-second stream restart could not recover it;
  a full backend restart could).

## [1.2.0] - 2026-12-23

### Added

- **One-click Windows setup** (`setup.ps1` / `setup.bat`): creates `.venv`, installs
  Python dependencies, downloads the Paraformer-small ASR model and Silero VAD
  model, and checks/pulls the Ollama model. DSH plugin installation remains a
  UI step by design.
- **30-second demo**: `docs/demo.mp4` (with English voiceover), `docs/demo.gif`,
  and `docs/demo-poster.png`. The demo uses real local-vision, offline-ASR,
  local-cerebellum pre-ack, and Edge TTS outputs; see `docs/DEMO.md`.
- **English README** (`README.en.md`) with installation, model-configuration,
  privacy, and troubleshooting coverage.
- **GitHub Actions CI** for Windows tests (`.github/workflows/tests.yml`).
- Project health files: `CONTRIBUTING.md`, `SECURITY.md`, issue templates, and
  a pull-request template.
- **Launch kit** (`docs/LAUNCH_KIT.md`) with ready-to-post copy for DSH,
  LocalLLaMA, Show HN, V2EX, Zhihu, and Bilibili.

### Changed

- README now starts with demo media, CI/release/license badges, language links,
  and the one-click setup path.
- DSH final replies queue behind the pre-action acknowledgement instead of
  interrupting it; late replies from an earlier turn are suppressed. A new user
  voice command still interrupts old playback and the old DSH turn.
- `README.md` installation section now includes the installer and links to the
  expanded troubleshooting section.

## [1.1.4] - 2026-12-23

### Added

- README “安装踩坑与排查” section covering the DSH bundle-install error,
  missing `.venv`/models after a Git install, profile `cordis.patch.yml`
  overrides, port/microphone conflicts, moved local checkouts, stale plugin
  code, and missing models/Ollama.

## [1.1.3] - 2026-12-23

### Fixed

- DSH final replies no longer cut off the local pre-action acknowledgement; they
  queue behind current audio.
- Final replies from a turn that existed before a new voice command are no
  longer read aloud.
- Added unit tests for queued announcements and stale-reply handling.

### Changed

- A new user voice command still interrupts old playback and the old DSH turn.
- Windows SAPI fallback remains interruptive because it has no queue API.

## [1.1.2] - 2026-12-23

### Added

- Repository root now declares the DSH bundle, so DSH can install directly from
  the Git repository URL.

### Fixed

- “这个包没有声明组合包，不能作为插件管理” when installing from Git.

## [1.1.1] - 2026-12-23

### Added

- Expanded DSH installation instructions and plugin naming alignment under
  `sky-dive-dsh`.

## [1.1.0] - 2026-12-23

### Added

- First public release.
- Eyes (screen capture + vision models), ears (Paraformer-small ASR + Silero
  VAD), mouth (Edge TTS / SAPI / optional local VITS), and local Ollama
  cerebellum.
- DSH plugin bridge and pre-action acknowledgement queue.
- Windows setup and model documentation.

[1.3.13]: https://github.com/hzhfjfj/sky-dive-dsh-no-wake/releases/tag/v1.3.13
[1.3.12]: https://github.com/hzhfjfj/sky-dive-dsh-no-wake/releases/tag/v1.3.12
[1.3.11]: https://github.com/hzhfjfj/sky-dive-dsh-no-wake/releases/tag/v1.3.11
[1.3.10]: https://github.com/hzhfjfj/sky-dive-dsh-no-wake/releases/tag/v1.3.10
[1.3.9]: https://github.com/hzhfjfj/sky-dive-dsh-no-wake/releases/tag/v1.3.9
[1.3.8]: https://github.com/hzhfjfj/sky-dive-dsh-no-wake/releases/tag/v1.3.8
[1.3.7]: https://github.com/hzhfjfj/sky-dive-dsh-no-wake/releases/tag/v1.3.7
[1.3.6]: https://github.com/hzhfjfj/sky-dive-dsh-no-wake/releases/tag/v1.3.6
[1.3.5]: https://github.com/hzhfjfj/sky-dive-dsh-no-wake/releases/tag/v1.3.5
[1.3.4]: https://github.com/hzhfjfj/sky-dive-dsh-no-wake/releases/tag/v1.3.4
[1.3.3]: https://github.com/hzhfjfj/sky-dive-dsh-no-wake/releases/tag/v1.3.3
[1.3.2]: https://github.com/hzhfjfj/sky-dive-dsh-no-wake/releases/tag/v1.3.2
[1.3.1]: https://github.com/hzhfjfj/sky-dive-dsh-no-wake/releases/tag/v1.3.1
[1.3.0]: https://github.com/hzhfjfj/sky-dive-dsh-no-wake/releases/tag/v1.3.0
[1.2.2]: https://github.com/hzhfjfj/sky-dive-dsh/releases/tag/v1.2.2
[1.2.1]: https://github.com/hzhfjfj/sky-dive-dsh/releases/tag/v1.2.1
[1.2.0]: https://github.com/hzhfjfj/sky-dive-dsh/releases/tag/v1.2.0
[1.1.4]: https://github.com/hzhfjfj/sky-dive-dsh/releases/tag/v1.1.4
[1.1.3]: https://github.com/hzhfjfj/sky-dive-dsh/releases/tag/v1.1.3
[1.1.2]: https://github.com/hzhfjfj/sky-dive-dsh/releases/tag/v1.1.2
[1.1.1]: https://github.com/hzhfjfj/sky-dive-dsh/releases/tag/v1.1.1
[1.1.0]: https://github.com/hzhfjfj/sky-dive-dsh/releases/tag/v1.1.0
