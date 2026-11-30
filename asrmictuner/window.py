"""The main window: device and location header, Set up first, then the advanced tabs, status bar."""


from PyQt6.QtCore import Qt
from PyQt6.QtGui import QIcon, QKeySequence, QShortcut
from PyQt6.QtWidgets import (
    QComboBox, QHBoxLayout, QLabel, QMainWindow, QPushButton, QScrollArea,
    QTabWidget, QVBoxLayout, QWidget,
)

from . import VERSION
from .identity import describe as _describe_identity
from .fxpage import EffectsPage
from .measure import MeasurePage
from .monitor import MonitorPage
from .pages import HistoryPage, ProfilesPage, SettingsPage
from .setup import SetupPage


def scrolled(widget):
    area = QScrollArea()
    area.setWidgetResizable(True)
    area.setFrameShape(QScrollArea.Shape.NoFrame)
    area.setWidget(widget)
    return area


SITES = ["Home", "Office"]
ROOMS = ["Bedroom", "Home office", "Living room", "Kitchen", "Meeting room", "Car"]
OTHER = "Other…"
PLACE_SEP = " · "


def split_place(text):
    """"Home · Living room" -> ("Home", "Living room"); a pre-v3.4 free-text location
    stays whole as the site."""
    site, _sep, room = (text or "").partition(PLACE_SEP)
    return site.strip(), room.strip()


def join_place(site, room):
    return PLACE_SEP.join(x for x in (site.strip(), room.strip()) if x)


def identity_tooltip(device):
    return _describe_identity(device.ident)


class MainWindow(QMainWindow):
    def __init__(self, session, app_controller):
        super().__init__()
        self.s = session
        self.ctl = app_controller
        self.setWindowTitle("ASR Mic Tuner")
        self.setWindowIcon(QIcon.fromTheme("audio-input-microphone"))
        self.resize(940, 780)
        self._filling = False

        central = QWidget()
        root = QVBoxLayout(central)
        header = QHBoxLayout()
        header.addWidget(QLabel("Microphone"))
        self.devices = QComboBox()
        self.devices.currentIndexChanged.connect(self._on_device_combo)
        header.addWidget(self.devices, 3)
        rescan = QPushButton("Rescan")
        rescan.clicked.connect(self.rescan)
        header.addWidget(rescan)
        header.addSpacing(12)
        site, room = split_place(self.s.location())
        header.addWidget(QLabel("Location"))
        self.site = self._place_combo(SITES, "site_custom", site, "type a place")
        self.site.setToolTip("Home, Office, or choose Other… and type your own")
        header.addWidget(self.site, 1)
        header.addWidget(QLabel("Room"))
        self.room = self._place_combo(ROOMS, "room_custom", room, "optional")
        self.room.setToolTip("Optional. Tagged onto measurements and used to name the saved level, "
                             "so the same mic can have a level per room")
        header.addWidget(self.room, 1)
        root.addLayout(header)

        self.tabs = QTabWidget()
        self.setup = SetupPage(session)
        self.monitor = MonitorPage(session)
        self.measure = MeasurePage(session, tune=app_controller.tune)
        self.history = HistoryPage(session)
        self.profiles = ProfilesPage(session)
        self.effects = EffectsPage(session)
        self.settings_page = SettingsPage(session, app_controller.watch)
        self.tabs.addTab(scrolled(self.setup), QIcon.fromTheme("dialog-ok-apply"), "Set up")
        self.tabs.addTab(scrolled(self.monitor), QIcon.fromTheme("audio-input-microphone"), "Meter")
        self.tabs.addTab(scrolled(self.measure), QIcon.fromTheme("media-record"), "Measure")
        self.tabs.addTab(self.history, QIcon.fromTheme("view-history"), "History")
        self.tabs.addTab(scrolled(self.profiles), QIcon.fromTheme("bookmarks"), "Profiles")
        self.tabs.addTab(scrolled(self.effects), QIcon.fromTheme("audio-effects-symbolic", QIcon.fromTheme("media-playlist-shuffle")), "ASR Effects")
        self.tabs.addTab(scrolled(self.settings_page), QIcon.fromTheme("configure"), "Settings")
        root.addWidget(self.tabs, 1)
        self.setCentralWidget(central)
        self.statusBar().showMessage(f"ASR Mic Tuner {VERSION}")

        self.s.status.connect(lambda msg: self.statusBar().showMessage(msg, 8000))
        self.s.device_changed.connect(self._sync_combo)
        self.s.open_chain.connect(self._open_chain)
        QShortcut(QKeySequence("Ctrl+Q"), self, activated=self.ctl.quit)
        QShortcut(QKeySequence("Ctrl+W"), self, activated=self.close)

    # -- devices --
    def rescan(self):
        self.s.rescan()
        self._fill_combo()
        if self.s.device is None or self.s.device.name not in [d.name for d in self.s.devices]:
            dev = self.s.preferred_device()
            if dev:
                self.s.select_device(dev)
        else:
            current = next(d for d in self.s.devices if d.name == self.s.device.name)
            self.s.select_device(current)

    def _fill_combo(self):
        self._filling = True
        self.devices.clear()
        for d in self.s.devices:
            self.devices.addItem(QIcon.fromTheme("audio-card" if d.is_hardware else "audio-input-microphone"),
                                 d.label, d.name)
            self.devices.setItemData(self.devices.count() - 1, identity_tooltip(d), Qt.ItemDataRole.ToolTipRole)
        self._filling = False
        self._sync_combo()

    def _sync_combo(self):
        if self.s.device is None:
            return
        idx = self.devices.findData(self.s.device.name)
        if idx >= 0 and idx != self.devices.currentIndex():
            self._filling = True
            self.devices.setCurrentIndex(idx)
            self._filling = False

    def _on_device_combo(self, idx):
        if self._filling or idx < 0 or idx >= len(self.s.devices):
            return
        name = self.devices.itemData(idx)
        dev = next((d for d in self.s.devices if d.name == name), None)
        if dev and (self.s.device is None or dev.name != self.s.device.name):
            self.s.select_device(dev)

    def _place_combo(self, presets, custom_key, current, placeholder):
        combo = QComboBox()
        combo.setEditable(True)
        combo.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
        custom = [x for x in self.s.settings.get(custom_key, []) if x not in presets]
        combo.addItems(presets + custom + [OTHER])
        combo.setCurrentText(current)
        combo.lineEdit().setPlaceholderText(placeholder)
        combo.lineEdit().editingFinished.connect(lambda: self._on_place(combo, presets, custom_key))
        combo.activated.connect(lambda _i: self._on_place(combo, presets, custom_key))
        return combo

    def _on_place(self, combo, presets, custom_key):
        text = combo.currentText().strip()
        if text == OTHER:            # free entry: clear and let them type
            combo.setCurrentText("")
            combo.lineEdit().setFocus()
            return
        if text and text not in presets:
            saved = self.s.settings.setdefault(custom_key, [])
            if text not in saved:
                saved.insert(0, text)
                del saved[20:]
                combo.insertItem(combo.count() - 1, text)
                self.s.save_settings()
        place = join_place(self.site.currentText().replace(OTHER, ""), self.room.currentText().replace(OTHER, ""))
        if place != self.s.location():
            self.s.set_location(place)

    # -- visibility owns the capture stream --
    def showEvent(self, event):
        super().showEvent(event)
        if not self.s.devices:
            self.rescan()
        self.s.acquire("window")

    def hideEvent(self, event):
        super().hideEvent(event)
        self.settings_page.save()
        self.s.release("window")

    def closeEvent(self, event):
        if self.setup.running:
            self.setup.toggle()
        if self.monitor.calibration:
            self.monitor._end_calibration("Cancelled.")
        if self.measure.recording:
            self.measure._cancel("Cancelled.")
        if self.ctl.tray_active() and self.s.settings.get("close_to_tray", True):
            event.ignore()
            self.hide()
            return
        event.accept()
        self.ctl.quit()

    def _open_chain(self, chain, name, notes):
        self.effects.load_chain(chain, name, notes)
        self.show_tab("effects")

    def show_tab(self, name):
        index = {"setup": 0, "monitor": 1, "measure": 2, "history": 3, "profiles": 4,
                 "effects": 5, "settings": 6}.get(name, 0)
        self.tabs.setCurrentIndex(index)
