"""Minimal configuration window."""
from __future__ import annotations

from typing import TYPE_CHECKING

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QFileDialog,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

import config

if TYPE_CHECKING:
    from main import PunisherCore


def _warn(parent: QWidget | None, msg: str) -> None:
    QMessageBox.warning(parent, "PUNISHER.EXE", msg)


class ConfigWindow(QWidget):
    def __init__(self, core: "PunisherCore") -> None:
        super().__init__()
        self.core = core
        self.cfg = core.cfg
        self.setWindowTitle("PUNISHER.EXE — Configuration")
        self.setMinimumSize(560, 500)
        # Qt.Tool removes it from the taskbar when hidden, while keeping the tray icon alive.
        self.setWindowFlag(Qt.Tool, True) 
        self._build()

    def _build(self) -> None:
        root = QVBoxLayout(self)

        apps_box = QGroupBox("Blocked Applications (Punish if opened)")
        apps_v = QVBoxLayout(apps_box)
        self.apps_list = QListWidget()
        apps_v.addWidget(self.apps_list)
        apps_row = QHBoxLayout()
        btn_add_app = QPushButton("Block Application…")
        btn_add_app.clicked.connect(self._add_app)
        btn_rem_app = QPushButton("Remove")
        btn_rem_app.clicked.connect(self._remove_app)
        apps_row.addWidget(btn_add_app)
        apps_row.addWidget(btn_rem_app)
        apps_v.addLayout(apps_row)
        root.addWidget(apps_box)

        sites_box = QGroupBox("Blocked Websites (Punish if active tab)")
        sites_v = QVBoxLayout(sites_box)
        self.sites_list = QListWidget()
        sites_v.addWidget(self.sites_list)
        sites_row = QHBoxLayout()
        self.site_input = QLineEdit()
        self.site_input.setPlaceholderText("e.g. youtube.com, instagram")
        self.site_input.returnPressed.connect(self._add_site)
        btn_add_site = QPushButton("Block Site")
        btn_add_site.clicked.connect(self._add_site)
        btn_rem_site = QPushButton("Remove")
        btn_rem_site.clicked.connect(self._remove_site)
        sites_row.addWidget(self.site_input, 1)
        sites_row.addWidget(btn_add_site)
        sites_row.addWidget(btn_rem_site)
        sites_v.addLayout(sites_row)
        root.addWidget(sites_box)

        ctrl = QHBoxLayout()
        btn_start = QPushButton("START MONITORING")
        btn_start.setMinimumHeight(44)
        btn_start.clicked.connect(self._start)
        btn_stop = QPushButton("STOP MONITORING")
        btn_stop.setMinimumHeight(44)
        btn_stop.clicked.connect(self._stop)
        ctrl.addWidget(btn_start)
        ctrl.addWidget(btn_stop)
        root.addLayout(ctrl)

        hint = QLabel("Emergency exit: Ctrl+Alt+Shift+Q")
        hint.setAlignment(Qt.AlignCenter)
        hint.setStyleSheet("color: #888;")
        root.addWidget(hint)

        self._refresh_apps()
        self._refresh_sites()

    def _refresh_apps(self) -> None:
        self.apps_list.clear()
        for p in self.cfg["blocked_apps"]:
            self.apps_list.addItem(p)

    def _refresh_sites(self) -> None:
        self.sites_list.clear()
        for s in self.cfg["blocked_sites"]:
            self.sites_list.addItem(s)

    def _persist(self) -> None:
        config.save(self.cfg)
        self.core.cfg = self.cfg

    def _add_app(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, "Select application to block", "", "Executables (*.exe)"
        )
        if not path or path in self.cfg["blocked_apps"]:
            return
        self.cfg["blocked_apps"].append(path)
        self._persist()
        self._refresh_apps()

    def _remove_app(self) -> None:
        item = self.apps_list.currentItem()
        if not item:
            return
        path = item.text()
        if path in self.cfg["blocked_apps"]:
            self.cfg["blocked_apps"].remove(path)
            self._persist()
            self._refresh_apps()

    def _add_site(self) -> None:
        raw = self.site_input.text().strip().lower()
        if not raw:
            return
        raw = raw.split("://", 1)[-1].split("/", 1)[0]
        if not raw or raw in self.cfg["blocked_sites"]:
            self.site_input.clear()
            return
        self.cfg["blocked_sites"].append(raw)
        self.site_input.clear()
        self._persist()
        self._refresh_sites()

    def _remove_site(self) -> None:
        item = self.sites_list.currentItem()
        if not item:
            return
        site = item.text()
        if site in self.cfg["blocked_sites"]:
            self.cfg["blocked_sites"].remove(site)
            self._persist()
            self._refresh_sites()

    def _start(self) -> None:
        if not config.video_available():
            _warn(
                self,
                f"Punishment video missing:\n{config.VIDEO_PATH}\n\n"
                "Place adichi_thooku_saami.mp4 in assets/punishment_videos/.",
            )
            return
        self.core.start_monitoring()

    def _stop(self) -> None:
        self.core.stop_monitoring()

    def closeEvent(self, event) -> None:
        if self.core.is_monitoring():
            event.ignore()
            self.hide()
        else:
            event.accept()