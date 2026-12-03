import unittest

from engine.punishment import PunishmentEngine, State


class PunishmentEngineTests(unittest.TestCase):
    def test_duration_increases_and_survives_productive_return_and_restart(self) -> None:
        durations: list[int] = []
        engine = PunishmentEngine(
            on_play=durations.append,
            on_clear=lambda: None,
        )

        engine.distraction_detected()
        engine.punishment_elapsed()
        engine.revival_expired()
        engine.punishment_elapsed()
        engine.revival_check(productive=True)
        engine.distraction_detected()
        engine.state = State.NORMAL
        engine.distraction_detected()

        self.assertEqual(durations, [10, 20, 30, 40])


if __name__ == "__main__":
    unittest.main()
