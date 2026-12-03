from __future__ import annotations
import enum
from typing import Callable

INITIAL_PUNISHMENT_SECONDS = 10
PUNISHMENT_INCREMENT_SECONDS = 10


class State(enum.Enum):
    NORMAL = "normal"
    PUNISHMENT = "punishment"
    REVIVAL = "revival"


class PunishmentEngine:
    def __init__(self, on_play: Callable[[int], None], on_clear: Callable[[], None]) -> None:
        self.state: State = State.NORMAL
        self._on_play = on_play
        self._on_clear = on_clear
        self._next_punishment_seconds = INITIAL_PUNISHMENT_SECONDS

    def _play(self) -> None:
        duration_seconds = self._next_punishment_seconds
        self._next_punishment_seconds += PUNISHMENT_INCREMENT_SECONDS
        self._on_play(duration_seconds)

    def distraction_detected(self) -> None:
        if self.state is State.NORMAL:
            self.state = State.PUNISHMENT
            self._play()

    def punishment_elapsed(self) -> None:
        if self.state is State.PUNISHMENT:
            self.state = State.REVIVAL

    def revival_check(self, productive: bool) -> None:
        if self.state is not State.REVIVAL:
            return
        if productive:
            self.state = State.NORMAL
            self._on_clear()

    def revival_expired(self) -> None:
        if self.state is State.REVIVAL:
            self.state = State.PUNISHMENT
            self._play()