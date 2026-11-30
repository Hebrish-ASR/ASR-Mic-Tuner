---
name: install-asr-mic-tuner
description: Install ASR Mic Tuner (the Linux/PipeWire microphone gain and input-effects tuner for speech recognition) on Ubuntu or Debian from the Hebrish APT repository or the .deb on GitHub Releases, check it runs, and optionally start it in the tray at login. Use on "install ASR Mic Tuner", "set up the mic tuner", "get asr-mic-tuner on this machine", "update ASR Mic Tuner". Do NOT use to tune or benchmark a mic (tune-microphone, benchmark-microphone) or to build a chain preset (create-asr-preset).
---

# Install ASR Mic Tuner (Ubuntu / Debian)

**Access:** anyone. Needs `sudo` on the machine, internet, and a PipeWire desktop.
Source of truth: `README.md`, section *Install*, in
https://github.com/Hebrish-ASR/ASR-Mic-Tuner. Never build the package (`./build-deb.sh`)
or run anything that compiles: install the published package.

Show every `sudo` command to the user and ask before running it.

## 1. Already installed?

```bash
asr-mic-tuner --version            # prints "asr-mic-tuner <version>" if installed
apt-cache policy asr-mic-tuner     # installed and candidate version, and which repository
ls /etc/apt/sources.list.d/        # hebrish.sources = ppa.hebrish.app is set up
```

If it is installed and the user wants the latest: `sudo apt update && sudo apt install asr-mic-tuner`.
Done; go to step 3.

## 2. Install (pick one route)

**a. Hebrish APT repository (recommended; updates arrive with `sudo apt upgrade`).**
ASR Mic Tuner alone:

```bash
curl -fsSL https://ppa.hebrish.app/setup.sh | sudo sh -s asr-mic-tuner
```

Without the argument the script asks which components to install (the Hebrish dictation
app, ASR Mic Tuner, or both). If `ppa.hebrish.app` is already set up
(`/etc/apt/sources.list.d/hebrish.sources` exists):

```bash
sudo apt update && sudo apt install asr-mic-tuner
```

There is also an older repository at `apps.danielrosehill.com/apt` that carries the same
package. **Set up one of the two, not both.** If `apt-cache policy` already shows the
package from that one, use `sudo apt update && sudo apt install asr-mic-tuner` and do not
add the second repository.

**b. The .deb from the latest GitHub release** (no automatic updates):

```bash
cd "$(mktemp -d)"
gh release download --repo Hebrish-ASR/ASR-Mic-Tuner --pattern 'asr-mic-tuner_*_all.deb'
#   without gh: download it from https://github.com/Hebrish-ASR/ASR-Mic-Tuner/releases/latest
sudo apt install ./asr-mic-tuner_*_all.deb
```

Use `apt install ./file.deb`, not `dpkg -i`, so dependencies are pulled in.

Depends: `python3-pyqt6 python3-numpy pulseaudio-utils alsa-utils`. Recommends (apt
installs them by default): `sox`, `ffmpeg`, `libnotify-bin`, `swh-plugins` (gate,
compressor, limiter) and `libspa-0.2-modules-extra` (auto gain) for ASR Effects,
`pipewire-bin` (`pw-record`, `pw-play`), `libkf6config-bin`, `qdbus-qt6`. If the user
installed with `--no-install-recommends`, ASR Effects chains will skip the gate,
compressor, limiter and auto gain: suggest
`sudo apt install swh-plugins libspa-0.2-modules-extra pipewire-bin`.

Tested on Ubuntu 26.04 (README); 24.04 and later should work (inferred: it needs only
archive packages). Built for KDE Plasma; works on any desktop with a StatusNotifierItem
tray.

## 3. Verify

```bash
asr-mic-tuner --version            # expect: asr-mic-tuner <version>
asr-mic-tuner --list --json | head -40   # capture devices; proves PipeWire/ALSA access works
```

An empty list means no capture device is visible to PipeWire: check that a mic is plugged
in and that `pw-cli ls Node` shows an `Audio/Source`.

## 4. Start in the tray at login (optional, ask first)

The app has a setting "Start in the tray at login" (Settings, or the tray menu). It writes
the XDG autostart entry `~/.config/autostart/asr-mic-tuner.desktop` running
`asr-mic-tuner --tray`. There is no CLI flag for it. Either ask the user to tick it in the
app, or, with their yes, call the app's own function (same file, same contents):

```bash
python3 -c 'import sys; sys.path.insert(0, "/usr/lib/asr-mic-tuner"); from asrmictuner import autostart; autostart.set_enabled(True); print(autostart.AUTOSTART)'
```

Start it now without a window: `nohup asr-mic-tuner --tray >/dev/null 2>&1 &`.
Following the default mic, the quiet-mic alert and auto gain work only while the tray app
runs; ASR Mic itself runs as a systemd user unit and does not need it.

## 5. Next

Point the user at: `tune-microphone` (set the gain for a mic), `benchmark-microphone`
(score mics), `create-asr-preset` (build an effects chain for one mic, judged by real
transcription). Problems: https://github.com/Hebrish-ASR/ASR-Mic-Tuner/issues
