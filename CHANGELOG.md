# Changelog

All notable changes to this project are documented here. Versions follow
[Semantic Versioning](https://semver.org/).

## [1.3.78] - 2026-12-31

### Added

- The DSH status card now has a **提词浮窗** switch. Turning it off hides the
  live prompt overlay immediately and prevents future overlays, so voice input
  is no longer paused by a prompt window hidden behind other apps. The choice
  is persisted in `prompt_overlay.json`; the switch is exposed through
  `POST /prompt-overlay` and reflected in `/status` as
  `prompt_overlay_enabled` / `prompt_overlay_visible`.

## [1.3.77] - 2026-12-27

### Added

- DSH sessions whose system preset identifies 「玄机先生」 now skip the first
  AI-task teleprompter and generate audience-facing interaction content
  directly (logged as `initial-skip`). Other sessions keep the normal first
  prompt. Automatic next prompts fall back to the current session theme rather
  than a hard-coded AI automation topic when the input box is empty.

### Tests

- Verified persona detection against the existing 玄机先生 session and that
  manual generation follows that session's fortune-telling context.

## [1.3.76] - 2026-12-27

### Fixed

- Teleprompter generation now uses the current DSH session context as the theme
  basis for every generated paragraph, including the first. Switching DSH
  sessions clears the previous in-memory dialogue so one session's context
  cannot leak into another. The fixed AI-automation vertical is now only a
  fallback when neither session context nor input provides a topic.

## [1.3.75] - 2026-12-27

### Changed

- The non-topmost overlay now briefly becomes topmost for about 250 ms when it
  first appears, so it comes to the front automatically, then returns to
  non-topmost.

## [1.3.74] - 2026-12-27

### Changed

- The teleprompter overlay is no longer always-on-top, so it no longer covers
  other windows when the host works elsewhere.

## [1.3.73] - 2026-12-27

### Changed

- Teleprompter script generation now uses the configured main-brain
  OpenAI-compatible API (`deepseek-chat` by default) instead of the local
  4B model. The local cerebellum remains responsible for fast acknowledgement,
  judging, warmup and live monitoring. Set
  `VOICE_RING_PROMPT_PROVIDER=local` to switch prompt generation back; the
  main API path has no automatic local fallback.

## [1.3.72] - 2026-12-27

### Added

- Continuous automatic prompt loop: while the overlay is open and plugin
  reading is on, each playing segment schedules the next prefetch from the
  current input topic (or the AI-automation default when empty). After
  playback it switches to the next segment and repeats, with no manual input
  edit or regenerate click. Closing the overlay or turning plugin reading off
  stops the loop.

## [1.3.71] - 2026-12-27

### Changed

- Manual/next live interaction is now anchored to the channel vertical:
  AI and automation (automatic customer acquisition, content generation,
  live/customer support, repetitive-work automation, workflows). Generic inputs
  such as "cold room, ask what they want" no longer produce lifestyle chatter;
  the interactive lines bring the topic back to "what do you want to automate
  with AI", with no method checklist or AI-process narration.

## [1.3.70] - 2026-12-27

### Changed

- The manual input is now only a topic/content seed for the next live segment.
  Manual/next generations produce five direct audience-facing interaction
  paragraphs, with no method checklist ("first line can be...", pauses, review
  metrics, backup lines) and no teaching narration. The first voice-triggered
  prompt still introduces the current AI task.

## [1.3.69] - 2026-12-27

### Fixed

- The first voice-triggered teleprompter still introduces the current AI task.
  Manual/next generations no longer add an AI-preparing intro: all five
  paragraphs are now actual audience-facing interaction content based on the
  input box. Removed the combined-initial path that incorrectly put the manual
  content requirement into the first voice-triggered script.

## [1.3.68] - 2026-12-27

### Fixed

- Added explicit wrong/correct examples for invented thresholds; verified with
  the strong input that the latest manual script no longer uses invented
  percentage or headcount thresholds in its boundary/review paragraphs.

## [1.3.67] - 2026-12-27

### Fixed

- Manual-content prompts now assign the four content paragraphs explicitly:
  opening observation, all read-aloud examples, pacing/boundary, then review
  metrics plus the required number of backup phrases. They also forbid invented
  thresholds and minimum-count mistakes. Verified with the strong input that the
  output follows the input requirement while paragraph one stays on the current
  task.

## [1.3.66] - 2026-12-27

### Added

- Every teleprompter generation now writes a full record to
  `prompt_history.jsonl`: timestamp, kind, task, input requirement and complete
  output. This makes input/output mismatch investigation possible.

### Fixed

- A new voice-triggered teleprompter now keeps the first paragraph about the
  current DSH task and uses the manual input box for paragraphs 2-5. Previously
  only immediate/manual regeneration used the input content, so voice-triggered
  prompts still produced the old generic AI-process paragraphs.

## [1.3.65] - 2026-12-27

### Fixed

- Manual input now generates the next broadcast content itself instead of
  treating the input as an AI workflow task. The first paragraph is the host's
  short AI-preparing intro, and the remaining four paragraphs follow the
  manual input's topic, structure and requirements without DSH context
  overriding it.

## [1.3.64] - 2026-12-27

### Added

- During teleprompter playback, editing the manual input prefetches the next
  script in the background. Submitting the input also queues the next script
  instead of interrupting the current one. When the current or other broadcast
  speech is finished, the next script is switched in and read automatically.

## [1.3.63] - 2026-12-27

### Changed

- Replaced the teleprompter body renderer with the native Tk Text widget
  using pixel-based scrolling. This keeps smooth line motion while avoiding
  the per-frame Canvas/image redraw cost.

## [1.3.62] - 2026-12-27

### Changed

- Live-companion vision now fingerprints the interaction panel and reuses
  the previous result when the panel has not visibly changed, avoiding a local
  vision-model call every poll cycle.

## [1.3.61] - 2026-12-27

### Changed

- Reduce teleprompter rendering cost by caching the script as one image,
  removing the layered transparency, updating the paragraph label only when
  it changes, and lowering the Tk animation cadence to 80 ms.
- Reduce live-companion polling from 1 s to 2 s to cut continuous vision/OCR
  work and GPU contention.

## [1.3.60] - 2026-12-27

### Changed

- Welcome phrases now pause teleprompter playback through its own playback
  gate and resume it afterwards instead of interrupting it.
- DSH final replies wait until the teleprompter reading finishes before
  playing, rather than cutting off the teleprompter voice.

## [1.3.59] - 2026-12-27

### Changed

- Persist the manual-rewrite input text in prompt_overlay.json. It is saved on
  submit, focus loss, overlay hide and shutdown, and restored when the overlay
  opens again.

## [1.3.58] - 2026-12-27

### Fixed

- Fixed Edge playback crashing with `object of type 'int' has no len()` when
  reporting playback progress. This had silenced the teleprompter male voice
  and forced other Edge speech onto the local fallback.

## [1.3.57] - 2026-12-27

### Changed

- Speech-synced teleprompter scrolling is now eased in the 50 ms animation
  loop instead of jumping to each audio-progress position. The top visible
  line moves smoothly upward while still following the spoken progress.

## [1.3.56] - 2026-12-27

### Changed

- Added bottom scroll padding so the teleprompter keeps moving until the
  final line reaches the top of the window, then stops. This applies to both
  plugin-read synced scrolling and host fixed-speed scrolling.

## [1.3.55] - 2026-12-27

### Changed

- Teleprompter text now scrolls in sync with actual teleprompter TTS playback
  progress while “插件读” is on, instead of using the fixed scroll speed. With
  “插件读” off, the original fixed-speed auto-scroll is used for the host.

## [1.3.54] - 2026-12-27

### Changed

- Teleprompter playback now uses its own male Edge voice
  (`zh-CN-YunxiNeural`), separate from the host reply/welcome voice.
- Other speech channels interrupt teleprompter playback to avoid overlapping
  voices; turning the teleprompter switch off stops only that channel.

## [1.3.53] - 2026-12-27

### Added

- A bottom manual-rewrite input on the teleprompter overlay. The local
  cerebellum regenerates the long prompt from the manually entered text and
  replaces the visible prompt while keeping the overlay open.

## [1.3.52] - 2026-12-27

### Changed

- Persist the “插件读:开/关” switch in prompt_overlay.json. The next prompt
  uses the saved mode; if it is on, the plugin reads new prompts with TTS.

## [1.3.51] - 2026-12-27

### Added

- A teleprompter mode switch: “插件读:关” keeps the prompt visual for the host
  to read; “插件读:开” makes the plugin read the current prompt with its TTS.
  Turning it off or closing the overlay stops the prompt speech.

## [1.3.50] - 2026-12-27

### Changed

- Removed automatic switching to another physical microphone. The watchdog
  now only re-enumerates and reopens the original device (same name) when it
  stalls, so the live-stream microphone selection is never silently changed.

## [1.3.49] - 2026-12-27

### Fixed

- Fixed the microphone fallback counter so it is cleared only when real
  audio blocks arrive, not on every successful reopen. A stalled microphone
  now actually reaches the two-failure threshold and switches devices.

## [1.3.48] - 2026-12-27

### Fixed

- Added microphone fallback when the selected input produces no data. After
  two failed restarts of the same device, the watchdog tries another real
  input device (preferring a USB/camera microphone) instead of looping on the
  stalled device forever.

## [1.3.47] - 2026-12-26

### Changed

- Removed the automatic teleprompter close when the DSH task finishes. The
  prompt now remains visible until the host clicks × (which resumes
  listening) or a new command replaces it.

## [1.3.46] - 2026-12-26

### Fixed

- Kept the local Ollama model alive for one hour per request so teleprompter
  acknowledgements and scripts do not fail on a cold model load. Increased the
  teleprompter generation timeout from 15s to 60s to cover the first load
  (measured cold load about 20s).

## [1.3.45] - 2026-12-26

### Changed

- Increased the teleprompter scroll-speed maximum from 40 to 120 (3x).

## [1.3.44] - 2026-12-26

### Changed

- The teleprompter window position is now persisted (x/y in the existing
  prompt_overlay.json) when moved with the left/right buttons, dragged, or
  closed. It is restored and clamped to the screen on the next open.

## [1.3.43] - 2026-12-26

### Added

- Two window-position buttons, “左移” and “右移”, that move the teleprompter
  horizontally in 120-pixel steps and clamp it inside the screen.

## [1.3.42] - 2026-12-26

### Fixed

- Reduced the voice endpoint wait from 2.5s to 1s of silence.
- Pausing microphone capture for the teleprompter no longer clears the pending
  DSH request, so the immediate pre-action acknowledgement is not skipped and
  the host does not have to wait for the final DSH reply to hear feedback.

## [1.3.41] - 2026-12-26

### Added

- A font-size input box in the teleprompter's top bar. Enter a value from 14
  to 96 and press Enter; out-of-range or invalid values are clamped/ignored.
  A+/A- still work and keep the box in sync.

## [1.3.40] - 2026-12-26

### Changed

- Increased the teleprompter font-size maximum from 44 to 96 so the host can
  keep enlarging it with A+.

## [1.3.39] - 2026-12-26

### Changed

- The host remains the only first-person speaker. AI is now always called
  "AI" in the teleprompter script; "小脑", "大脑", "大模型", and "它" are
  normalized away (while ordinary words such as "其他" are preserved).

## [1.3.38] - 2026-12-26

### Changed

- Made the teleprompter speaker perspective explicit: the copy is the host's
  script, so every “我” refers to the host, while the cerebellum/AI is always
  third person (“小脑”/“它”) and never narrates in first person.

## [1.3.37] - 2026-12-26

### Changed

- Doubled the teleprompter window height from 460 to 920 pixels (clamped to
  the screen height when needed).

## [1.3.36] - 2026-12-26

### Changed

- Increased the DSH main-brain context supplied to the cerebellum from the
  latest 10 to the latest 50 messages (220 characters per message), to cover
  more of a long-running conversation while staying within the local model's
  16K context.

## [1.3.35] - 2026-12-26

### Added

- The backend automatically loads the latest 10 completed main-brain messages
  from the current DSH session store (`session.v4.jsonl.zstd`) in the
  background. The cerebellum uses that prior context; it does not depend on
  the host restating earlier turns. Incomplete turns and tool-call internal
  messages are excluded.

## [1.3.34] - 2026-12-26

### Changed

- Teleprompter generation now receives the latest 10 DSH (main-brain)
  dialogue entries: voice commands and final replies. The local cerebellum
  prompt input includes that context and is instructed not to contradict it
  or invent unseen steps/customer details.

## [1.3.33] - 2026-12-26

### Changed

- The teleprompter now closes automatically when the DSH final reply arrives,
  with listening automatically resumed. If the long prompt is still being
  generated at that moment, the request is cancelled and the overlay is never
  shown.

## [1.3.32] - 2026-12-26

### Changed

- Removed the short fallback teleprompter text. After a command is forwarded,
  listening pauses while the local cerebellum generates the long script; the
  overlay appears only when generation completes. If generation fails, no
  overlay is shown and listening automatically resumes.

## [1.3.31] - 2026-12-26

### Changed

- The teleprompter content area now reserves two blank lines above the first
  paragraph.

## [1.3.30] - 2026-12-26

### Changed

- Teleprompter display now inserts a line break after each punctuation mark
  (Chinese and common English punctuation), so the host reads one clause per
  line. Paragraph navigation still follows the original paragraph blocks.

## [1.3.29] - 2026-12-26

### Added

- Fast navigation in the teleprompter: a draggable vertical scrollbar,
  previous/next paragraph controls, and a current-paragraph indicator.
  Paragraphs are rendered as separate canvas blocks so jumps land on the
  selected section instead of only moving by an arbitrary amount.

## [1.3.28] - 2026-12-26

### Changed

- Teleprompter font size and scroll speed now persist to
  `prompt_overlay.json` under the Voice Ring data directory, surviving
  plugin/backend restarts.

## [1.3.27] - 2026-12-26

### Added

- Professional teleprompter controls: automatic scrolling with pause/resume,
  adjustable font size (A-/A+), and adjustable scroll speed (慢/快).
- The local cerebellum now generates a longer five-paragraph live-stream
  script of roughly 600–900 Chinese characters, sufficient to fill a longer
  DSH task; the fallback three-line prompt is replaced when generation
  completes.

## [1.3.26] - 2026-12-26

### Changed

- The teleprompter now controls listening directly: opening the prompt turns
  microphone listening off, and clicking × to close it turns listening back on
  automatically. There is no text-comparison fallback.

## [1.3.25] - 2026-12-26

### Changed

- Teleprompter protection is now state-based instead of comparing spoken
  text with the prompt. While the prompt is visible, all speech is held back
  from the brain; clicking × or saying “关闭提词 / 收起提词” resumes commands.

## [1.3.24] - 2026-12-26

### Added

- The local Ollama cerebellum now generates the live-stream teleprompter
  script from the actual task, using a live-host style with three parts:
  what the host is asking AI to do, how AI will do it, and a task-specific
  praise of AI technology. The overlay shows a fast fallback first, then
  replaces it with the generated script.

## [1.3.23] - 2026-12-26

### Added

- Teleprompter reading detection: while the floating prompt is visible, an
  utterance that closely matches the prompt or contains its reading markers
  is ignored instead of being sent as a voice command. A separate genuine
  command still reaches the brain.

## [1.3.22] - 2026-12-26

### Changed

- Removed the 45-second auto-hide timer from the teleprompter overlay. It
  now stays visible until the host clicks × or the next command updates it.

## [1.3.21] - 2026-12-26

### Changed

- The teleprompter's final AI-praise sentence is no longer fixed. It is
  chosen by task type and includes the actual task text, so customer,
  coding, welding/NX, search, and general tasks each get a different line.

## [1.3.20] - 2026-12-26

### Added

- Replaced the disabled eye-progress feature with a live-stream teleprompter
  overlay. On each voice command handed to DSH, a borderless topmost window
  shows: what the host is asking AI to do, how AI will do it, and a sentence
  praising how fast AI technology changes. The window is visual only, is not
  spoken by TTS, can be dragged or dismissed, and hides after 45 seconds.

## [1.3.19] - 2026-12-26

### Changed

- Disabled automatic eye progress by default: the backend no longer starts
  the visual progress monitor or speaks progress during DSH tasks. The
  implementation is kept for a future replacement feature; the old
  environment switch still re-enables it explicitly.

## [1.3.18] - 2026-12-26

### Fixed

- Fixed the streaming final chunk offset. `_finish_stream_current` reset the
  processed-audio offset before calculating the tail, so the final tail was
  the entire utterance. This appended a second complete transcript to the
  incremental text and made the final ASR take as long as a full re-run.
  The final chunk now starts exactly after the last recognized incremental
  chunk.

## [1.3.17] - 2026-12-26

### Changed

- Streaming ASR now cuts 8-second chunks at energy valleys using the same
  splitter as the offline ASR path, with no overlapping slices. Chunk text is
  concatenated in order, eliminating boundary repetitions without the slow
  full-utterance re-recognition added in 1.3.16. The final full check is off
  by default again, so the last tail is the only audio recognized after
  silence.

## [1.3.16] - 2026-12-26

### Changed

- Streaming ASR now performs a final full-utterance recognition check
  after the incremental slices finish. The assembled slice text was still
  repeating words at 8-second boundaries, so the complete utterance is
  re-recognized for the text actually handed to the brain. Incremental
  recognition and brain-side assembly still run while speech is active.

## [1.3.15] - 2026-12-26

### Changed

- Streaming ASR slice size increased from 2 seconds to 8 seconds, with a
  1-second overlap. The 2-second slices were too short for the offline
  Paraformer model and produced repeated boundary text after assembly.

## [1.3.14] - 2026-12-26

### Changed

- Hand the recognized command to DSH before generating/waiting for the
  pre-action acknowledgement. The acknowledgement is still produced and
  spoken afterward, but it no longer delays the brain handoff; it is skipped
  if the final reply already arrived.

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

[1.3.78]: https://github.com/hzhfjfj/sky-dive-dsh-no-wake/releases/tag/v1.3.78
[1.3.77]: https://github.com/hzhfjfj/sky-dive-dsh-no-wake/releases/tag/v1.3.77
[1.3.76]: https://github.com/hzhfjfj/sky-dive-dsh-no-wake/releases/tag/v1.3.76
[1.3.75]: https://github.com/hzhfjfj/sky-dive-dsh-no-wake/releases/tag/v1.3.75
[1.3.74]: https://github.com/hzhfjfj/sky-dive-dsh-no-wake/releases/tag/v1.3.74
[1.3.73]: https://github.com/hzhfjfj/sky-dive-dsh-no-wake/releases/tag/v1.3.73
[1.3.72]: https://github.com/hzhfjfj/sky-dive-dsh-no-wake/releases/tag/v1.3.72
[1.3.71]: https://github.com/hzhfjfj/sky-dive-dsh-no-wake/releases/tag/v1.3.71
[1.3.70]: https://github.com/hzhfjfj/sky-dive-dsh-no-wake/releases/tag/v1.3.70
[1.3.69]: https://github.com/hzhfjfj/sky-dive-dsh-no-wake/releases/tag/v1.3.69
[1.3.68]: https://github.com/hzhfjfj/sky-dive-dsh-no-wake/releases/tag/v1.3.68
[1.3.67]: https://github.com/hzhfjfj/sky-dive-dsh-no-wake/releases/tag/v1.3.67
[1.3.66]: https://github.com/hzhfjfj/sky-dive-dsh-no-wake/releases/tag/v1.3.66
[1.3.65]: https://github.com/hzhfjfj/sky-dive-dsh-no-wake/releases/tag/v1.3.65
[1.3.64]: https://github.com/hzhfjfj/sky-dive-dsh-no-wake/releases/tag/v1.3.64
[1.3.63]: https://github.com/hzhfjfj/sky-dive-dsh-no-wake/releases/tag/v1.3.63
[1.3.62]: https://github.com/hzhfjfj/sky-dive-dsh-no-wake/releases/tag/v1.3.62
[1.3.61]: https://github.com/hzhfjfj/sky-dive-dsh-no-wake/releases/tag/v1.3.61
[1.3.60]: https://github.com/hzhfjfj/sky-dive-dsh-no-wake/releases/tag/v1.3.60
[1.3.59]: https://github.com/hzhfjfj/sky-dive-dsh-no-wake/releases/tag/v1.3.59
[1.3.58]: https://github.com/hzhfjfj/sky-dive-dsh-no-wake/releases/tag/v1.3.58
[1.3.57]: https://github.com/hzhfjfj/sky-dive-dsh-no-wake/releases/tag/v1.3.57
[1.3.56]: https://github.com/hzhfjfj/sky-dive-dsh-no-wake/releases/tag/v1.3.56
[1.3.55]: https://github.com/hzhfjfj/sky-dive-dsh-no-wake/releases/tag/v1.3.55
[1.3.54]: https://github.com/hzhfjfj/sky-dive-dsh-no-wake/releases/tag/v1.3.54
[1.3.53]: https://github.com/hzhfjfj/sky-dive-dsh-no-wake/releases/tag/v1.3.53
[1.3.52]: https://github.com/hzhfjfj/sky-dive-dsh-no-wake/releases/tag/v1.3.52
[1.3.51]: https://github.com/hzhfjfj/sky-dive-dsh-no-wake/releases/tag/v1.3.51
[1.3.50]: https://github.com/hzhfjfj/sky-dive-dsh-no-wake/releases/tag/v1.3.50
[1.3.49]: https://github.com/hzhfjfj/sky-dive-dsh-no-wake/releases/tag/v1.3.49
[1.3.48]: https://github.com/hzhfjfj/sky-dive-dsh-no-wake/releases/tag/v1.3.48
[1.3.47]: https://github.com/hzhfjfj/sky-dive-dsh-no-wake/releases/tag/v1.3.47
[1.3.46]: https://github.com/hzhfjfj/sky-dive-dsh-no-wake/releases/tag/v1.3.46
[1.3.45]: https://github.com/hzhfjfj/sky-dive-dsh-no-wake/releases/tag/v1.3.45
[1.3.44]: https://github.com/hzhfjfj/sky-dive-dsh-no-wake/releases/tag/v1.3.44
[1.3.43]: https://github.com/hzhfjfj/sky-dive-dsh-no-wake/releases/tag/v1.3.43
[1.3.42]: https://github.com/hzhfjfj/sky-dive-dsh-no-wake/releases/tag/v1.3.42
[1.3.41]: https://github.com/hzhfjfj/sky-dive-dsh-no-wake/releases/tag/v1.3.41
[1.3.40]: https://github.com/hzhfjfj/sky-dive-dsh-no-wake/releases/tag/v1.3.40
[1.3.39]: https://github.com/hzhfjfj/sky-dive-dsh-no-wake/releases/tag/v1.3.39
[1.3.38]: https://github.com/hzhfjfj/sky-dive-dsh-no-wake/releases/tag/v1.3.38
[1.3.37]: https://github.com/hzhfjfj/sky-dive-dsh-no-wake/releases/tag/v1.3.37
[1.3.36]: https://github.com/hzhfjfj/sky-dive-dsh-no-wake/releases/tag/v1.3.36
[1.3.35]: https://github.com/hzhfjfj/sky-dive-dsh-no-wake/releases/tag/v1.3.35
[1.3.34]: https://github.com/hzhfjfj/sky-dive-dsh-no-wake/releases/tag/v1.3.34
[1.3.33]: https://github.com/hzhfjfj/sky-dive-dsh-no-wake/releases/tag/v1.3.33
[1.3.32]: https://github.com/hzhfjfj/sky-dive-dsh-no-wake/releases/tag/v1.3.32
[1.3.31]: https://github.com/hzhfjfj/sky-dive-dsh-no-wake/releases/tag/v1.3.31
[1.3.30]: https://github.com/hzhfjfj/sky-dive-dsh-no-wake/releases/tag/v1.3.30
[1.3.29]: https://github.com/hzhfjfj/sky-dive-dsh-no-wake/releases/tag/v1.3.29
[1.3.28]: https://github.com/hzhfjfj/sky-dive-dsh-no-wake/releases/tag/v1.3.28
[1.3.27]: https://github.com/hzhfjfj/sky-dive-dsh-no-wake/releases/tag/v1.3.27
[1.3.26]: https://github.com/hzhfjfj/sky-dive-dsh-no-wake/releases/tag/v1.3.26
[1.3.25]: https://github.com/hzhfjfj/sky-dive-dsh-no-wake/releases/tag/v1.3.25
[1.3.24]: https://github.com/hzhfjfj/sky-dive-dsh-no-wake/releases/tag/v1.3.24
[1.3.23]: https://github.com/hzhfjfj/sky-dive-dsh-no-wake/releases/tag/v1.3.23
[1.3.22]: https://github.com/hzhfjfj/sky-dive-dsh-no-wake/releases/tag/v1.3.22
[1.3.21]: https://github.com/hzhfjfj/sky-dive-dsh-no-wake/releases/tag/v1.3.21
[1.3.20]: https://github.com/hzhfjfj/sky-dive-dsh-no-wake/releases/tag/v1.3.20
[1.3.19]: https://github.com/hzhfjfj/sky-dive-dsh-no-wake/releases/tag/v1.3.19
[1.3.18]: https://github.com/hzhfjfj/sky-dive-dsh-no-wake/releases/tag/v1.3.18
[1.3.17]: https://github.com/hzhfjfj/sky-dive-dsh-no-wake/releases/tag/v1.3.17
[1.3.16]: https://github.com/hzhfjfj/sky-dive-dsh-no-wake/releases/tag/v1.3.16
[1.3.15]: https://github.com/hzhfjfj/sky-dive-dsh-no-wake/releases/tag/v1.3.15
[1.3.14]: https://github.com/hzhfjfj/sky-dive-dsh-no-wake/releases/tag/v1.3.14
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
