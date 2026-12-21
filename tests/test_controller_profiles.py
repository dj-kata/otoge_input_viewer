"""Exercise real window, settings and event routing with simulated SDL devices."""
from importlib.machinery import SourceFileLoader
from importlib.util import module_from_spec, spec_from_loader
import os
from pathlib import Path
import pickle
import tempfile
import unittest
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame
from PySide6.QtWidgets import QApplication, QDialog

from src.settings import ControllerProfilesDialog, Settings, SettingsDialog, playmode


ENTRY = Path(__file__).resolve().parents[1] / "otoge_input_viewer.pyw"


class Pad:
    def __init__(self, instance, name, guid):
        self.instance = instance
        self.name = name
        self.guid = guid

    def get_instance_id(self):
        return self.instance

    def get_guid(self):
        return self.guid

    def get_name(self):
        return self.name

    def quit(self):
        pass


def button(instance, joy, number=2):
    return pygame.event.Event(pygame.JOYBUTTONDOWN, instance_id=instance, joy=joy, button=number)


def add(index):
    return pygame.event.Event(pygame.JOYDEVICEADDED, device_index=index)


def remove(instance):
    return pygame.event.Event(pygame.JOYDEVICEREMOVED, instance_id=instance)


class ControllerProfilesTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.qt = QApplication.instance() or QApplication([])
        with tempfile.TemporaryDirectory() as temp:
            loader = SourceFileLoader("oiv_app_test", str(ENTRY))
            cls.module = module_from_spec(spec_from_loader(loader.name, loader))
            original = os.getcwd()
            os.chdir(temp)
            try:
                loader.exec_module(cls.module)
            finally:
                os.chdir(original)
                for handler in cls.module.logger.handlers[:]:
                    cls.module.logger.removeHandler(handler)
                    handler.close()

    def setUp(self):
        self.original_dir = os.getcwd()
        self.temp = tempfile.TemporaryDirectory()
        os.chdir(self.temp.name)
        self.addCleanup(self.temp.cleanup)
        self.addCleanup(os.chdir, self.original_dir)
        Path("html").mkdir()
        self.a = Pad(11, "Controller A", "aabb")
        self.b = Pad(21, "Controller B", "ccdd")
        self.devices = []
        self.window_class = self.module.JoystickWebSocketServer
        for target, replacement in [
            ("pygame.init", lambda: None),
            ("pygame.joystick.init", lambda: None),
            ("pygame.joystick.get_count", lambda: len(self.devices)),
            ("pygame.joystick.Joystick", lambda index: self.devices[index]),
        ]:
            patcher = patch(target, side_effect=replacement)
            patcher.start()
            self.addCleanup(patcher.stop)
        for name in ("start_monitor", "start_threads", "check_updates"):
            patcher = patch.object(self.window_class, name)
            patcher.start()
            self.addCleanup(patcher.stop)

    def open_window(self):
        window = self.window_class()
        self.addCleanup(window.deleteLater)
        return window

    def configured(self, *devices):
        settings = Settings()
        settings.controller_profiles = {
            ("aabb", "Controller A"): "sdvx",
            ("ccdd", "Controller B"): "iidx_sp",
        }
        settings.save()
        self.devices[:] = devices
        return self.open_window()

    def test_startup_hotplug_reconnect_and_mode_counts(self):
        window = self.configured(self.a)
        self.assertEqual(window.active_mode, playmode.sdvx)
        window.process_input_batch([button(11, 0)])
        self.assertEqual(window.today_keys, 1)

        self.devices.append(self.b)
        window.process_input_batch([add(1), button(11, 0), button(21, 1)])
        self.assertEqual(window.active_mode, playmode.iidx_sp)
        self.assertEqual(window.device_slots, (21, None))
        self.assertEqual(window.today_keys, 1)
        self.assertEqual(window.mode_label.text(), "mode: iidx_sp（自動）")

        self.devices[:] = [self.a]
        window.process_input_batch([remove(21)])
        self.assertEqual(window.active_mode, playmode.sdvx)
        self.assertEqual(window.today_keys, 1)
        self.devices.clear()
        window.process_input_batch([remove(11)])
        self.assertEqual(window.active_mode, playmode.iidx_sp)
        self.assertFalse(window.auto_mode_active)
        self.devices[:] = [Pad(99, "Controller A", "AABB")]
        window.process_input_batch([add(0), button(99, 0)])
        self.assertEqual(window.active_mode, playmode.sdvx)
        self.assertEqual(window.today_keys, 2)
        self.assertEqual(window.settings.playmode, playmode.iidx_sp)

    def test_switch_releases_held_buttons_without_extra_counts(self):
        window = self.configured(self.a)
        window.process_input_batch([button(11, 0)])
        self.devices.append(self.b)
        window.process_input_batch([add(1)])
        events = list(window.event_queue.queue)
        buttons = [event for event in events if event["type"] == "button"]
        self.assertEqual([(e["button"], e["state"]) for e in buttons], [(2, "down"), (2, "up")])
        self.assertNotIn(buttons[-1], window.calc_queue.queue)
        self.assertEqual(window.today_keys, 0)

    def test_initial_add_events_do_not_steal_selection_and_change_works(self):
        window = self.configured(self.a, self.b)
        window.process_input_batch([add(0), add(1)])
        self.assertEqual(window.active_mode, playmode.sdvx)
        window.change_joystick(0)
        self.assertEqual(window.active_mode, playmode.iidx_sp)
        window.change_joystick(0)
        self.assertEqual(window.active_mode, playmode.sdvx)

    def test_registration_dialog_saves_produces_next_startup_and_can_remove(self):
        self.devices[:] = [self.a]
        window = self.open_window()

        def edit(dialog):
            combo = dialog.combos[("aabb", "Controller A")]
            combo.setCurrentIndex(combo.findData("sdvx"))
            return QDialog.Accepted

        with patch.object(ControllerProfilesDialog, "exec", edit):
            window.open_controller_profiles()
        self.assertEqual(window.active_mode, playmode.sdvx)
        self.assertEqual(self.open_window().active_mode, playmode.sdvx)
        self.devices.clear()
        window.process_input_batch([remove(11)])

        def clear(dialog):
            dialog.combos[("aabb", "Controller A")].setCurrentIndex(0)
            return QDialog.Accepted

        with patch.object(ControllerProfilesDialog, "exec", clear):
            window.open_controller_profiles()
        self.assertFalse(Settings().controller_profiles)

    def test_cancel_does_not_save(self):
        self.devices[:] = [self.a]
        window = self.open_window()
        with patch.object(ControllerProfilesDialog, "exec", return_value=QDialog.Rejected):
            window.open_controller_profiles()
        self.assertEqual(window.settings.controller_profiles, {})

    def test_disable_automatic_leaves_manual_mode_and_no_server_restart(self):
        window = self.configured(self.a)

        def disable(dialog):
            dialog.auto_controller_mode_check.setChecked(False)
            dialog.playmode_group.button(playmode.iidx_dp.value).setChecked(True)
            dialog.save()
            return dialog.result()
        with patch.object(SettingsDialog, "exec", disable):
            with patch.object(window, "toggle_server") as restart:
                window.open_settings_dialog()
                restart.assert_not_called()
        self.assertEqual(window.active_mode, playmode.iidx_dp)
        self.assertFalse(window.auto_mode_active)
        self.assertEqual(self.open_window().active_mode, playmode.iidx_dp)

    def test_dp_uses_instance_id_after_removal_changes_indices(self):
        settings = Settings()
        settings.playmode = playmode.iidx_dp
        settings.connected_idx = [0, 1]
        settings.save()
        self.devices[:] = [self.a, self.b]
        window = self.open_window()
        self.devices[:] = [self.b]
        window.process_input_batch([remove(11), button(21, 0)])
        buttons = [e for e in window.event_queue.queue if e["type"] == "button"]
        self.assertEqual(buttons[-1]["controller_side"], 1)
        self.assertEqual(window.device_slots, (None, 21))

    def test_autodp_reconnect_preserves_other_side(self):
        settings = Settings()
        settings.controller_profiles = {("aabb", "Controller A"): "iidx_dp"}
        settings.save()
        self.devices[:] = [self.a, Pad(12, self.a.name, self.a.guid), self.b]
        window = self.open_window()
        self.assertEqual(window.device_slots, (11, 12))
        self.devices[:] = [self.a]
        window.process_input_batch([remove(12), remove(21)])
        self.devices.append(Pad(73, self.a.name, self.a.guid))
        window.process_input_batch([add(1)])
        self.assertEqual(window.active_mode, playmode.iidx_dp)
        self.assertEqual(window.device_slots, (11, 73))

    def test_legacy_key_config_still_matches_after_index_change(self):
        window = self.configured(self.a)
        window.settings.key_config = {"sdvx": {"fx_r": {
            "controller_name": self.a.name, "controller_id": 2,
            "event_type": "button", "control_id": 7,
        }}}
        window.process_input_batch([button(11, 0, number=7)])
        outputs = [e for e in window.event_queue.queue if e["type"] == "button"]
        self.assertEqual(outputs[-1]["button"], 6)
        self.assertEqual(window.today_keys, 1)

    def test_same_name_different_guids_have_separate_profiles(self):
        settings = Settings()
        settings.controller_profiles = {
            ("aabb", "Controller A"): "sdvx",
            ("ccdd", "Controller A"): "iidx_sp",
        }
        settings.save()
        self.devices[:] = [self.a, Pad(21, self.a.name, self.b.guid)]
        window = self.open_window()
        window.change_joystick(0)
        self.assertEqual(window.device_slots, (21, None))
        self.assertEqual(window.active_mode, playmode.iidx_sp)

    def test_regular_input_does_not_enumerate_devices(self):
        window = self.configured(self.a)
        with patch("pygame.joystick.get_count") as scan:
            window.process_input_batch([button(11, 0)])
        scan.assert_not_called()
        self.assertEqual(window.today_keys, 1)

    def test_missing_manual_dp_device_does_not_reuse_its_index(self):
        settings = Settings()
        settings.playmode = playmode.iidx_dp
        settings.connected_idx = [0, 1]
        sdvx = Pad(42, "SDVX", "ee00")
        settings.controller_profiles = {(sdvx.guid, sdvx.name): "sdvx"}
        settings.save()
        self.devices[:] = [self.a, self.b]
        window = self.open_window()
        window.change_joystick(0)
        self.assertEqual(window.device_slots, (21, 11))
        self.devices.append(sdvx)
        window.process_input_batch([add(2)])
        self.assertEqual(window.active_mode, playmode.sdvx)
        self.devices[:] = [self.b, self.a]
        window.process_input_batch([remove(42)])
        self.assertEqual(window.device_slots, (21, 11))
        self.devices.append(sdvx)
        window.process_input_batch([add(2)])
        spare = Pad(29, "Spare", "ffbb")
        self.devices[:] = [spare, self.a, sdvx]
        window.process_input_batch([remove(21), add(0)])
        self.devices.pop()
        window.process_input_batch([remove(42)])
        self.assertEqual(window.device_slots, (None, 11))

    def test_unplug_without_up_preserves_other_device_and_keyboard_holds(self):
        self.devices[:] = [self.a, self.b]
        window = self.open_window()
        window.settings.key_config = {"iidx_sp": {
            "k1": {"controller_name": self.b.name, "controller_id": 1, "event_type": "button", "control_id": 7},
            "scr_up": {"controller_name": self.b.name, "controller_id": 1, "event_type": "button", "control_id": 8},
            "scr_down": {"event_type": "keyboard", "control_id": 65},
            "k3": {"event_type": "keyboard", "control_id": 66},
        }}
        window.process_input_batch([button(11, 0, 1), button(21, 1, 7), button(21, 1, 8)])
        window.process_mapped_keyboard_event(65, True)
        window.process_mapped_keyboard_event(66, True)
        counts = (window.today_keys, window.today_others)
        self.devices.pop()
        window.process_input_batch([remove(21)])
        ups = [e for e in window.event_queue.queue if e["type"] == "button" and e["state"] == "up"]
        self.assertEqual([(e["controller_side"], e["button"]) for e in ups], [(0, 0)])
        self.assertFalse(any(e.get("state") == "up" for e in window.calc_queue.queue))
        self.assertEqual(window.pressed_output.keys(), {(0, 1), (0, 2)})
        self.assertEqual(len(window.held_axis_button_events), 1)
        self.assertEqual(next(iter(window.held_axis_button_events))[0], ("keyboard", 65))
        self.assertEqual((window.today_keys, window.today_others), counts)

    def test_old_settings_preserve_modes_and_mappings(self):
        old = Settings.__new__(Settings)
        old.playmode = playmode.iidx_dp
        old.connected_idx = [0, 1]
        old.key_config = {"iidx_dp": {"p1_k1": {"event_type": "keyboard", "control_id": 65}}}
        Path("oiv_conf.pkl").write_bytes(pickle.dumps(old))
        self.devices[:] = [self.a, self.b]
        window = self.open_window()
        self.assertEqual(window.settings.key_config, old.key_config)
        self.assertEqual(window.settings.controller_profiles, {})
        self.assertEqual(window.active_mode, playmode.iidx_dp)
        self.assertEqual(window.device_slots, (11, 21))
