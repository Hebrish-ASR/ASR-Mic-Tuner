"""About: ASR Mic Tuner as a Hebrish companion app (v3.3).

The pattern is the Hebrish app family's (hebrish.app/brand#family): the Hebrish mark, then
"<Name> — a Hebrish companion app", the version and a link to hebrish.app. The app icon and the
mark ship in asrmictuner/data/ (the .deb also installs the icon into hicolor as asr-mic-tuner).
"""

from pathlib import Path

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QIcon, QPixmap
from PyQt6.QtWidgets import QDialog, QDialogButtonBox, QGroupBox, QHBoxLayout, QLabel, QVBoxLayout

from . import DISPLAY_NAME, VERSION

DATA = Path(__file__).resolve().parent / "data"
APP_ICON = DATA / "asr-mic-tuner.svg"
HEBRISH_MARK = DATA / "hebrish-mark.svg"
HEBRISH = "https://hebrish.app"
SOURCE = "https://github.com/Hebrish-ASR/ASR-Mic-Tuner"
TAGLINE = f"{DISPLAY_NAME} — a Hebrish companion app"


def app_icon():
    """The installed theme icon, else the copy shipped with the code (running from a checkout)."""
    return QIcon.fromTheme("asr-mic-tuner", QIcon(str(APP_ICON)))


def _text():
    return (f"<b style='font-size:large'>{TAGLINE}</b><br>"
            f"Version {VERSION}<br><br>"
            "Tunes your microphone input for speech recognition: real analog gain, levels, "
            "room and voice measurements, and <b>ASR Mic</b>, a cleaned-up input for Hebrish "
            "or any dictation app.<br><br>"
            f"<a href='{HEBRISH}'>hebrish.app</a> · <a href='{SOURCE}'>Source on GitHub</a>")


def about_box():
    """A group box for the Settings tab: mark on the left, the text on the right."""
    box = QGroupBox("About")
    row = QHBoxLayout(box)
    mark = QLabel()
    mark.setPixmap(QIcon(str(HEBRISH_MARK)).pixmap(56, 56))
    mark.setAlignment(Qt.AlignmentFlag.AlignTop)
    row.addWidget(mark)
    text = QLabel(_text())
    text.setWordWrap(True)
    text.setOpenExternalLinks(True)
    text.setTextInteractionFlags(Qt.TextInteractionFlag.TextBrowserInteraction)
    row.addWidget(text, 1)
    return box


def show_about(parent=None):
    dlg = QDialog(parent)
    dlg.setWindowTitle(f"About {DISPLAY_NAME}")
    dlg.setWindowIcon(app_icon())
    lay = QVBoxLayout(dlg)
    lay.addWidget(about_box())
    buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
    buttons.rejected.connect(dlg.reject)
    lay.addWidget(buttons)
    dlg.setMinimumWidth(420)
    dlg.exec()
