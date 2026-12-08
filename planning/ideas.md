# Ideas backlog

Dated 2026-11-21 unless noted. Ideas move into `sprints.md` when they are scheduled.

## Open

- **Mic fingerprint** (vendor/product ID, serial, codec, machine) as the key for
  everything. See `explorations/mic-identity.md`. → Sprint 1.
- **Portable per-mic profile files**, then sync via a private Git repo, later any
  synced folder or cloud. See `explorations/profile-store.md`. → Sprints 1–2.
- **Separate ASR Mic gain** from the hardware gain. See `explorations/asr-mic-gain.md`. → Sprint 3.
- **16 kHz ASR Mic option** to match local recognisers. See `explorations/asr-format.md`. → Sprint 3.
- **Accuracy (WER) harness** to choose effects and chains on evidence. See
  `explorations/effects-for-asr.md`. → Sprint 4.
- **Starter presets** borrowed from published mic chains (values only, with attribution),
  validated by the harness. See `explorations/preset-sources.md`. → Sprint 5.
- **Echo cancellation** (PipeWire WebRTC) for dictating while audio plays. → Sprint 5.
- **Dereverberation** for internal laptop mics. Needs a backend search first.
- **Chain in the profile**: a profile carries its whole chain, not just the noise
  mode (named as the next step in `docs/quick-tune.md`).
- **Fleet view**: list every mic known across machines (from the profile repo), with
  when and where each was last tuned.
- **Silero VAD in the chain** (2026-12-08): PipeWire 1.6.2 ships `libspa-filter-graph-plugin-onnx.so`
  (confirmed on the reference laptop, with libonnxruntime 1.23), and `module-filter-chain.c`
  documents Silero VAD as its example (`blocksize 512`, `retain 64`, state fed back with
  `tensor:stateN`, speech probability out on `control:speech`). Silero takes only 8 or 16 kHz,
  so it fits a chain running at a 16 kHz *Match ASR model* rate. Open (assumed, not tested):
  whether a filter-graph link can take that control output into a gain stage to gate audio
  (the auto gain already links `ebur128` control outputs to `clamp`/`linear`, so likely), and
  pre-roll so word onsets are not clipped. Same "two VADs" caution as the RNNoise gate.
- **Per-app hint**: detect which app is recording from the raw mic while a dictation
  app is known, and suggest pointing it at ASR Mic instead.

## Parked

- Cloud service of our own for sync: a synced folder or Git repo covers one user; revisit if others ask.

## Rejected

- Output/playback processing, music EQ: out of scope (see `CLAUDE.md`).
- "Nicer sounding" effects (de-esser, exciter, reverb): no ASR benefit.
