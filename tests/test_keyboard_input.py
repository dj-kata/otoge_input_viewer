import unittest

from src.keyboard_input import keyboard_state_transitions


class KeyboardStateTransitionsTest(unittest.TestCase):
    def test_initial_state_does_not_emit_an_event(self):
        self.assertEqual(keyboard_state_transitions(None, False, False), ())
        self.assertEqual(keyboard_state_transitions(None, True, True), ())

    def test_real_state_changes_are_emitted(self):
        self.assertEqual(keyboard_state_transitions(False, True, True), (True,))
        self.assertEqual(keyboard_state_transitions(True, False, True), (False,))

    def test_short_tap_between_polls_is_reconstructed(self):
        self.assertEqual(
            keyboard_state_transitions(False, False, True), (True, False)
        )

    def test_changed_bit_does_not_create_repeat_while_held(self):
        self.assertEqual(keyboard_state_transitions(True, True, True), ())

    def test_unchanged_state_emits_nothing(self):
        self.assertEqual(keyboard_state_transitions(False, False, False), ())
        self.assertEqual(keyboard_state_transitions(True, True, False), ())


if __name__ == "__main__":
    unittest.main()
