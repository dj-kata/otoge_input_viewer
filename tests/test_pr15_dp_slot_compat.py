"""PR #15 / 3933377 で片側の割り当てが反対側に移る2通りの再現手順。"""
import unittest
from unittest.mock import patch

if __package__:
    from . import test_controller_profiles as f
else:
    import test_controller_profiles as f

from PySide6.QtWidgets import QMessageBox
from src.key_config import KeyConfigDialog


class DPSlotCompatibilityTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        f.ControllerProfilesTest.setUpClass()
        cls.addClassCleanup(f.ControllerProfilesTest.tearDownClass)

    def setUp(self):
        self.f = f.ControllerProfilesTest()
        self.addCleanup(self.f.doCleanups)
        self.f.setUp()
        self.left = self.f.a
        self.right = f.Pad(12, self.left.name, self.left.guid)
        self.sdvx = self.f.b
        self.f.devices[:] = [self.left, self.right]
        self.s = f.Settings()
        self.s.playmode = f.playmode.iidx_dp
        self.s.connected_idx = [0, 1]
        self.s.controller_profiles = {
            (self.left.guid, self.left.name): "iidx_dp",
            (self.sdvx.guid, self.sdvx.name): "sdvx",
        }

    def tap(self, w, pad, index):
        """ボタン番号1を1回押し、今回出力された鍵盤イベントだけを返す。"""
        before = len(w.event_queue.queue)
        w.process_input_batch([
            f.button(pad.instance, index, 1),
            f.pygame.event.Event(
                f.pygame.JOYBUTTONUP, instance_id=pad.instance, joy=index, button=1
            ),
        ])
        return [
            (e["controller_side"], e["button"], e["state"])
            for e in list(w.event_queue.queue)[before:] if e["type"] == "button"
        ]

    def check_sides(self, w):
        self.assertEqual(w.active_mode, f.playmode.iidx_dp)
        self.assertEqual(w.device_slots, (self.left.instance, self.right.instance))
        left_1 = [(0, 0, "down"), (0, 0, "up")]
        right_2 = [(1, 1, "down"), (1, 1, "up")]
        # 設定が消えてテストが通ることを防ぐため、左の割り当ても検査する。
        self.assertEqual(self.tap(w, self.left, 0), left_1)
        self.assertEqual(self.tap(w, self.right, 1), right_2)
        self.f.devices.pop(0)
        w.process_input_batch([f.remove(self.left.instance)])
        self.assertEqual(w.device_slots, (None, self.right.instance))
        before = w.today_keys
        self.assertEqual(self.tap(w, self.right, 0), right_2)
        self.assertEqual(w.today_keys, before + 1)

    def test_old_left_only_binding_does_not_move_to_remaining_right(self):
        """main由来のキー設定には controller_guid と controller_slot がない。"""
        self.s.key_config = {"iidx_dp": {"p1_k1": {
            "controller_name": self.left.name, "controller_id": 0,
            "event_type": "button", "control_id": 1,
            "direction": None, "invert_axis": False,
        }}}
        self.s.save()
        self.check_sides(self.f.open_window())

    def capture_left_while_sdvx_active(self, w, index):
        dialog = KeyConfigDialog(w, w.settings, initial_mode=w.active_mode.name)
        w.key_config_dialog = dialog
        try:
            dialog.mode_combo.setCurrentIndex(dialog.mode_combo.findData("iidx_dp"))
            dialog.start_capture("p1_k1")
            self.tap(w, self.left, index)
            self.assertIsNone(dialog.capture_target_id)
            with patch.object(QMessageBox, "information"):
                dialog.save()
        finally:
            w.key_config_dialog = None
            w.reset_input_state()
            dialog.deleteLater()

    def test_dp_binding_captured_while_sdvx_active_keeps_its_side(self):
        """SDVX使用中にダイアログのモードをDPに切り替え、左1鍵を登録する。"""
        self.s.save()
        w = self.f.open_window()
        self.assertEqual(w.device_slots, (self.left.instance, self.right.instance))
        self.f.devices.append(self.sdvx)
        w.process_input_batch([f.add(2)])
        self.assertEqual(w.active_mode, f.playmode.sdvx)

        self.capture_left_while_sdvx_active(w, 0)
        self.f.devices.pop()
        w.process_input_batch([f.remove(self.sdvx.instance)])
        self.check_sides(w)

    def test_first_dp_binding_before_sdvx_at_index_zero_disconnects(self):
        """DP未使用のままSDVXで起動し、登録後に先頭のSDVXを外す。"""
        self.f.devices[:] = [self.sdvx, self.left, self.right]
        self.s.playmode = f.playmode.iidx_sp
        self.s.connected_idx = [None, None]
        self.s.save()
        w = self.f.open_window()
        self.assertEqual(w.active_mode, f.playmode.sdvx)
        self.capture_left_while_sdvx_active(w, 1)
        self.assertEqual(w.device_slots, (self.sdvx.instance, None))
        self.f.devices.pop(0)
        w.process_input_batch([f.remove(self.sdvx.instance)])
        self.check_sides(w)
        saved = f.Settings().key_config["iidx_dp"]["p1_k1"]
        self.assertEqual(saved.get("controller_slot"), 0)


if __name__ == "__main__":
    unittest.main()
