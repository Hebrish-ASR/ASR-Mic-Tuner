---
name: create-asr-preset
description: Build and save an ASR effects-chain preset for one specific microphone in ASR Mic Tuner, chosen by real speech-recognition results - set the gain, have the user read known sentences through each candidate chain, record the raw mic and ASR Mic at the same time, play takes back, transcribe both, score word error rate, then bind and save the winner for that mic. Use on "make an ASR preset for this mic", "which effects chain is best for my headset", "tune ASR Mic for this microphone", "find the best chain for dictation on this mic", "compare chains by WER". Do NOT use just to set gain (tune-microphone) or to score mic hardware (benchmark-microphone).
---

# Create an ASR preset for one microphone (ASR Mic Tuner)

**Access:** anyone with ASR Mic Tuner installed (skill `install-asr-mic-tuner`), PipeWire
(`pw-record`, `pw-play`), and one transcription route (step 5). Interactive: the user reads
aloud and listens; never run it unattended.

**Needs ASR Mic Tuner with `--chains` and `--bind-chain` (v3.4 and later; check
`asr-mic-tuner --help | grep -- --bind-chain`).** Without them, tell the user to update the
app, or to bind each chain by hand in ASR Effects, and stop.

Reference in https://github.com/Hebrish-ASR/ASR-Mic-Tuner: `docs/asr-mic.md` (ASR Mic),
`docs/effects.md` (effects and templates), `docs/quick-tune.md` (gain), `docs/mics.md`
(mic notes), `asrmictuner/engine.py` (`TEMPLATES`, `DEFAULT_CHAINS`). CLI: `asr-mic-tuner`, or
`python3 -m asrmictuner` from a source checkout. JSON on stdout, progress on stderr.

The idea: the same reading goes into the raw mic and into ASR Mic (the mic through the
chain) at once, so for every take the raw track is a control. A chain is good if the
processed transcript has fewer errors than the raw one of the same take, and fewer than
the other chains on the same text.

## 0. Working folder and script path

```bash
WORK=$(mktemp -d -t asr-preset.XXXXXX); echo "$WORK"
WER="${CLAUDE_PLUGIN_ROOT:-}/skills/create-asr-preset/scripts/wer.py"
```

If `CLAUDE_PLUGIN_ROOT` is unset, clone https://github.com/Hebrish-ASR/ASR-Mic-Tuner and use
`skills/create-asr-preset/scripts/wer.py` inside it. It is standard-library Python; run it
with `python3 -I "$WER" ...`.

## 1. Identify the mic, and confirm it

```bash
asr-mic-tuner --mics --json      # known mics: name, about, connected, default, benchmarks
asr-mic-tuner --list --json      # live devices: "name" (PipeWire node name), "mic_key", "description", gain
```

Show the connected candidates (display name, `description`, connection) and ask the user
which mic this preset is for. Note both:

- `KEY`: its `mic_key` (for `--device` on `--bind-chain`, `--annotate`, `--benchmark`);
- `NODE`: its node `name` from `--list`, e.g. `alsa_input.usb-...-00.mono-fallback`
  (for `pw-record --target`, and for `--tune --device`, see step 2).

The preset is bound to this mic **and its current port** (e.g. "Internal Microphone" vs
"Headset Microphone" on the same codec). Say which port it is if the mic has several.

## 2. Set the gain first

Chains are judged at the gain the mic will really run at. Tell the user: "Talk normally at
your dictation distance for about 30 seconds, starting now, and keep going until I say
stop (up to 45 s)." Then:

```bash
asr-mic-tuner --tune --device "$NODE" --place "<room>"
```

`--device` takes the node name, the mic key or a unique key prefix (v3.4; earlier versions
matched node names only and silently fell back to the first hardware mic). Check that the
JSON's `device` equals `$NODE`. `ok: false` (exit 2) means too
little speech: ask again. A mic with no analog gain control (Bluetooth, some USB) cannot be
tuned; say so and go on. Details: skill `tune-microphone`.

## 3. Pick the test text

One passage of 2 to 4 sentences (about 10 to 20 s of reading), **the same for every
chain**, so chains are comparable. Either a passage from the app (written to trip ASR:
plosives, sibilants, numbers, names, soft endings):

```bash
PYTHONPATH=/usr/lib/asr-mic-tuner python3 -c 'from asrmictuner.passages import PASSAGES
for pid, title, secs, text in PASSAGES: print(pid, secs, "|", text)'
```

(`30-notes` or `30-shopping` read in about 30 s; use 2 or 3 of their sentences), or these:

1. "Peter packed six crisp biscuits and a bottle of sparkling water for the trip to Basel."
2. "Please book the dentist for Thursday the fourteenth at half past three, or Friday at nine."
3. "Sasha's sister said she'd send the spreadsheet to Szymon by Tuesday afternoon."
4. "The quick check showed forty-two percent of the parcels from Kraków arrived damaged."

Write the exact text to `$WORK/ref.txt`. Ask the user to read **exactly** that, at their
normal pace and distance. Numbers: if the recogniser writes digits, its "14th" against the
reference "fourteenth" counts as an error for every take equally; that is fine for
comparing, but say so if it dominates the WER.

## 4. Candidates, then one take per candidate

```bash
asr-mic-tuner --chains --json          # {"chains": [...], "templates": [...], "default_chain": "...", "bindings": {...}}
asr-mic-tuner --asr-mic-status         # {"state", "source", "noise_reduction", "device"}
```

Note the mic's current binding (`bindings`) and `noise_reduction`, to restore them if the
user keeps nothing. Candidates, in this order (templates from `engine.TEMPLATES`):

1. `None`: ASR Mic carries the mic as it is, folded to mono. The baseline.
2. `Simple clean-up`: high-pass, low-pass, auto gain, limiter. PipeWire built-ins only.
3. `Dictation standard, low CPU`: high-pass, RNNoise, auto gain, limiter.
4. `Noisy room, low CPU`: adds a gentle gate, RNNoise.
5. `Dictation standard` (DeepFilterNet), only if
   `~/.local/share/asr-mic-tuner/plugins/libdeep_filter_ladspa.so` exists. About a third of a
   laptop core.

Also offer any chain the user already saved (`chains`). RNNoise templates need
`~/.local/share/asr-mic-tuner/plugins/librnnoise_ladspa.so`; if missing, the effect is
**skipped** silently (step 4c shows it). Ask the user to press **Get** in ASR Effects first,
or drop those candidates. Ask the user whether to run all of them or a subset (about a minute
per chain).

**Quick noise reduction must be off during the test.** It lays RNNoise or DeepFilterNet over
*every* chain, including `None`. If `noise_reduction` is not `off`:

```bash
asr-mic-tuner --asr-mic-on --noise off
```

For each candidate `CHAIN` (use a short slug `S` for file names):

**a. Bind it** (saves the template as a chain if missing, binds it to this mic and port, turns
ASR Mic on):

```bash
asr-mic-tuner --bind-chain "$CHAIN" --device "$KEY"
# {"ok": true, "chain": "...", "device": "...", "port": "...", "asr_mic": "<state>"}
```

**b. Wait until ASR Mic runs this chain on this mic.** `--asr-mic-status` says `active` as
soon as the node exists, even while the supervisor (polls every 3 s) is still about to restart
with the new chain, so also check its state file:

```bash
for i in $(seq 20); do
  st=$(asr-mic-tuner --asr-mic-status)
  python3 - "$st" "$CHAIN" "$NODE" <<'PY' && break
import json, os, sys
st, chain, node = json.loads(sys.argv[1]), sys.argv[2], sys.argv[3]
f = json.load(open(os.path.expanduser("~/.config/asr-mic-tuner/asr-mic-state.json")))
ok = st["state"] == "active" and f.get("chain") == chain and f.get("device") == node
print(st["state"], f.get("chain"), f.get("device"), "skipped:", f.get("skipped"))
sys.exit(0 if ok else 1)
PY
  sleep 1
done
```

The supervisor rewrites the state file only when the rendered PipeWire config changes, so
if two chains have identical effects (e.g. a `--save-as` copy, or a chain whose only
non-built-in effect is skipped), `chain` keeps the old name: if the loop times out with
`active` and the right `device`, compare the effects and go on.

`--bind-chain` (v3.4) also sets Fed by to this mic when ASR Mic would otherwise carry another
(its JSON `fed_by`). If `device` in the state file is another mic, ASR Mic is fed by something else: the
"Fed by" choice in ASR Effects, else the hardware behind the **system default input**. Ask the
user to make this mic the default input (or pick it under Fed by) and retry; never record
anything else.

**c. Skipped effects.** If `skipped` is not empty, a plugin is missing, so this take is not
the chain it claims to be. Note it in the table or skip the chain.

**d. Record raw and processed at once.** Tell the user: "When I say go, wait one second,
then read the text. Stay quiet afterwards until I say done." `SECS` = reading time + 4.

```bash
SECS=20
timeout -s INT "$SECS" pw-record --target "$NODE" --rate 16000 --channels 1 --format s16 "$WORK/$S.raw.wav" &
timeout -s INT "$SECS" pw-record --target asr-mic-tuner.asr-mic --rate 16000 --channels 1 --format s16 "$WORK/$S.asr.wav" &
echo go; wait; echo done
ls -l "$WORK/$S".*.wav
```

`asr-mic-tuner.asr-mic` is ASR Mic's node name (`core.ASR_MIC_NODE`). At 16 kHz mono s16
a 20 s take is about 640 KB; a file of a few KB means that stream got no audio. 16 kHz mono is what recognisers resample to anyway (`docs/quick-tune.md`);
`--rate 48000` also works. Auto gain chains (`autogain`, 30 s loudness history) start fresh
after each rebind and drift up in long silence: if a processed take is loud or clipped in its
first words, take it again rather than blaming the chain.

**e. Play the processed take back** and ask for a one-line impression (muffled, pumping,
robotic, hissy, clean):

```bash
pw-play "$WORK/$S.asr.wav"      # pw-play "$WORK/$S.raw.wav" for comparison if asked
```

## 5. Transcribe (choose the route with the user once)

Ask which route to use; offer only what is available:

- **(a) A transcription tool already in this session**: an MCP tool or skill that takes an
  audio file. Use the same one for every file.
- **(b) The Hebrish desktop app's local API** (https://hebrish.app), on this computer, no key,
  nothing leaves the machine. Check `curl -s http://127.0.0.1:8723/health` reports
  `"status": "ok"`; if not, see the `transcribe-with-hebrish` skill
  (https://github.com/Hebrish-ASR/Hebrish-Agent-Skills). Then:
  ```bash
  curl -s http://127.0.0.1:8723/v1/audio/transcriptions -F file=@"$WORK/$S.raw.wav" -F response_format=text > "$WORK/$S.raw.txt"
  ```
- **(c) Any OpenAI-compatible `/audio/transcriptions` endpoint** with a key already in the
  environment. Ask for the base URL, the model name and the variable holding the key (e.g.
  `OPENAI_API_KEY`, base `https://api.openai.com/v1`, model `whisper-1` or
  `gpt-4o-transcribe`):
  ```bash
  curl -s "$BASE_URL/audio/transcriptions" -H "Authorization: Bearer $API_KEY" \
    -F file=@"$WORK/$S.raw.wav" -F model="$MODEL" -F response_format=text > "$WORK/$S.raw.txt"
  ```
  Before the first upload, say: "This sends the recordings (about N × 20 s of your voice) to
  <provider>. Cost is a fraction of a cent at per-minute pricing." Wait for a yes.

Do not install or run a local ASR model (Whisper and the like) for this: it is heavy, and
the point is to judge with the recogniser the user dictates with. Prefer that recogniser if
it is one of the routes above. Transcribe every take's `raw` and `asr` file with the same
route and model, and check no `.txt` is empty or an error object.

## 6. Score, compare, recommend

```bash
for S in <slugs>; do
  python3 -I "$WER" --ref-file "$WORK/ref.txt" --hyp-file "$WORK/$S.raw.txt" --hyp-file "$WORK/$S.asr.txt"
done
```

Each prints `wer` (0.0 = perfect), substitutions, deletions, insertions. Table:

| Chain | WER raw | WER processed | Δ (proc − raw) | Errors (processed) | Skipped | Listening note |
|---|---|---|---|---|---|---|

Rank by processed WER, then by Δ (negative = the chain helped on that same reading), then by
the listening note and CPU (RNNoise ~5 % of a core, DeepFilterNet ~34 %, built-ins ~0).
With a few words per take, 1 word is several WER points: call differences of one word a tie,
and prefer the simpler, cheaper chain on a tie (`None` or `Simple clean-up`). Deletions that
grow with a chain point at a gate cutting soft words. If two chains are close, offer a second
take of each with another passage before deciding.

Recommend one, in a sentence, with the reason.

## 7. Save the preset (on the user's yes)

```bash
asr-mic-tuner --bind-chain "<winning chain>" --device "$KEY" --save-as "<Mic name> ASR preset"
```

`--save-as` saves a copy of the chain under the new name and binds that copy to this mic and
port, so later edits to the template or a shared chain do not change this mic. `<Mic name>`
is the display name from `--mics` (e.g. "Acer OHW325"). Confirm with
`asr-mic-tuner --chains --json` (`bindings` shows the new name for this mic and port). The
state file may still name the template, because the copy renders the same config (step 4b).

Restore the quick noise reduction if you turned it off and the winner has no denoiser of its
own; if the winner already includes one, leave it `off` (the overlay would replace it) and say
so. If the user keeps nothing, re-bind what was bound before (step 4), or
`--bind-chain default --device "$KEY"` for the app's automatic default.

Record the result in the mic's notes (append to existing notes: read `about.notes` from
`--mics --json` first, since `--mic-notes` replaces the field):

```bash
asr-mic-tuner --annotate --device "$KEY" --mic-notes "<existing notes> | ASR preset <YYYY-MM-DD>: '<chain>' bound on port '<port>'. WER raw/processed on a <N>-word passage via <route/model>: None x/x, Simple clean-up x/x, ... Chosen for <reason>."
```

## 8. Clean up

Ask whether to keep the recordings (they are the user's voice); by default delete them:

```bash
rm -rf "$WORK"
```

Report: the mic and port, the gain set in step 2, the table, the chain saved and bound, and
anything skipped (missing plugins, a route that failed).
