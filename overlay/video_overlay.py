from __future__ import annotations
import logging
import math
import time
import win32api
from PySide6.QtCore import Qt, QTimer, QUrl, Signal
from PySide6.QtGui import QKeyEvent
from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer
from PySide6.QtMultimediaWidgets import QVideoWidget
from PySide6.QtWidgets import QLabel, QVBoxLayout, QWidget

log = logging.getLogger(__name__)

MAX_TIMER_INTERVAL_MS = 2_147_483_647
REVIVAL_SECONDS = 10

VK_CONTROL, VK_MENU, VK_SHIFT, VK_Q = 0x11, 0x12, 0x10, 0x51

class VideoOverlay(QWidget):
    punishment_finished = Signal()
    revival_expired = Signal()
    panic_triggered = Signal()

    def __init__(self) -> None:
        super().__init__()
        self._mode = "idle"  # "idle" | "punish" | "revival"

        self.setWindowFlags(
            Qt.FramelessWindowHint
            | Qt.Tool
            | Qt.NoDropShadowWindowHint
        )
        self.setAttribute(Qt.WA_DeleteOnClose, False)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setStyleSheet("background-color: black;")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        self._video = QVideoWidget(self)
        self._video.setStyleSheet("background-color: black;")
        self._video.setAspectRatioMode(Qt.KeepAspectRatio)
        layout.addWidget(self._video, 1)

        self._countdown = QLabel("", self)
        self._countdown.setAlignment(Qt.AlignCenter)
        self._countdown.setStyleSheet(
            "color: white; background: rgba(0,0,0,200);"
            "font-size: 96px; font-weight: 900; border-radius: 16px;"
        )
        self._countdown.hide()
        layout.addWidget(self._countdown, 1)

        self._player = QMediaPlayer(self)
        self._audio = QAudioOutput(self)
        self._audio.setVolume(1.0)
        self._player.setAudioOutput(self._audio)
        self._player.setVideoOutput(self._video)
        self._player.setLoops(QMediaPlayer.Loops.Infinite)

        self._punish_timer = QTimer(self)
        self._punish_timer.setSingleShot(True)
        self._punish_timer.timeout.connect(self._check_punishment_timeout)
        self._punishment_deadline: float | None = None

        self._revival_timer = QTimer(self)
        self._revival_timer.setInterval(1000)
        self._revival_timer.timeout.connect(self._tick_revival)
        self._revival_left = REVIVAL_SECONDS

        self._panic_timer = QTimer(self)
        self._panic_timer.setInterval(120)
        self._panic_timer.timeout.connect(self._check_panic)

    # ---------- Public API ----------

    def play(self, video_path: str, duration_seconds: int) -> None:
        self._mode = "punish"
        self._video.show()
        self._countdown.hide()
        self._punishment_deadline = time.monotonic() + duration_seconds

        self.setWindowFlags(
            Qt.FramelessWindowHint
            | Qt.WindowStaysOnTopHint
            | Qt.Tool
            | Qt.NoDropShadowWindowHint
        )
        self.setFocusPolicy(Qt.StrongFocus)

        self._player.stop()
        self._player.setSource(QUrl.fromLocalFile(video_path))
        self._player.play()

        self._show_fullscreen()
        self._schedule_punishment_timeout()
        self._panic_timer.start()

    def enter_revival(self) -> None:
        self._mode = "revival"
        self._player.stop()
        self._video.hide()
        self._countdown.show()

        # Drop focus-grab and on-top so Alt+Tab / clicking works normally.
        self.setWindowFlags(
            Qt.FramelessWindowHint
            | Qt.Tool
            | Qt.NoDropShadowWindowHint
            | Qt.WindowDoesNotAcceptFocus
        )
        self.setAttribute(Qt.WA_TransparentForMouseEvents, True)

        self._revival_left = REVIVAL_SECONDS
        self._countdown.setText(str(self._revival_left))

        self._show_countdown_strip()
        self._revival_timer.start()

    def end_overlay(self) -> None:
        self._mode = "idle"
        self._punish_timer.stop()
        self._revival_timer.stop()
        self._panic_timer.stop()
        self._punishment_deadline = None
        self._player.stop()
        self.hide()
        self.setAttribute(Qt.WA_TransparentForMouseEvents, False)

    # ---------- Internals ----------

    def _show_fullscreen(self) -> None:
        screen = self.screen()
        if screen is not None:
            self.setGeometry(screen.geometry())
        self.showFullScreen()
        self.raise_()
        self.activateWindow()
        self.setFocus()

    def _show_countdown_strip(self) -> None:
        screen = self.screen()
        if screen is None:
            self.show()
            return
        geo = screen.geometry()
        w, h = 320, 320
        x = geo.x() + (geo.width() - w) // 2
        y = geo.y() + (geo.height() - h) // 2
        self.setGeometry(x, y, w, h)
        self.show()

    def _schedule_punishment_timeout(self) -> None:
        if self._punishment_deadline is None:
            return
        remaining_ms = math.ceil((self._punishment_deadline - time.monotonic()) * 1000)
        if remaining_ms <= 0:
            self._end_punishment()
            return
        self._punish_timer.start(min(remaining_ms, MAX_TIMER_INTERVAL_MS))

    def _check_punishment_timeout(self) -> None:
        self._schedule_punishment_timeout()

    def _end_punishment(self) -> None:
        self._punishment_deadline = None
        self.enter_revival()
        self.punishment_finished.emit()

    def _tick_revival(self) -> None:
        self._revival_left -= 1
        if self._revival_left <= 0:
            self._revival_timer.stop()
            self._countdown.setText("0")
            self.revival_expired.emit()
        else:
            self._countdown.setText(str(self._revival_left))

    def _check_panic(self) -> None:
        try:
            ctrl = win32api.GetAsyncKeyState(VK_CONTROL) & 0x8000
            alt = win32api.GetAsyncKeyState(VK_MENU) & 0x8000
            shift = win32api.GetAsyncKeyState(VK_SHIFT) & 0x8000
            q = win32api.GetAsyncKeyState(VK_Q) & 0x8000
        except Exception:
            return
        if ctrl and alt and shift and q:
            log.warning("panic exit triggered")
            self.panic_triggered.emit()

    # ---------- Input policy ----------

    def keyPressEvent(self, event: QKeyEvent) -> None:
        if self._mode == "punish":
            event.accept()
        else:
            super().keyPressEvent(event)

    def closeEvent(self, event) -> None:
        if self._mode == "punish":
            event.ignore()
        else:
            event.accept()