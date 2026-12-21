"""PR #15 / 103d2b8 で再現した同型DPの境界条件。修正後の期待結果を検証する。"""
import unittest
from unittest.mock import patch

if __package__:
    from . import test_controller_profiles as f
else:
    import test_controller_profiles as f

from PySide6.QtWidgets import QMessageBox
from src.key_config import KeyConfigDialog


def up(pad, index, number):
    return f.pygame.event.Event(
        f.pygame.JOYBUTTONUP, instance_id=pad.instance, joy=index, button=number
    )


class DPFollowupTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        f.ControllerProfilesTest.setUpClass()
        cls.addClassCleanup(f.ControllerProfilesTest.tearDownClass)

    def setUp(self):
        fixture = f.ControllerProfilesTest()
        self.addCleanup(fixture.doCleanups)
        fixture.setUp()
        self.left = fixture.a
        self.right = f.Pad(12, self.left.name, self.left.guid)
        self.sdvx = fixture.b
        self.devices = fixture.devices
        self.devices[:] = [self.left, self.right]
        settings = f.Settings()
        settings.controller_profiles = {
            (self.left.guid, self.left.name): "iidx_dp",
            (self.sdvx.guid, self.sdvx.name): "sdvx",
        }
        settings.save()
        self.w = fixture.open_window()
        self.assertEqual(self.w.device_slots, (self.left.instance, self.right.instance))

    def capture(self, pad, index, number, target):
        """本番のキャプチャと保存処理を通して、スロット情報も含む設定を作る。"""
        w = self.w
        dialog = KeyConfigDialog(w, w.settings, initial_mode=w.active_mode.name)
        w.key_config_dialog = dialog
        try:
            dialog.start_capture(target)
            w.process_input_batch([f.button(pad.instance, index, number)])
            self.assertIsNone(dialog.capture_target_id)
            w.process_input_batch([up(pad, index, number)])
            with patch.object(QMessageBox, "information"):
                dialog.save()
        finally:
            w.key_config_dialog = None
            w.reset_input_state()
            dialog.deleteLater()

    def events(self, kind):
        return [e for e in self.w.event_queue.queue if e["type"] == kind]

    def buttons(self):
        return [(e["controller_side"], e["button"], e["state"]) for e in self.events("button")]

    def unplug_left(self):
        self.devices.pop(0)
        self.w.process_input_batch([f.remove(self.left.instance)])
        self.assertEqual(self.w.device_slots, (None, self.right.instance))

    def test_right_default_is_not_remapped_when_only_left_was_configured(self):
        """左だけボタン1を1鍵へ割り当てる。右のボタン1は右2鍵のまま。"""
        self.capture(self.left, 0, 1, "p1_k1")
        self.w.process_input_batch([f.button(self.right.instance, 1, 1), up(self.right, 1, 1)])
        expected = [(1, 1, "down"), (1, 1, "up")]
        self.assertEqual(self.buttons(), expected)
        self.unplug_left()
        self.w.process_input_batch([f.button(self.right.instance, 0, 1), up(self.right, 0, 1)])
        self.assertEqual(self.buttons(), expected + expected)
        self.assertEqual(self.w.today_keys, 2)

    def test_right_key_stays_down_when_left_disconnects(self):
        """右3鍵を押下中に左を抜いても、実際に右を離すまでは up を出さない。"""
        self.w.process_input_batch([f.button(self.right.instance, 1, 2)])
        self.assertEqual(self.buttons(), [(1, 2, "down")])
        self.unplug_left()
        self.assertEqual(self.buttons(), [(1, 2, "down")])
        self.w.process_input_batch([up(self.right, 0, 2)])
        self.assertEqual(self.buttons(), [(1, 2, "down"), (1, 2, "up")])
        self.assertEqual(self.w.today_keys, 1)

    def test_right_scratch_hold_survives_left_disconnect(self):
        """右スクラッチの繰り返し送信を、左の切断で停止させない。"""
        self.capture(self.right, 1, 8, "p2_scr_up")
        self.w.process_input_batch([f.button(self.right.instance, 1, 8)])
        self.assertEqual([e["value"] for e in self.events("axis")], [1])
        self.unplug_left()
        self.assertEqual([e["value"] for e in self.events("axis")], [1])
        self.assertTrue(self.w.held_axis_button_events)
        self.w.process_input_batch([up(self.right, 0, 8)])
        self.assertEqual([e["value"] for e in self.events("axis")], [1, 0])
        self.assertFalse(self.w.held_axis_button_events)
        self.assertEqual(self.w.today_others, 1)

    def test_automatic_dp_keeps_pair_after_sdvx_interruption(self):
        """左の抜き差しで列挙順が変わった状態から自動DP→SDVX→自動DPと遷移。"""
        self.unplug_left()
        new_left = f.Pad(13, self.left.name, self.left.guid)
        self.devices.append(new_left)
        self.w.process_input_batch([f.add(1)])
        pair = (new_left.instance, self.right.instance)
        self.assertEqual(self.w.device_slots, pair)
        self.devices.append(self.sdvx)
        self.w.process_input_batch([f.add(2)])
        self.assertEqual(self.w.active_mode, f.playmode.sdvx)
        self.devices.pop()
        self.w.process_input_batch([f.remove(self.sdvx.instance)])
        self.assertEqual(self.w.active_mode, f.playmode.iidx_dp)
        self.assertTrue(self.w.auto_mode_active)
        self.w.process_input_batch([f.button(self.right.instance, 0, 2), up(self.right, 0, 2)])
        self.assertEqual(self.buttons(), [(1, 2, "down"), (1, 2, "up")])
        self.assertEqual(self.w.device_slots, pair)


if __name__ == "__main__":
    unittest.main()
