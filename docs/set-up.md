# Set up tab (v3.4, 2026-11-30)

The first tab, and the one-screen path for most people. Code: `asrmictuner/setup.py`
(`SetupPage`, `default_chain`), wired in `window.py`; the tray's "Open ASR Mic Tuner"
and the app's first show open it (`show_window("setup")`).

## Why it exists

Feedback from the maintainer on v3.3 (2026-11-30): the tool was hard to read. The
Monitor tab's "Too quiet — raise the gain" headline, the separate Calibrate button and
the ASR Effects tab ("Quick setup", "Customise the chain") left it unclear what to
press, whether a chain such as "Dictation standard" was applied, and what had been
saved for a mic. The asked-for workflow: read a given text aloud, have the gain raised
a bit at a time while speaking, be told "the level is good", save it per mic so it can
be rolled back to instantly, and turn on a virtual mic with a sane default chain.

## The three steps

1. **Saved level for this microphone.** Shows the active profile for the mic and port
   (`Session.active_profile`, its `db` or `soft_percent`, and the tune date) and a
   **Restore** button (`Session.apply_preset`). Restoring on plug-in or default change
   already happens through `follow_default` (see `quick-tune.md`); the tab says so.
2. **Set the level.** Shows a reading passage from `passages.py` ("Different text"
   cycles them). On Start it listens; every `STEP_S` = 4 s it takes the 95th-percentile
   speech peak of that window (blocks above max(−50 dBFS, noise + 12 dB), at least
   `MIN_SPEECH_BLOCKS` = 30 of them, else "Keep reading aloud…"), and:
   - any clipped run: gain −3 dB;
   - peaks below −18 dBFS: gain up by min(target − peak, 3 dB);
   - peaks above −10 dBFS: gain down by at most 3 dB;
   - in band: counts a good window. `GOOD_WINDOWS` = 2 in a row → "Level is good",
     saved with `Session.save_profile(place)` (place = the header's location, else the
     active profile name, else "Default"), which also makes it the remembered gain.
   A step finer than the hardware curve takes one notch. At the end of the control's
   range it stops and says to move closer/back. Gives up after 150 s.
   Unlike Quick tune (one 30 s listen, one jump) this moves gradually while you talk.
3. **Virtual microphone (ASR Mic).** States in words whether ASR Mic is on and which
   chain is bound to this mic, or that none is (passthrough). The button binds
   `default_chain()` to the mic and port and turns ASR Mic on if it was off.
   `default_chain()` picks the first of "Dictation standard, low CPU" (high-pass,
   RNNoise, auto gain, limiter), "Simple clean-up", "Level only", "None" whose plugins
   are all present (`engine.backend_ready`).

## Tabs after v3.4

Set up · Meter (was Monitor) · Measure · History · Profiles · ASR Effects · Settings.
The others are unchanged and are the advanced view.

## Confirmed / assumed

- Confirmed 2026-11-30 (offscreen Qt, laptop internal mic): the page builds, reads the
  gain (+18.00 dB), the saved profile (+15.75 dB) and the ASR Mic state (on, no chain
  bound for that mic); `default_chain()` returned "Dictation standard, low CPU".
- Assumed, not yet tried with a voice: the step loop converging in practice.
