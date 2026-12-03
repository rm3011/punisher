"""PUNISHER.EXE — entrypoint, tray, poll loop, wiring."""
from __future__ import annotations

import logging
import signal
import sys
import time

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QAction, QColor, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import QApplication, QMenu, QSystemTrayIcon

import config
import ui
from engine.classifier import (
    is_app_productive,
    is_browser_process,
    is_site_productive,
)
from engine.punishment import PunishmentEngine, State
from monitor.window_monitor import get_active_window_info
from overlay.video_overlay import VideoOverlay

POLL_INTERVAL_MS = 250
GRACE_PERIOD_SECONDS = 3

log = logging.getLogger(__name__)


def _setup_logging() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )


def _make_tray_icon() -> QIcon:
    pix = QPixmap(32, 32)
    pix.fill(Qt.transparent)
    painter = QPainter(pix)
    painter.setRenderHint(QPainter.Antialiasing)
    painter.setBrush(QColor(180, 30, 30))
    painter.setPen(Qt.NoPen)
    painter.drawEllipse(0, 0, 32, 32)
    painter.end()
    return QIcon(pix)


class PunisherCore:
    def __init__(self, app: QApplication) -> None:
        self.app = app
        self.cfg = config.load()
        self._monitoring_started_at = 0.0
        self._distraction_streak = 0

        self.overlay = VideoOverlay()
        self.engine = PunishmentEngine(
            on_play=self._on_play,
            on_clear=self._on_clear,
        )

        self.overlay.punishment_finished.connect(self._on_punishment_finished)
        self.overlay.revival_expired.connect(self._on_revival_expired)
        self.overlay.panic_triggered.connect(self._quit)

        self.poll_timer = QTimer()
        self.poll_timer.setInterval(POLL_INTERVAL_MS)
        self.poll_timer.timeout.connect(self._poll)

        self.tray = self._build_tray()
        self.window = ui.ConfigWindow(self)

    def _build_tray(self) -> QSystemTrayIcon:
        tray = QSystemTrayIcon(_make_tray_icon(), self.app)
        tray.setToolTip("PUNISHER.EXE")
        menu = QMenu()
        act_open = QAction("Open Configuration", menu)
        act_open.triggered.connect(self._show_window)
        act_stop = QAction("Stop Monitoring", menu)
        act_stop.triggered.connect(self.stop_monitoring)
        act_quit = QAction("Quit", menu)
        act_quit.triggered.connect(self._quit)
        menu.addAction(act_open)
        menu.addAction(act_stop)
        menu.addSeparator()
        menu.addAction(act_quit)
        tray.setContextMenu(menu)
        tray.activated.connect(self._on_tray_activated)
        tray.show()
        return tray

    def _on_tray_activated(self, reason) -> None:
        if reason == QSystemTrayIcon.Trigger:
            self._show_window()

    def _show_window(self) -> None:
        self.window.showNormal()
        self.window.raise_()
        self.window.activateWindow()

    def is_monitoring(self) -> bool:
        return self.poll_timer.isActive()

    def start_monitoring(self) -> None:
        if self.is_monitoring():
            return
        log.info("monitoring started (grace: %ds)", GRACE_PERIOD_SECONDS)
        self._monitoring_started_at = time.time()
        self._distraction_streak = 0
        self.poll_timer.start()
        self.window.hide()

    def stop_monitoring(self) -> None:
        if not self.is_monitoring():
            return
        log.info("monitoring stopped")
        self.poll_timer.stop()
        self.overlay.end_overlay()
        self.engine.state = State.NORMAL
        self._show_window()

    def _quit(self) -> None:
        log.info("quitting")
        self.poll_timer.stop()
        self.overlay.end_overlay()
        self.tray.hide()
        self.app.quit()

    def _poll(self) -> None:
        if self.engine.state is State.PUNISHMENT:
            return

        elapsed = time.time() - self._monitoring_started_at
        if elapsed < GRACE_PERIOD_SECONDS:
            return

        exe, title, _pid = get_active_window_info()
        if exe is None:
            return

        if "explorer.exe" in exe.lower() and not title:
            return

        productive = self._classify(exe, title)

        if productive:
            self._distraction_streak = 0
        else:
            self._distraction_streak += 1

        if self.engine.state is State.REVIVAL:
            self.engine.revival_check(productive)
            return

        if self._distraction_streak >= 3:
            self._distraction_streak = 0
            self.engine.distraction_detected()

    def _classify(self, exe_path: str, title: str | None) -> bool:
        if is_browser_process(exe_path):
            return is_site_productive(title, self.cfg)
        if not is_app_productive(exe_path, self.cfg):
            return False
        return True

    def _on_play(self, duration_seconds: int) -> None:
        if not config.video_available():
            log.error("punishment video missing: %s", config.VIDEO_PATH)
            return
        log.info("punishment (%ds): %s", duration_seconds, config.VIDEO_PATH)
        self.overlay.play(config.VIDEO_PATH, duration_seconds)

    def _on_punishment_finished(self) -> None:
        self.engine.punishment_elapsed()
        log.info("revival window open")

    def _on_revival_expired(self) -> None:
        log.info("revival expired → re-punish")
        self.engine.revival_expired()

    def _on_clear(self) -> None:
        log.info("returned to productive activity")
        self.overlay.end_overlay()


def main() -> int:
    _setup_logging()
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)

    core = PunisherCore(app)
    core.window.show()

    # --- Ctrl+C Handling ---
    def _on_sigint(signum, frame):
        log.info("SIGINT received, shutting down")
        app.quit()

    signal.signal(signal.SIGINT, _on_sigint)

    heartbeat = QTimer()
    heartbeat.start(250)
    heartbeat.timeout.connect(lambda: None)
    # -----------------------

    return app.exec()


if __name__ == "__main__":
    sys.exit(main())