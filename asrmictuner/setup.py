"""Set up tab: the one-screen path for most people (v3.4).

Three steps, top to bottom:

1. **Saved level.** If this microphone has been tuned before, its saved level
   is shown with a Restore button (`Session.apply_preset` on the active profile).
2. **Set the level.** A guided level-set: the user reads a passage aloud; every
   STEP_S seconds the speech peaks are judged and the gain is nudged at most
   MAX_STEP_DB toward the target, so the level climbs (or falls) gradually while
   the user keeps reading. Once GOOD_WINDOWS windows in a row land in the target
   band with no clipping, it says "Level is good" and saves the level as this
   mic's profile (`Session.save_profile`), which is what is restored the next
   time the mic is plugged in or picked.
3. **Virtual microphone.** Turns ASR Mic on with a sane default clean-up chain
   bound to this mic (`default_chain`), and says in plain words whether a chain
   is applied and which.

Everything else (meter details, measurements, chain editor) stays in the other
tabs, now labelled as advanced.
"""

import time

from PyQt6.QtCore import QTimer
from PyQt6.QtWidgets import (
    QGroupBox, QHBoxLayout, QLabel, QProgressBar, QPushButton, QVBoxLayout, QWidget,
)

from . import asrmic, engine
from .core import (
    SPEECH_GATE_FLOOR_DB, SPEECH_GATE_OVER_NOISE_DB, TARGET_HI_DB, TARGET_LO_DB,
    fmt_gain, percentile, target_peak_db,
)
from .passages import PASSAGES
from .qtutil import wrap_label

STEP_S = 4.0            # judge the level this often while the user reads
MIN_SPEECH_BLOCKS = 30  # ~0.75 s of speech in a window before it counts
MAX_STEP_DB = 3.0       # never move the gain more than this per window
GOOD_WINDOWS = 2        # in-band windows in a row before "Level is good"
TIMEOUT_S = 150.0
METER_FLOOR_DB = -60.0

default_chain = engine.default_chain


class SetupPage(QWidget):
    def __init__(self, session, parent=None):
        super().__init__(parent)
        self.s = session
        self.running = False
        self._passage = 0
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)

        root = QVBoxLayout(self)
        root.addWidget(wrap_label(
            "Three steps: restore this mic's saved level if it has one, set the level by reading "
            "aloud, then turn on the virtual microphone and pick <b>ASR Mic</b> in your dictation app."))

        # -- 1. saved level --
        saved = QGroupBox("1. Saved level for this microphone")
        sl = QHBoxLayout(saved)
        self.saved_text = wrap_label()
        sl.addWidget(self.saved_text, 1)
        self.restore_button = QPushButton("Restore")
        self.restore_button.clicked.connect(self._restore)
        sl.addWidget(self.restore_button)
        root.addWidget(saved)

        # -- 2. set the level --
        level = QGroupBox("2. Set the level")
        ll = QVBoxLayout(level)
        ll.addWidget(wrap_label(
            "Press Start and read the text below aloud, at your normal distance and volume. "
            "Keep reading (start again from the top if you reach the end): the gain is adjusted "
            "a little at a time until the level is right, then saved for this microphone."))
        self.passage_box = QLabel()
        self.passage_box.setWordWrap(True)
        self.passage_box.setStyleSheet("font-size: 15pt; padding: 10px; border: 1px solid palette(mid);"
                                       " border-radius: 6px;")
        ll.addWidget(self.passage_box)
        prow = QHBoxLayout()
        self.passage_title = QLabel()
        prow.addWidget(self.passage_title, 1)
        other = QPushButton("Different text")
        other.clicked.connect(self._next_passage)
        prow.addWidget(other)
        ll.addLayout(prow)

        self.meter = QProgressBar()
        self.meter.setRange(0, 100)
        self.meter.setTextVisible(True)
        ll.addWidget(self.meter)
        self.verdict = QLabel()
        self.verdict.setStyleSheet("font-size: 14pt; font-weight: bold;")
        ll.addWidget(self.verdict)
        self.detail = wrap_label()
        ll.addWidget(self.detail)
        brow = QHBoxLayout()
        self.gain_text = QLabel()
        brow.addWidget(self.gain_text, 1)
        self.start_button = QPushButton("Start")
        self.start_button.clicked.connect(self.toggle)
        brow.addWidget(self.start_button)
        ll.addLayout(brow)
        root.addWidget(level)

        # -- 3. virtual microphone --
        vmic = QGroupBox("3. Virtual microphone (ASR Mic)")
        vl = QVBoxLayout(vmic)
        self.vmic_text = wrap_label()
        vl.addWidget(self.vmic_text)
        vrow = QHBoxLayout()
        vrow.addStretch(1)
        self.vmic_on = QPushButton()
        self.vmic_on.clicked.connect(self._vmic_enable)
        vrow.addWidget(self.vmic_on)
        self.vmic_hebrish = QPushButton("Use in Hebrish")
        self.vmic_hebrish.setToolTip("Make Hebrish dictate from ASR Mic (it keeps the raw mic otherwise)")
        self.vmic_hebrish.clicked.connect(self._vmic_hebrish)
        vrow.addWidget(self.vmic_hebrish)
        self.vmic_off = QPushButton("Turn off")
        self.vmic_off.clicked.connect(self._vmic_disable)
        vrow.addWidget(self.vmic_off)
        vl.addLayout(vrow)
        root.addWidget(vmic)
        root.addStretch(1)

        self._show_passage()
        self._idle_verdict()
        self.s.device_changed.connect(self._on_device)
        self.s.gain_changed.connect(self._refresh_gain)
        self.s.presets_changed.connect(self._refresh_saved)

    # -- refresh --
    def showEvent(self, event):
        super().showEvent(event)
        self.refresh()

    def refresh(self):
        self._refresh_saved()
        self._refresh_gain()
        self._refresh_vmic()

    def _on_device(self):
        if self.running:
            self._finish("Stopped: the microphone changed.", "#888")
        self.refresh()

    def _gain_text(self):
        s = self.s
        if s.device is None:
            return "—"
        if s.gain is not None:
            return fmt_gain(s.gain_db())
        if s.device.pw_percent is not None:
            return f"{s.device.pw_percent}% (software volume)"
        return "no gain control"

    def _refresh_gain(self):
        self.gain_text.setText(f"Gain now: <b>{self._gain_text()}</b>")

    def _refresh_saved(self):
        s = self.s
        if s.device is None:
            self.saved_text.setText("No microphone selected.")
            self.restore_button.setEnabled(False)
            return
        label = s.active_profile()
        entry = s.presets().get(label) if label else None
        if not entry:
            self.saved_text.setText(f"<b>{s.device.description}</b> has no saved level yet. "
                                    "Set it in step 2 and it is remembered for next time.")
            self.restore_button.setEnabled(False)
            return
        value = fmt_gain(entry["db"]) if entry.get("db") is not None else f"{entry.get('soft_percent')}%"
        when = (entry.get("tuned") or {}).get("at") or entry.get("created") or ""
        self.saved_text.setText(
            f"<b>{s.device.description}</b>: saved level <b>{value}</b> (“{label}”"
            + (f", {when[:10]}" if when else "") + "). It is applied again automatically when this "
            "mic is plugged in or becomes the default; Restore puts it back now.")
        self.restore_button.setEnabled(True)

    def _restore(self):
        label = self.s.active_profile()
        if label:
            self.s.apply_preset(label)
            self.s.status.emit(f"Restored the saved level “{label}”.")

    # -- passages --
    def _show_passage(self):
        _pid, title, seconds, text = PASSAGES[self._passage % len(PASSAGES)]
        self.passage_box.setText(text)
        self.passage_title.setText(f"<small>{title} · about {seconds} s</small>")

    def _next_passage(self):
        self._passage += 1
        self._show_passage()

    # -- level-set --
    def _idle_verdict(self):
        self.verdict.setText("")
        self.detail.setText(f"<small>Target: speech peaks between {TARGET_LO_DB:.0f} and "
                            f"{TARGET_HI_DB:.0f} dBFS.</small>")
        self.meter.setValue(0)
        self.meter.setFormat("not listening")

    def toggle(self):
        if self.running:
            self._finish("Stopped.", "#888")
            return
        if self.s.device is None:
            self.s.status.emit("Pick a microphone in the header first.")
            return
        if self.s.gain is None and self.s.device.pw_percent is None:
            self.verdict.setText("This microphone has no gain control to adjust.")
            return
        self.running = True
        self._good = 0
        self._started = time.monotonic()
        self.s.acquire("setup")
        self.s.ensure_capture()
        self.start_button.setText("Stop")
        self._set_verdict("Start reading…", "#3b7ad6")
        self._new_window()
        self._timer.start(150)

    def _new_window(self):
        self._window_start = time.monotonic()
        if self.s.analyser:
            self.s.analyser.reset_clips()

    def _finish(self, text, colour):
        self._timer.stop()
        if self.running:
            self.running = False
            self.s.release("setup")
        self.start_button.setText("Start")
        self.meter.setFormat("not listening")
        self.meter.setValue(0)
        self._set_verdict(text, colour)

    def _set_verdict(self, text, colour):
        self.verdict.setText(text)
        self.verdict.setStyleSheet(f"font-size: 14pt; font-weight: bold; color: {colour};")

    def _tick(self):
        a = self.s.analyser
        if not a or not a.alive:
            self._finish("No audio from the microphone.", "#d43333")
            return
        data, _dur = a.snapshot()
        live = max((c["peak"] for c in data), default=METER_FLOOR_DB)
        self.meter.setValue(int(100 * (max(live, METER_FLOOR_DB) - METER_FLOOR_DB) / -METER_FLOOR_DB))
        self.meter.setFormat(f"{live:.0f} dBFS")
        now = time.monotonic()
        if now - self._started > TIMEOUT_S:
            self._finish("Gave up after a few minutes without a steady level. Try again, "
                         "or check the mic is the one you are speaking into.", "#d9a340")
            return
        if now - self._window_start < STEP_S:
            return
        self._judge(a, data)
        if self.running:
            self._new_window()

    def _judge(self, a, data):
        noise = max((c["noise"] for c in data if c["noise"] is not None), default=None)
        gate = max(SPEECH_GATE_FLOOR_DB,
                   (noise + SPEECH_GATE_OVER_NOISE_DB) if noise is not None else SPEECH_GATE_FLOOR_DB)
        speech = [p for _t, p in a.peaks_since(self._window_start) if p >= gate]
        if len(speech) < MIN_SPEECH_BLOCKS:
            self._good = 0
            self._set_verdict("Keep reading aloud…", "#3b7ad6")
            return
        peak = percentile(speech, 95)
        clips = sum(int(c["runs"]) for c in data)
        target = target_peak_db(self.s.settings)
        if clips:
            delta, why = -MAX_STEP_DB, f"clipping ({clips}×)"
        elif peak < TARGET_LO_DB:
            delta, why = min(target - peak, MAX_STEP_DB), "too quiet"
        elif peak > TARGET_HI_DB:
            delta, why = max(target - peak, -MAX_STEP_DB), "too loud"
        else:
            delta, why = 0.0, ""
        self.detail.setText(f"<small>Speech peaks {peak:.1f} dBFS · target {TARGET_LO_DB:.0f} to "
                            f"{TARGET_HI_DB:.0f}</small>")
        if delta == 0.0:
            self._good += 1
            if self._good >= GOOD_WINDOWS:
                self._save(peak)
            else:
                self._set_verdict("Sounds right, keep reading to confirm…", "#2ea44f")
            return
        self._good = 0
        moved = self._nudge(delta)
        if moved is None:
            hint = "move closer to the mic" if delta > 0 else "move back from the mic"
            self._finish(f"The gain is at its limit and still {why}: {hint}, then Start again.", "#d9a340")
            return
        self._set_verdict(f"{why.capitalize()}: gain {moved:+.1f} dB, keep reading…",
                          "#d43333" if delta < 0 else "#3b7ad6")

    def _nudge(self, delta):
        """Move the gain about `delta` dB. Returns the dB actually moved, or None at a limit."""
        s = self.s
        if s.gain is not None and s.curve is not None:
            idx = s.gain.index
            here = s.curve.db(idx)
            new = s.curve.index_for_db(here + delta)
            if new == idx:      # step finer than the curve: take one notch
                new = idx + (1 if delta > 0 else -1)
            new = min(max(new, s.curve.imin), s.curve.imax)
            if new == idx or not s.set_index(new):
                return None
            return s.curve.db(new) - here
        pct = s.device.pw_percent or 0
        new = max(1, min(150, int(round(max(pct, 1) * 10 ** (delta / 60.0)))))
        if new == pct:
            new = max(1, min(150, pct + (1 if delta > 0 else -1)))
        if new == pct or not s.set_soft(new):
            return None
        return delta

    def _save(self, peak):
        place = (self.s.location() or self.s.active_profile() or "Default").strip()
        self.s.save_profile(place, {"speech_peak_p95_dbfs": peak})
        self._finish(f"Level is good ({self._gain_text()}). Saved for this microphone.", "#2ea44f")

    # -- virtual microphone --
    def _refresh_vmic(self):
        if not asrmic.available():
            self.vmic_text.setText("Not available: PipeWire or systemctl is missing.")
            self.vmic_on.setVisible(False)
            self.vmic_off.setVisible(False)
            return
        state = asrmic.state()
        chain, is_default = engine.effective_chain(self.s.settings, self.s.device)
        feeder = asrmic.pick_device(self.s.settings)
        words = {"off": "Off", "paused": "Paused", "starting": "Starting…", "active": "On"}[state]
        if chain == "None":
            cleanup = "No clean-up for this mic: ASR Mic passes it through untouched."
        elif is_default:
            cleanup = (f"Clean-up for this mic: <b>{chain}</b> (the default, as no chain was chosen "
                       "for it; Keep makes it this mic's own).")
        else:
            cleanup = f"Clean-up for this mic: <b>{chain}</b>."
        fed = f" Fed by <b>{feeder.description}</b>." if feeder and state != "off" else ""
        self.vmic_text.setText(
            f"<b>{words}.</b> {cleanup}{fed}<br><small>ASR Mic is a separate input that carries this "
            "mic through the clean-up chain; your normal mic is left as it is. In your dictation app, "
            "choose “ASR Mic” as the microphone (for Hebrish: <b>Use in Hebrish</b>).</small>")
        if state == "off":
            self.vmic_on.setText(f"Turn on with {chain if not is_default else default_chain()}")
        else:
            self.vmic_on.setText("Keep this clean-up" if is_default else f"Use the default ({default_chain()})")
        self.vmic_on.setVisible(state == "off" or is_default or chain != default_chain())
        self.vmic_off.setVisible(state != "off")
        self.vmic_hebrish.setVisible(state != "off" and asrmic.hebrish_installed())

    def _vmic_enable(self):
        d = self.s.device
        if d is None:
            self.s.status.emit("Pick a microphone in the header first.")
            return
        bound = engine.bound_chain(self.s.settings, d)
        name = bound if bound and not asrmic.enabled() else default_chain()
        if name not in engine.chain_names():
            engine.save_chain(name, engine.from_template(name))
        engine.set_binding(self.s.settings, d, name)
        self.s.save_settings()
        if not asrmic.enabled():
            ok, msg = asrmic.set_enabled(True)
            self.s.status.emit(msg)
        else:
            self.s.status.emit(f"“{name}” is now the clean-up for {d.description}.")
        self._refresh_vmic()
        QTimer.singleShot(4000, self._refresh_vmic)

    def _vmic_hebrish(self):
        """Hebrish does the switch (`hebrish --use-asr-mic`); run it off the UI thread."""
        import threading
        self.s.status.emit("Asking Hebrish to use ASR Mic…")
        threading.Thread(target=lambda: self.s.status.emit(asrmic.use_in_hebrish().get("message", "")),
                         daemon=True).start()

    def _vmic_disable(self):
        _ok, msg = asrmic.set_enabled(False)
        self.s.status.emit(msg)
        self._refresh_vmic()
