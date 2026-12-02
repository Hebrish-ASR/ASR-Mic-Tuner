# ASR Mic: the processed microphone as its own input

**ASR Mic** is an input that carries your microphone through its ASR effects chain.
Your raw microphone stays the system default and is never altered. Point only your
dictation or transcription app at "ASR Mic". Calls, recorders and everything else
keep getting the raw signal.

```
hardware mic ──► [mono fold → high-pass → … → limiter] ──► ASR Mic (mono, 48 kHz) ──► dictation app
     │
     └──► default input: calls, recorders, everything else (raw, unprocessed)
```

Turn it on in **ASR Effects → ASR Mic → Create ASR Mic**, or let **Quick setup**
turn it on. Code: `asrmictuner/asrmic.py` (supervisor and unit) and
`asrmictuner/engine.py` (the chain). The effects themselves are described in
`docs/effects.md`.

## Using it with Hebrish

ASR Mic Tuner is a companion app to [Hebrish](https://hebrish.app), and works the same
with any other dictation app. Because the raw mic stays the system default, a dictation
app on *System default* (or on a mic picked by name) does **not** get ASR Mic: it has to
be chosen in that app.

For Hebrish (since v3.5, with Hebrish desktop 1.053 or later), one step:

- **Use in Hebrish** on the Set up tab (step 3), or **Use ASR Mic in Hebrish** in the
  tray menu, or `asr-mic-tuner --use-in-hebrish`.

That runs `hebrish --use-asr-mic`, which switches the running Hebrish (or its saved
settings, if it isn't running) to ASR Mic and prints its JSON answer; the switching logic
lives only in Hebrish. From Hebrish itself: when ASR Mic is running and Hebrish uses
another input, its Dictate tab and tray **Microphone** menu say so, with **Use ASR Mic**
one click away. With an older Hebrish, pick **ASR Mic** in its tray → **Microphone** by
hand (the button says so). The raw mic stays the system default for everything else.

Why it matters (2026-12-02): with ASR Mic running but Hebrish still pinned to the raw
internal mic (PipeWire volume 20%), every take bypassed the clean-up chain and auto gain,
with nothing on screen to say so.

## Command line (v3.2)

For scripts, agents and companion apps; each prints one JSON object.

- `asr-mic-tuner --asr-mic-on [--noise off|light|strong]`: create and enable ASR Mic,
  as **Create ASR Mic** does; `--noise` sets the noise reduction first (light = RNNoise,
  strong = DeepFilterNet). Prints `{"ok": true, "state": "starting", "message": "..."}`,
  exit 0, or `"ok": false` and exit 1. If the chosen denoiser's plugin is not installed,
  the message says so: ASR Mic then runs without it until you press **Get** in ASR Effects.
- `asr-mic-tuner --asr-mic-off`: disable and remove it, same JSON.
- `asr-mic-tuner --use-in-hebrish` (v3.5): run `hebrish --use-asr-mic` and print its
  answer, `{"ok": true, "device": "asr-mic-tuner.asr-mic", "message": "...", "running":
  true|false}`; `"ok": false` and exit 1 when Hebrish is missing, too old (no
  `--use-asr-mic` in its `--help`), or ASR Mic isn't running.
- `asr-mic-tuner --asr-mic-status`: `{"state": "off|paused|starting|active",
  "source": "asr-mic-tuner.asr-mic", "noise_reduction": "off|light|strong",
  "device": "<description of the mic feeding it, or null>"}`.

The CLI writes `settings.json` atomically (temp file and rename, mode 0600). The
supervisor reads the file every 3 s, so a new noise mode takes effect within seconds.
A running window or tray keeps its settings in memory: since v3.2 it checks the file
every 2 s, takes any key another process changed, and merges again before each of its
own saves, so it never writes back the value the CLI just replaced. Before v3.2 the
tray's next save of any setting overwrote outside changes.

## How it works

- A systemd **user** unit, `~/.config/systemd/user/asr-mic-tuner-asr-mic.service`
  (`WantedBy=pipewire.service`), runs `asr-mic-tuner --asr-mic`.
- Every 3 s that supervisor picks the microphone that feeds ASR Mic. That is the one
  chosen under *Fed by*, or else the hardware behind the default input. It then
  loads the chain bound to that mic and port and renders a PipeWire filter-chain
  config to `~/.config/asr-mic-tuner/asr-mic-chain.conf`. It keeps exactly one
  `pipewire -c <that file>` process running, and restarts it when the config text
  changes: a different mic, chain, setting, bypass, or a newly installed plugin.
  A restart takes about a second.
- Capture node `asr-mic-tuner.asr-mic-capture`: `target.object=<mic>`,
  `node.passive=true`, `node.dont-fallback=true`. Being passive, it does not keep the
  mic open, so Plasma's in-use indicator lights only when something actually
  records from ASR Mic. With `dont-fallback`, an unplugged mic never turns into
  another mic.
- Output node `asr-mic-tuner.asr-mic`, "ASR Mic": `media.class=Audio/Source`, mono,
  48 kHz (RNNoise and DeepFilterNet both require 48 kHz).
- The supervisor writes what it is running to
  `~/.config/asr-mic-tuner/asr-mic-state.json`: the device, the chain, the bypass
  state, and any effects skipped because a plugin is missing. The tab shows this.

## Turning it off for a while

- **Pause** (ASR Effects) or **ASR Mic running** (tray menu) stops the unit for now,
  for a call for example. It stays enabled, so it starts again at the next login,
  or when you resume it.
- **Bypass effects** keeps ASR Mic but passes the plain mic (folded to mono), for
  A/B comparison.
- Unticking **Create ASR Mic** disables and deletes the unit. Nothing else is touched.

## Names

Node names start with `asr-mic-tuner.` deliberately:
- The quiet-mic alert and the auto gain recognise ASR Mic's own passive capture and
  do not treat it as "someone is dictating".
- An app recording from ASR Mic is attributed to the mic that feeds it
  (`core.recording_clients` walks `pw-link` back from the capture node).
- The older sibling project `dictamic` creates a source named `asr_mic`. These
  names never collide with it.

Keep the raw microphone as the system default and choose ASR Mic per app.

## Two VADs are worse than one

The chain can include a voice-activity gate (ASR Effects → "⚠ Voice activity gate").
Most transcription apps already run their own VAD. Two in series clip word starts and
drop quiet words. Add one only if your app has none, then run a mic test: **dropouts**
in the result mean the gate is cutting speech.

## Default chain and chain CLI (v3.4, 2026-11-30)

- A mic with no binding gets `engine.default_chain()` (see `docs/set-up.md`); the state
  file and `--asr-mic-status` report the chain actually running (`"chain"`).
- `asr-mic-tuner --chains` prints JSON: `chains` (saved), `templates`, `default_chain`,
  `bindings` (`{mic_key: {port: chain}}`).
- `asr-mic-tuner --bind-chain NAME [--device KEY] [--save-as NEW]` binds a saved chain,
  a template (saved as a chain on first use) or `default` to the mic on its current port,
  turns ASR Mic on, prints `{"ok", "chain", "device", "port", "asr_mic"}`. `--save-as`
  saves a copy under a new name first (for per-mic presets made by the Claude Code
  plugin's `create-asr-preset` skill).
