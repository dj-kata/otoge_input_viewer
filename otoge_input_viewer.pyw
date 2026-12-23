# 新処理方式のテスト用
import pygame
import websockets
import asyncio
import json
import threading
import ctypes
from queue import Queue
import os
import sys
import json
import time
from collections import Counter, defaultdict
from copy import copy
from datetime import datetime
import logging, logging.handlers
from src.settings import ControllerProfilesDialog, Settings, playmode, SettingsDialog
from src.controller_profiles import Controller, automatic_selection
from src.key_config import (
    KeyConfigDialog,
    event_to_spec,
    spec_key,
    spec_matches,
    same_physical_control,
    target_definitions,
    target_to_event_data,
)
from src.update import GitHubUpdater
from src.count_history import CountHistory
from src.html_catalog import HtmlCatalogWindow
from src.html_server import create_html_server
from src.axis_input import axis_motion_direction
from src.keyboard_input import keyboard_state_transitions
import traceback
import urllib
import webbrowser
from pathlib import Path
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QAction, QIcon
from PySide6.QtWidgets import (
    QApplication,
    QGridLayout,
    QLabel,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

os.makedirs("log", exist_ok=True)
logger = logging.getLogger(__name__)
logger.setLevel(logging.DEBUG)
hdl = logging.handlers.RotatingFileHandler(
    f"log/{os.path.basename(__file__).split('.')[0]}.log",
    encoding="utf-8",
    maxBytes=1024 * 1024 * 2,
    backupCount=1,
)
hdl.setLevel(logging.DEBUG)
hdl_formatter = logging.Formatter(
    "%(asctime)s %(filename)s:%(lineno)5d %(funcName)s() [%(levelname)s] %(message)s"
)
hdl.setFormatter(hdl_formatter)
logger.addHandler(hdl)

try:
    with open("version.txt", "r") as f:
        SWVER = f.readline().strip()
except Exception:
    SWVER = "v?.?.?"


class JoystickWebSocketServer(QMainWindow):
    label_update_requested = Signal(object, str, str)
    button_enabled_requested = Signal(object, bool)
    counter_update_requested = Signal()
    controller_display_requested = Signal()
    key_config_event_received = Signal(dict)
    server_error_requested = Signal(str)

    def __init__(self):
        super().__init__()
        self.time_start = time.perf_counter()
        self.setWindowTitle("Otoge Input Viewer")
        self.setWindowIcon(QIcon("src/icon.ico"))
        self.label_update_requested.connect(self.set_label_text)
        self.button_enabled_requested.connect(self.set_button_enabled)
        self.counter_update_requested.connect(self.update_counter_display)
        self.controller_display_requested.connect(self.update_controller_display)
        self.server_error_requested.connect(self.show_server_error)
        self.scratch_queue = Queue()  # スクラッチだけoff用処理も入れるため分ける
        self.calc_queue = Queue()  # 計算用のキュー、全イベントをここに流す
        self.event_queue = Queue()  # HTMLへの出力をすべてここに通す
        self.running = False
        self.clients = set()
        self.today_notes = 0  # 合計
        self.today_keys = 0  # 鍵盤部分
        self.today_others = 0  # スクラッチとかツマミとかピックとか
        self.mode_display_counts = {}
        self.mode_session_counts = {}
        # スクラッチ判定用
        self.pre_scr_val = {}
        self.pre_scr_direction = {}
        self.pre_mapped_axis_direction = {}
        self.pre_event_axis_val = {}
        self.pre_event_axis_cache = {}
        self.mapped_button_axis_state = {}
        self.mapped_button_axis_direction = {}
        self.held_axis_button_events = {}
        self.held_axis_button_lock = threading.Lock()
        self.keyboard_key_states = {}
        self.get_async_key_state = None
        if sys.platform == "win32":
            self.get_async_key_state = ctypes.windll.user32.GetAsyncKeyState
        self.list_density = []
        self.density_lock = threading.Lock()
        self.settings = Settings()
        self.active_mode = self.settings.playmode
        self.input_lock = threading.RLock()
        self.monitor_stop = threading.Event()
        self.devices = {}
        self.device_names = Counter()
        self.device_models = Counter()
        self.device_slots = (None, None)
        # An automatic mode may temporarily occupy both display slots.
        self.manual_device_slots = (None, None)
        self.automatic_dp_slots = (None, None)
        self.legacy_dp_source_slots = {}
        self.auto_mode_active = False
        self.pressed_output = {}
        self.application_dir = (
            Path(sys.executable).resolve().parent
            if getattr(sys, "frozen", False)
            else Path(__file__).resolve().parent
        )
        self.html_dir = self.application_dir / "html"
        self.html_server = None
        self.html_server_thread = None
        self.html_server_port = self.settings.port + 1
        self.count_history = CountHistory()
        self.load_count_log_state()
        logger.debug(f"settings = {self.settings.__dict__}")

        self.key_config_dialog = None
        self.html_catalog_window = None

        self.move(self.settings.lx, self.settings.ly)

        self.setup_gui()
        if self.settings.lw > 0 and self.settings.lh > 0:
            self.resize(self.settings.lw, self.settings.lh)
        self.update_counter_display()
        self.init_pygame()
        self.start_monitor()
        self.start_threads()
        logger.debug("started!")
        if self.settings.auto_update:
            self.check_updates()

    def check_updates(self, always_disp_dialog=False):
        updater = GitHubUpdater(
            github_author="dj-kata",
            github_repo="otoge_input_viewer",
            zipfile_basename="otoge_input_viewer",
            current_version=SWVER,
            main_exe_name="otoge_input_viewer.exe",
            updator_exe_name="otoge_input_viewer.exe",
        )
        updater.check_and_update(show_no_update=always_disp_dialog)

    def get_uptime(self):
        """アプリの起起動時を文字列として返す

        Returns:
            str: HH:MM:SS形式の文字列
        """
        uptime = time.perf_counter() - self.time_start
        uptime_h = int(uptime // 3600)
        uptime_m = int((uptime - uptime_h * 3600) // 60)
        uptime_s = int((uptime - uptime_h * 3600 - uptime_m * 60))
        uptime_str = f"{uptime_h:02d}:{uptime_m:02d}:{uptime_s:02d}"
        return uptime_str

    def load_count_log_state(self):
        mode_name = self.active_mode.name
        if not self.settings.count_log_enabled:
            self.mode_display_counts[mode_name] = {"key": 0, "other": 0}
            self.mode_session_counts[mode_name] = {"key": 0, "other": 0}
            return
        if self.settings.count_log_auto_reset:
            counts = {"key": 0, "other": 0}
        else:
            counts = self.count_history.get_carryover(mode_name)
        self.mode_display_counts[mode_name] = dict(counts)
        self.mode_session_counts.setdefault(mode_name, {"key": 0, "other": 0})
        self.apply_mode_counts(mode_name)

    def apply_mode_counts(self, mode_name):
        counts = self.mode_display_counts.setdefault(mode_name, {"key": 0, "other": 0})
        self.today_keys = counts["key"]
        self.today_others = counts["other"]
        self.today_notes = self.today_keys + self.today_others

    def store_current_mode_counts(self):
        self.mode_display_counts[self.active_mode.name] = {
            "key": self.today_keys,
            "other": self.today_others,
        }

    def switch_counter_mode(self, mode_name):
        if mode_name not in self.mode_display_counts:
            if self.settings.count_log_enabled and not self.settings.count_log_auto_reset:
                self.mode_display_counts[mode_name] = self.count_history.get_carryover(
                    mode_name
                )
            else:
                self.mode_display_counts[mode_name] = {"key": 0, "other": 0}
        self.mode_session_counts.setdefault(mode_name, {"key": 0, "other": 0})
        self.apply_mode_counts(mode_name)
        self.counter_update_requested.emit()
        self.event_queue.put(self.notes_event())

    def notes_event(self):
        """HTMLビューへ送る打鍵数と内訳を作成する。"""
        other_label = "vol" if self.active_mode == playmode.sdvx else "scr"
        return {
            "type": "notes",
            "value": self.today_notes,
            "key": self.today_keys,
            "other": self.today_others,
            "other_label": other_label,
        }

    def increment_counter(self, count_key=False, count_other=False):
        if not count_key and not count_other:
            return
        mode_name = self.active_mode.name
        session_counts = self.mode_session_counts.setdefault(
            mode_name, {"key": 0, "other": 0}
        )
        if count_key:
            self.today_keys += 1
            if self.settings.count_log_enabled:
                session_counts["key"] += 1
        if count_other:
            self.today_others += 1
            if self.settings.count_log_enabled:
                session_counts["other"] += 1
        self.today_notes += 1
        self.store_current_mode_counts()
        self.counter_update_requested.emit()
        self.event_queue.put(self.notes_event())

    def current_monthly_total(self):
        if not self.settings.count_log_enabled:
            return None
        current_month = datetime.now().strftime("%Y/%m")
        monthly_total = self.count_history.monthly_total(
            self.active_mode.name, current_month
        )
        session_counts = self.mode_session_counts.get(
            self.active_mode.name, {"key": 0, "other": 0}
        )
        monthly_total += session_counts["key"] + session_counts["other"]
        if monthly_total <= 0:
            return None
        return current_month, monthly_total

    def tweet(self):
        """本日の打鍵数をTwitterに投稿する"""
        msg = f"notes: {self.today_notes}"
        if self.active_mode == playmode.sdvx:
            msg += f" (key: {self.today_keys}, vol: {self.today_others})\n"
        elif self.active_mode in (playmode.iidx_sp, playmode.iidx_dp):
            msg += f" (key: {self.today_keys}, scratch: {self.today_others})\n"
        monthly = self.current_monthly_total()
        if monthly is not None:
            month, total = monthly
            msg += f"({month}: {total:,})\n"
        msg += f"mode: {self.active_mode.name}\n"
        msg += f"uptime: {self.get_uptime()}\n#otoge_input_viewer\n"
        encoded_msg = urllib.parse.quote(f"{msg}")
        webbrowser.open(f"https://twitter.com/intent/tweet?text={encoded_msg}")

    def setup_gui(self):
        """GUIの設定を行う"""
        settings_menu = self.menuBar().addMenu("file")
        settings_menu.addAction(
            QAction("config", self, triggered=self.open_settings_dialog)
        )
        settings_menu.addAction(
            QAction("コントローラー登録…", self, triggered=self.open_controller_profiles)
        )
        settings_menu.addAction(
            QAction("key config", self, triggered=self.open_key_config_dialog)
        )
        settings_menu.addAction(
            QAction("update", self, triggered=lambda: self.check_updates(True))
        )
        settings_menu.addAction(
            QAction("reset counter", self, triggered=self.reset_counter)
        )
        settings_menu.addAction(QAction("tweet", self, triggered=self.tweet))
        self.menuBar().addAction(
            QAction("OBS用テンプレート", self, triggered=self.open_html_catalog)
        )

        central = QWidget(self)
        layout = QVBoxLayout(central)
        layout.setContentsMargins(6, 4, 6, 6)
        layout.setSpacing(2)
        layout.setAlignment(Qt.AlignTop)
        self.setCentralWidget(central)

        ctr_layout = QGridLayout()
        ctr_layout.setContentsMargins(0, 0, 0, 0)
        ctr_layout.setColumnStretch(0, 1)
        ctr_layout.setColumnStretch(1, 0)
        layout.addLayout(ctr_layout)

        # ジョイパッド情報
        self.joystick_info = []
        self.joystick_info.append(QLabel("接続ジョイパッド: なし"))
        ctr_layout.addWidget(self.joystick_info[0], 0, 0, alignment=Qt.AlignLeft)

        # コントローラ変更ボタン1
        self.change_joystick_btn = QPushButton("change")
        self.change_joystick_btn.clicked.connect(lambda: self.change_joystick(0))
        ctr_layout.addWidget(self.change_joystick_btn, 0, 1, alignment=Qt.AlignRight)

        # ジョイパッド情報
        self.joystick_info.append(QLabel("接続ジョイパッド: なし"))
        ctr_layout.addWidget(self.joystick_info[1], 1, 0, alignment=Qt.AlignLeft)

        # コントローラ変更ボタン2
        self.change_joystick_btn2 = QPushButton("change")
        self.change_joystick_btn2.clicked.connect(lambda: self.change_joystick(1))
        ctr_layout.addWidget(self.change_joystick_btn2, 1, 1, alignment=Qt.AlignRight)
        if self.active_mode != playmode.iidx_dp:
            self.change_joystick_btn2.setEnabled(False)

        # モード表示
        self.mode_label = QLabel(f"mode: {self.active_mode.name}")
        layout.addWidget(self.mode_label, alignment=Qt.AlignLeft)

        # ボタンカウンター
        self.counter_label = QLabel("notes: 0")
        layout.addWidget(self.counter_label, alignment=Qt.AlignLeft)

        # サーバー状態表示
        self.server_status = QLabel(f"WebSocket port: {self.settings.port}")
        layout.addWidget(self.server_status, alignment=Qt.AlignLeft)

        # uptime表示
        self.uptime_label = QLabel(f"uptime: 00:00:00")
        layout.addWidget(self.uptime_label, alignment=Qt.AlignLeft)

        # その他情報表示
        self.other_info = QLabel("")
        layout.addWidget(self.other_info, alignment=Qt.AlignLeft)

    def set_label_text(self, label, text, color=""):
        label.setText(text)
        label.setStyleSheet(f"color: {color};" if color else "")

    def set_button_enabled(self, button, enabled):
        button.setEnabled(enabled)

    def show_server_error(self, message):
        self.set_label_text(self.server_status, message, "red")
        QMessageBox.critical(self, "WebSocketサーバーエラー", message)

    def start_monitor(self):
        # ジョイパッド監視スレッド
        self.joystick_thread = threading.Thread(target=self.monitor_thread, daemon=True)
        self.joystick_thread.start()

    def start_threads(self):
        """スレッドの起動処理"""
        self.running = True
        self.start_html_server()
        # WebSocketサーバースレッド（初期状態では非起動）
        self.server_thread = threading.Thread(
            target=self.run_websocket_server, daemon=True
        )
        self.server_thread.start()

        # 皿処理スレッド
        self.density_thread = threading.Thread(target=self.thread_density, daemon=True)
        self.density_thread.start()

        # 計算用スレッド
        self.calc_thread = threading.Thread(target=self.thread_calc, daemon=True)
        self.calc_thread.start()

        # ボタン割当スクラッチの押しっぱなしを疑似的な連続回転として扱う
        self.axis_button_repeat_thread = threading.Thread(
            target=self.thread_axis_button_repeat, daemon=True
        )
        self.axis_button_repeat_thread.start()

        # 時計更新用スレッド
        self.uptime_thread = threading.Thread(target=self.thread_uptime, daemon=True)
        self.uptime_thread.start()
        self.update_server_status_display()

    def open_settings_dialog(self):
        """設定ウィンドウを開く"""
        edited = copy(self.settings)
        dialog = SettingsDialog(self, edited)
        if not dialog.exec():
            return
        with self.input_lock:
            previous_mode = self.active_mode
            previous_port = self.settings.port
            previous_log_enabled = self.settings.count_log_enabled
            self.settings = edited
            if not previous_log_enabled and self.settings.count_log_enabled:
                self.mode_session_counts = {}
                if self.settings.count_log_auto_reset:
                    self.mode_display_counts = {}
            self.select_controllers()
            if self.active_mode == previous_mode and self.settings.count_log_enabled != previous_log_enabled:
                self.switch_counter_mode(self.active_mode.name)
            self.settings.save()
            self.settings.write_websocket_settings()
        if previous_port != self.settings.port:
            self.toggle_server()

    def open_controller_profiles(self):
        with self.input_lock:
            connected = defaultdict(list)
            for device, _ in self.devices.values():
                connected[device.profile_id].append(device.index)
        dialog = ControllerProfilesDialog(self, connected, self.settings.controller_profiles)
        if dialog.exec():
            with self.input_lock:
                self.settings.controller_profiles = dialog.profiles()
                self.select_controllers()
                self.settings.save()

    def open_key_config_dialog(self):
        """キーイベント登録ウィンドウを開く"""
        dialog = KeyConfigDialog(self, self.settings, initial_mode=self.active_mode.name)
        self.key_config_dialog = dialog
        dialog.exec()
        with self.input_lock:
            self.key_config_dialog = None
            if self.active_mode == playmode.iidx_dp:
                self.remember_legacy_dp_sources(self.device_slots)
            self.reset_input_state()
        dialog.deleteLater()

    def open_html_catalog(self):
        """OBSへドラッグできるHTMLビューのカタログを開く。"""
        if (
            self.html_catalog_window is None
            or self.html_catalog_window.server_port != self.html_server_port
        ):
            if self.html_catalog_window is not None:
                self.html_catalog_window.close()
            self.html_catalog_window = HtmlCatalogWindow(
                self.html_dir, self.html_server_port, self
            )
        self.html_catalog_window.show()
        self.html_catalog_window.raise_()
        self.html_catalog_window.activateWindow()

    def update_controller_display(self):
        with self.input_lock:
            for label, instance in zip(self.joystick_info, self.device_slots):
                entry = self.devices.get(instance)
                if entry:
                    device, _ = entry
                    self.set_label_text(label, f"connected: {device.name} (ID: {device.index})", "blue")
                else:
                    self.set_label_text(label, "接続ジョイパッド: なし")
            self.change_joystick_btn.setEnabled(bool(self.devices))
            self.change_joystick_btn2.setEnabled(
                bool(self.devices) and self.active_mode == playmode.iidx_dp
            )
            suffix = "（自動）" if self.auto_mode_active else ""
            self.mode_label.setText(f"mode: {self.active_mode.name}{suffix}")

    def change_joystick(self, controller_pos):
        with self.input_lock:
            ids = [
                instance for instance, (device, _) in self.devices.items()
                if not (controller_pos == 1 and self.auto_mode_active)
                or self.settings.controller_profiles.get(device.profile_id)
                in (None, self.active_mode.name)
            ]
            if not ids:
                return
            slots = list(self.device_slots)
            previous = slots[controller_pos]
            other = slots[1 - controller_pos]
            if previous in ids:
                choice = ids[(ids.index(previous) + 1) % len(ids)]
            else:
                choice = next((instance for instance in ids if instance != other), ids[0])
            if choice == other:
                slots[1 - controller_pos] = previous
            slots[controller_pos] = choice
            if self.settings.auto_controller_mode and controller_pos == 0:
                device, _ = self.devices[choice]
                registered = self.settings.controller_profiles.get(device.profile_id)
                if registered is not None:
                    if self.auto_mode_active and registered == self.active_mode.name:
                        self.apply_controller_selection(self.active_mode, slots, automatic=True)
                    else:
                        self.select_controllers(preferred=choice)
                    return
            if controller_pos == 1 and self.auto_mode_active:
                # A DP secondary must not override the primary's registered mode.
                self.apply_controller_selection(self.active_mode, slots, automatic=True)
            else:
                if self.auto_mode_active:
                    slots = list(self.manual_device_slots)
                    if choice == slots[1 - controller_pos]:
                        slots[1 - controller_pos] = slots[controller_pos]
                    slots[controller_pos] = choice
                self.apply_controller_selection(self.settings.playmode, slots)
                self.settings.connected_idx = [
                    self.devices[instance][0].index if instance in self.devices else None
                    for instance in self.device_slots
                ]

    def refresh_controllers(self, added_indices=(), startup=False):
        """Enumerate on startup/hotplug only; incoming events use SDL instance IDs."""
        previous = self.devices
        devices = {}
        for index in range(pygame.joystick.get_count()):
            try:
                handle = pygame.joystick.Joystick(index)
                device = Controller(index, handle.get_instance_id(), handle.get_guid(), handle.get_name())
                devices[device.instance_id] = (device, handle)
            except pygame.error:
                logger.debug("コントローラーの取得に失敗 (index=%s)", index, exc_info=True)
        self.devices = devices
        self.device_names = Counter(device.name for device, _ in devices.values())
        self.device_models = Counter(device.profile_id for device, _ in devices.values())
        for instance in previous.keys() - devices.keys():
            self.release_controller_input(instance)
            try:
                previous[instance][1].quit()
            except pygame.error:
                logger.debug("切断済みコントローラーを解放できませんでした", exc_info=True)
        if not startup and previous.keys() == devices.keys():
            return  # pygame also queues add events for devices already enumerated at startup
        new_ids = devices.keys() - previous.keys()
        registered_additions = {
            device.index: instance for instance, (device, _) in devices.items()
            if instance in new_ids and device.profile_id in self.settings.controller_profiles
        }
        preferred = None if startup else next(
            (registered_additions[index] for index in added_indices if index in registered_additions),
            next(reversed(registered_additions.values()), None),
        )
        self.select_controllers(preferred=preferred, startup=startup)

    def select_controllers(self, preferred=None, startup=False):
        devices = [device for device, _ in self.devices.values()]
        if startup:
            by_index = {device.index: device.instance_id for device in devices}
            saved = self.settings.connected_idx
            self.manual_device_slots = tuple(by_index.get(index) for index in (saved + [None, None])[:2])
        self.manual_device_slots = tuple(
            instance if instance in self.devices else None for instance in self.manual_device_slots
        )
        self.automatic_dp_slots = tuple(
            instance if instance in self.devices else None for instance in self.automatic_dp_slots
        )
        if self.settings.auto_controller_mode:
            selection = automatic_selection(
                devices, self.settings.controller_profiles, self.device_slots, preferred,
                dp_slots=self.automatic_dp_slots if any(
                    instance is not None for instance in self.automatic_dp_slots
                ) else None,
            )
            if selection is not None:
                mode, slots = selection
                self.apply_controller_selection(playmode[mode], slots, automatic=True)
                return
        mode = self.settings.playmode
        slots = list(self.manual_device_slots)
        if slots[0] is None and (mode != playmode.iidx_dp or slots[1] is None):
            slots[0] = next(iter(self.devices), None)
        self.apply_controller_selection(mode, slots)

    def apply_controller_selection(self, mode, slots, automatic=False):
        primary, secondary = slots
        if mode != playmode.iidx_dp or primary == secondary:
            secondary = None
        slots = (primary, secondary)
        mode_changed = mode != self.active_mode
        if mode_changed:
            self.reset_input_state()
        else:
            # A device that keeps its side also keeps its held keys, axis
            # repeat, and release timing. Clear only routes that changed.
            changed = {
                instance
                for old, new in zip(self.device_slots, slots) if old != new
                for instance in (old, new) if instance is not None
            }
            if automatic and not self.auto_mode_active:
                changed.update(self.devices.keys() - set(slots))
            for instance in sorted(changed):
                self.release_controller_input(instance)
        self.device_slots = slots
        self.auto_mode_active = automatic
        if not automatic:
            self.manual_device_slots = slots
        elif mode == playmode.iidx_dp:
            self.automatic_dp_slots = slots
        if mode == playmode.iidx_dp:
            self.remember_legacy_dp_sources(slots)
        if mode_changed:
            self.store_current_mode_counts()
            self.active_mode = mode
            self.switch_counter_mode(mode.name)
        self.controller_display_requested.emit()

    def remember_legacy_dp_sources(self, slots):
        """Resolve old bindings from two live inputs before one disappears."""
        if not all(instance in self.devices for instance in slots):
            return
        pair = [self.devices[instance][0] for instance in slots]
        if pair[0].name != pair[1].name:
            return
        by_index = {device.index: side for side, device in enumerate(pair)}
        config = self.settings.key_config.get(playmode.iidx_dp.name, {})
        for spec in config.values():
            if not spec or spec.get("controller_slot") in (0, 1):
                continue
            if spec.get("controller_name") != pair[0].name:
                continue
            guid = spec.get("controller_guid")
            # An old name-only assignment is ambiguous on names alone; an
            # assignment with a GUID needs a slot only for an identical model.
            if guid is not None and not all(device.profile_id[0] == guid for device in pair):
                continue
            side = by_index.get(spec.get("controller_id"))
            if side is not None:
                key = (guid, *spec_key(spec))
                self.legacy_dp_source_slots.setdefault(key, side)

    def reset_input_state(self):
        # Release old inputs without counting them or treating them as real release times.
        for side, button in sorted(self.pressed_output):
            self.event_queue.put({"type": "button", "button": button, "state": "up", "controller_side": side})
        self.pressed_output.clear()
        with self.held_axis_button_lock:
            for event_data in self.held_axis_button_events.values():
                self.event_queue.put(dict(event_data, value=0))
            self.held_axis_button_events.clear()
        self.pre_scr_val.clear()
        self.pre_scr_direction.clear()
        self.pre_mapped_axis_direction.clear()
        self.pre_event_axis_val.clear()
        self.pre_event_axis_cache.clear()
        self.mapped_button_axis_state.clear()
        self.mapped_button_axis_direction.clear()
        self.keyboard_key_states.clear()
        self.calc_queue.put({"type": "controller_change"})

    def release_controller_input(self, instance):
        """Release one removed or rerouted device without touching the other side."""
        for (side, button), owners in tuple(self.pressed_output.items()):
            if instance not in owners:
                continue
            owners.remove(instance)
            if not owners:
                del self.pressed_output[(side, button)]
                self.event_queue.put({"type": "button", "button": button, "state": "up", "controller_side": side})
                self.calc_queue.put({"type": "cancel_button", "button": button, "controller_side": side})
        with self.held_axis_button_lock:
            for hold_key in tuple(self.held_axis_button_events):
                if hold_key[0] == instance:
                    self.release_axis_button(hold_key)
        for cache in (
            self.pre_scr_val, self.pre_scr_direction,
            self.pre_mapped_axis_direction, self.pre_event_axis_val, self.pre_event_axis_cache,
            self.mapped_button_axis_state, self.mapped_button_axis_direction,
        ):
            for key in tuple(cache):
                if key[0] == instance:
                    del cache[key]

    def init_pygame(self):
        """初回起動時のコントローラ初期化処理"""
        pygame.init()
        pygame.joystick.init()
        self.refresh_controllers(startup=True)

    def thread_density(self):
        """scratch処理用スレッド。リリース/密度の送信及び皿オフの扱いを入れる。scratch_queueのデータを受信してevent_queueに送る。"""
        print("scratch thread start")
        time_last_sent = 0  # 最後に送信した時間
        while True:
            cur_time = time.perf_counter()
            if cur_time - time_last_sent > self.settings.density_interval:  # 各種出力
                cutoff = cur_time - self.settings.density_interval
                with self.density_lock:
                    self.list_density = [
                        timestamp
                        for timestamp in self.list_density
                        if timestamp >= cutoff
                    ]
                    density = (
                        len(self.list_density) / self.settings.density_interval
                    )
                event_data = {"type": "density", "value": f"{density:.1f}"}
                self.event_queue.put(event_data)
                time_last_sent = cur_time
            time.sleep(0.1)

    def thread_calc(self):
        """release及びdensityの計算用スレッド。"""
        SEND_INTERVAL = 0.5  # 送信周期
        time_last_active = defaultdict(int)  # 各鍵盤で最後にpushされた時刻を記録。
        list_allkeys = []  # 全鍵盤用のログ保存リスト
        list_eachkey = defaultdict(list)
        list_last_scratch = defaultdict(str)  # 最後にどの向きだったか, axisごとに用意
        print("calc thread start")
        while True:
            tmp = self.calc_queue.get()
            cur_time = time.perf_counter()
            if tmp["type"] == "controller_change":
                time_last_active.clear()
                list_last_scratch.clear()
                continue
            if tmp["type"] == "cancel_button":
                time_last_active.pop(tmp["button"] + tmp["controller_side"] * 7, None)
                continue
            if tmp["type"] == "button":  # 鍵盤
                key = tmp["button"] + tmp["controller_side"] * 7  # どの鍵盤か
                if tmp["state"] == "down":
                    time_last_active[key] = cur_time
                    with self.density_lock:
                        # LNは関係なく密度計算には使う
                        self.list_density.append(cur_time)
                else:
                    tmp_release = cur_time - time_last_active[key]
                    if tmp_release < self.settings.ln_threshold / 1000:
                        list_allkeys.append(tmp_release)
                        list_eachkey[key].append(tmp_release)
                        # リリース出力
                        if len(list_allkeys) > self.settings.size_release_hist:
                            list_allkeys.pop(0)
                        release = sum(list_allkeys) / len(list_allkeys)
                        event_data = {
                            "type": "release",
                            "value": f"{release * 1000:.1f}",
                        }
                        self.event_queue.put(event_data)

                        if len(list_eachkey[key]) > self.settings.size_release_key_hist:
                            list_eachkey[key].pop(0)
                        release = sum(list_eachkey[key]) / len(list_eachkey[key])
                        event_data = {
                            "type": "release_eachkey",
                            "button": key,
                            "value": f"{release * 1000:.1f}",
                        }
                        self.event_queue.put(event_data)

            elif tmp["type"] == "axis":  # スクラッチ
                if tmp["direction"] != list_last_scratch[tmp["axis"]]:
                    with self.density_lock:
                        self.list_density.append(cur_time)
                list_last_scratch[tmp["axis"]] = tmp["direction"]

    def thread_uptime(self):
        """uptimeの表示更新用スレッド"""
        while True:
            uptime = self.get_uptime()
            self.label_update_requested.emit(self.uptime_label, f"uptime: {uptime}", "")
            time.sleep(1)

    def is_valid_default_event(self, event):
        ret = False
        if event.type == pygame.JOYBUTTONDOWN:
            if self.active_mode == playmode.iidx_sp:
                if event.button <= 6:
                    ret = True
            elif self.active_mode == playmode.iidx_dp:
                if event.button <= 6:
                    ret = True
            elif self.active_mode == playmode.sdvx:
                if event.button >= 1 and event.button <= 6:
                    ret = True
        elif event.type == pygame.JOYAXISMOTION:
            if self.active_mode in (playmode.iidx_sp, playmode.iidx_dp):
                if event.axis == 0:
                    ret = True
            elif self.active_mode == playmode.sdvx:
                if event.axis in (0, 1):
                    ret = True
        elif event.type == pygame.JOYBUTTONUP:
            ret = True
        if self.settings.debug_mode:
            logger.debug(f"event = {event}")
            logger.debug(f"ret = {ret}")
        return ret

    def has_key_config(self):
        mode_config = getattr(self.settings, "key_config", {}).get(
            self.active_mode.name, {}
        )
        return any(spec.get("event_type") for spec in mode_config.values() if spec)

    def controller_side(self, event):
        return int(
            self.active_mode == playmode.iidx_dp
            and self.device_slots[1] is not None
            and event.instance_id == self.device_slots[1]
        )

    def event_axis_direction(self, event):
        axis_key = (event.instance_id, event.axis)
        cache_key = (event.instance_id, event.axis, event.value)
        cached = self.pre_event_axis_cache.get(axis_key)
        if cached and cached[0] == cache_key:
            return cached[1]
        direction = axis_motion_direction(
            self.pre_event_axis_val.get(axis_key),
            event.value,
            initial_direction=1 if event.value >= 0 else 0,
        )
        self.pre_event_axis_val[axis_key] = event.value
        self.pre_event_axis_cache[axis_key] = (cache_key, direction)
        return direction

    def event_axis_value_sign(self, event):
        if event.value >= 0.5:
            return 1
        if event.value <= -0.5:
            return -1
        return 0

    def dp_slots_for_capture(self):
        """Resolve the DP pair before hotplug can renumber the current devices."""
        if self.settings.auto_controller_mode:
            profiles = self.settings.controller_profiles
            candidates = [
                pad for pad, _ in self.devices.values()
                if profiles.get(pad.profile_id) in (None, playmode.iidx_dp.name)
            ]
            selection = automatic_selection(candidates, profiles, self.automatic_dp_slots)
            if selection is not None:
                return selection[1]
        return self.manual_device_slots if self.settings.playmode == playmode.iidx_dp else ()

    def event_spec_from_pygame(self, event):
        entry = self.devices.get(getattr(event, "instance_id", None))
        if entry is None:
            return None
        device, _ = entry
        if event.type in (pygame.JOYBUTTONDOWN, pygame.JOYBUTTONUP):
            spec = event_to_spec(event, device.name, "button")
        elif event.type == pygame.JOYAXISMOTION:
            spec = event_to_spec(
                event, device.name, "axis", self.event_axis_direction(event),
                self.event_axis_value_sign(event),
            )
        else:
            return None
        if spec is not None:
            spec["controller_id"] = device.index
            spec["controller_guid"] = device.profile_id[0]
            spec["unique_name"] = self.device_names[device.name] == 1
            spec["unique_model"] = self.device_models[device.profile_id] == 1
            if self.active_mode == playmode.iidx_dp:
                dp_slots = self.device_slots
            elif device.instance_id in self.automatic_dp_slots:
                dp_slots = self.automatic_dp_slots
            elif self.is_key_config_capturing():
                dp_slots = self.dp_slots_for_capture()
            else:
                dp_slots = ()
            if device.instance_id in dp_slots:
                spec["controller_slot"] = dp_slots.index(device.instance_id)
        return spec

    def is_key_config_capturing(self):
        return (
            self.key_config_dialog is not None
            and self.key_config_dialog.capture_target_id is not None
        )

    def is_registerable_event(self, event):
        if event.type == pygame.JOYBUTTONDOWN:
            return True
        if event.type == pygame.JOYAXISMOTION:
            return True
        return False

    def mapped_target_entries(self):
        mode_name = self.active_mode.name
        mode_config = getattr(self.settings, "key_config", {}).get(mode_name, {})
        targets = {target["id"]: target for target in target_definitions(mode_name)}
        ret = []
        for target_id, spec in mode_config.items():
            target = targets.get(target_id)
            if spec and target and spec.get("event_type"):
                ret.append((target_id, spec, target))
        return ret

    def configured_target_ids(self):
        mode_config = getattr(self.settings, "key_config", {}).get(
            self.active_mode.name, {}
        )
        return {
            target_id
            for target_id, spec in mode_config.items()
            if spec and spec.get("event_type")
        }

    def default_target_id_from_event(self, event):
        controller_side = self.controller_side(event)
        if self.active_mode == playmode.iidx_sp:
            if (
                event.type in (pygame.JOYBUTTONDOWN, pygame.JOYBUTTONUP)
                and 0 <= event.button <= 6
            ):
                return f"k{event.button + 1}"
        elif self.active_mode == playmode.iidx_dp:
            prefix = f"p{controller_side + 1}"
            if (
                event.type in (pygame.JOYBUTTONDOWN, pygame.JOYBUTTONUP)
                and 0 <= event.button <= 6
            ):
                return f"{prefix}_k{event.button + 1}"
        elif self.active_mode == playmode.sdvx:
            button_targets = {
                1: "bt_a",
                2: "bt_b",
                3: "bt_c",
                4: "bt_d",
                5: "fx_l",
                6: "fx_r",
            }
            if event.type in (pygame.JOYBUTTONDOWN, pygame.JOYBUTTONUP):
                return button_targets.get(event.button)
        return None

    def default_target_is_configured(self, event):
        target_id = self.default_target_id_from_event(event)
        if target_id is not None:
            return target_id in self.configured_target_ids()
        configured = self.configured_target_ids()
        controller_side = self.controller_side(event)
        if (
            self.active_mode == playmode.iidx_sp
            and event.type == pygame.JOYAXISMOTION
            and event.axis == 0
        ):
            return bool({"scr_up", "scr_down"} & configured)
        if (
            self.active_mode == playmode.iidx_dp
            and event.type == pygame.JOYAXISMOTION
            and event.axis == 0
        ):
            prefix = f"p{controller_side + 1}_scr"
            return bool({f"{prefix}_up", f"{prefix}_down"} & configured)
        if (
            self.active_mode == playmode.sdvx
            and event.type == pygame.JOYAXISMOTION
        ):
            if event.axis == 0:
                return bool({"vol_l_up", "vol_l_down"} & configured)
            if event.axis == 1:
                return bool({"vol_r_up", "vol_r_down"} & configured)
        return False

    def monitor_thread(self):
        """ジョイパッドとPCキーボードの入力イベントを受け取るループ"""
        while not self.monitor_stop.is_set():
            try:
                with self.input_lock:
                    if self.monitor_stop.is_set():
                        return
                    self.process_input_batch(pygame.event.get())
                    self.poll_keyboard_events()
            except Exception:
                logger.debug(traceback.format_exc())
            self.monitor_stop.wait(0.02)

    def process_input_batch(self, events):
        hotplug = (pygame.JOYDEVICEADDED, pygame.JOYDEVICEREMOVED)
        if any(event.type in hotplug for event in events):
            self.refresh_controllers(
                event.device_index for event in reversed(events)
                if event.type == pygame.JOYDEVICEADDED
            )
        for event in events:
            instance = getattr(event, "instance_id", None)
            if event.type in hotplug or instance not in self.devices:
                continue
            if self.settings.debug_mode:
                logger.debug(event)
            if self.is_key_config_capturing() and self.is_registerable_event(event):
                spec = self.event_spec_from_pygame(event)
                if spec:
                    self.key_config_event_received.emit(spec)
                continue
            selected = instance in self.device_slots
            if self.auto_mode_active and not selected:
                continue
            has_config = self.has_key_config()
            if has_config and self.process_mapped_joystick_event(event):
                continue
            if (
                selected
                and (not has_config or not self.default_target_is_configured(event))
                and self.is_valid_default_event(event)
            ):
                self.process_joystick_event(event)

    def configured_keyboard_keys(self):
        return {
            spec.get("control_id")
            for _, spec, _ in self.mapped_target_entries()
            if spec.get("event_type") == "keyboard"
            and isinstance(spec.get("control_id"), int)
            and 0 < spec.get("control_id") < 256
        }

    def poll_keyboard_events(self):
        """設定済みのPCキーだけを監視する（Windowsでは非アクティブ時も取得）。"""
        if self.get_async_key_state is None:
            return
        configured_keys = self.configured_keyboard_keys()
        for virtual_key in configured_keys:
            key_state = self.get_async_key_state(virtual_key)
            pressed = bool(key_state & 0x8000)
            changed_since_poll = bool(key_state & 0x0001)
            previous = self.keyboard_key_states.get(virtual_key)
            self.keyboard_key_states[virtual_key] = pressed
            if self.key_config_dialog is not None:
                continue
            for transition in keyboard_state_transitions(
                previous, pressed, changed_since_poll
            ):
                self.process_mapped_keyboard_event(virtual_key, transition)
        for virtual_key in set(self.keyboard_key_states) - configured_keys:
            self.keyboard_key_states.pop(virtual_key, None)

    def dispatch_event_data(
        self, event_data, count_notes=False, count_key=False, count_other=False, *, source=None
    ):
        if count_notes:
            self.increment_counter(count_key=count_key, count_other=count_other)
        if event_data["type"] == "button":
            key = (event_data["controller_side"], event_data["button"])
            if event_data["state"] == "down":
                owners = self.pressed_output.setdefault(key, set())
                already_pressed = bool(owners)
                owners.add(source)
                if already_pressed:
                    return
            else:
                owners = self.pressed_output.get(key)
                if not owners or source not in owners:
                    return
                owners.remove(source)
                if owners:
                    return
                del self.pressed_output[key]
        self.calc_queue.put(event_data)
        self.event_queue.put(event_data)

    def thread_axis_button_repeat(self):
        """スクラッチ/つまみに割り当てた通常ボタンの長押しを連続axis入力として流す。"""
        while True:
            with self.held_axis_button_lock:
                for event_data in self.held_axis_button_events.values():
                    self.dispatch_event_data(dict(event_data))
            time.sleep(0.12)

    def process_mapped_joystick_event(self, event):
        spec = self.event_spec_from_pygame(event)
        if spec is None:
            return False
        source = event.instance_id
        entries = self.mapped_target_entries()
        match_slot = False
        if self.active_mode == playmode.iidx_dp:
            same_name_bindings = [
                registered for _, registered, _ in entries
                if registered.get("controller_name") == spec["controller_name"]
                and registered.get("controller_guid") in (None, spec["controller_guid"])
            ]
            same_name_indices = {
                registered.get("controller_id") for registered in same_name_bindings
            }
            match_slot = not spec["unique_model"] or len(same_name_indices) > 1
        matched_targets = []
        for target_id, registered_spec, target in entries:
            slot = None
            if self.active_mode == playmode.iidx_dp:
                slot = registered_spec.get("controller_slot")
                if slot not in (0, 1):
                    key = (registered_spec.get("controller_guid"), *spec_key(registered_spec))
                    slot = self.legacy_dp_source_slots.get(key)
                    if slot is None and match_slot:
                        slot = target["controller_side"]
            if spec_matches(registered_spec, spec, dp_slot=slot) or (
                target["kind"] == "button"
                and registered_spec.get("event_type") == "axis"
                and same_physical_control(registered_spec, spec, dp_slot=slot)
            ):
                matched_targets.append((target_id, registered_spec, target))

        for target_id, registered_spec, target in matched_targets:
            if target["kind"] == "button":
                if event.type == pygame.JOYBUTTONDOWN:
                    event_data = target_to_event_data(target, state="down")
                    self.dispatch_event_data(
                        event_data, count_notes=True, count_key=True, source=source
                    )
                elif event.type == pygame.JOYBUTTONUP:
                    event_data = target_to_event_data(target, state="up")
                    self.dispatch_event_data(event_data, source=source)
                elif event.type == pygame.JOYAXISMOTION:
                    state_key = (source, target_id, spec_key(registered_spec))
                    sign = spec.get("value_sign", 0)
                    registered_sign = registered_spec.get("value_sign")
                    direction = spec.get("direction")
                    registered_direction = registered_spec.get("direction")
                    invert_axis = registered_spec.get("invert_axis", False)
                    if registered_sign is not None:
                        if invert_axis:
                            pressed = sign != 0 and sign != registered_sign
                        else:
                            pressed = sign != 0 and sign == registered_sign
                    elif registered_direction is None:
                        active_direction = self.mapped_button_axis_direction.get(
                            state_key
                        )
                        pressed = abs(event.value) >= 0.5 and (
                            active_direction is None or direction == active_direction
                        )
                        if invert_axis:
                            pressed = abs(event.value) >= 0.5 and not pressed
                        if pressed:
                            self.mapped_button_axis_direction[state_key] = direction
                    else:
                        if invert_axis:
                            pressed = (
                                abs(event.value) >= 0.5
                                and direction != registered_direction
                            )
                        else:
                            pressed = (
                                abs(event.value) >= 0.5
                                and direction == registered_direction
                            )
                    previous_pressed = self.mapped_button_axis_state.get(state_key)
                    if previous_pressed == pressed or (
                        previous_pressed is None and not pressed
                    ):
                        continue
                    self.mapped_button_axis_state[state_key] = pressed
                    if not pressed:
                        self.mapped_button_axis_direction.pop(state_key, None)
                    event_data = target_to_event_data(
                        target, state="down" if pressed else "up"
                    )
                    self.dispatch_event_data(
                        event_data, count_notes=pressed, count_key=pressed, source=source
                    )
            elif target["kind"] == "axis_dir" and event.type == pygame.JOYAXISMOTION:
                if spec.get("direction") < 0:
                    continue
                event_data = target_to_event_data(target, value_org=event.value)
                axis_key = (source, event.axis)
                count_other = target_id != self.pre_mapped_axis_direction.get(axis_key)
                self.pre_mapped_axis_direction[axis_key] = target_id
                self.dispatch_event_data(
                    event_data, count_notes=count_other, count_other=count_other
                )
            elif target["kind"] == "axis_dir" and event.type in (
                pygame.JOYBUTTONDOWN,
                pygame.JOYBUTTONUP,
            ):
                self.update_axis_button(source, target_id, target, event.type == pygame.JOYBUTTONDOWN)
        return bool(matched_targets)

    def update_axis_button(self, source, target_id, target, is_down):
        hold_key = (source, target_id)
        with self.held_axis_button_lock:
            if is_down:
                event_data = target_to_event_data(target)
                self.held_axis_button_events[hold_key] = event_data
                self.dispatch_event_data(event_data, count_notes=True, count_other=True)
            else:
                self.release_axis_button(hold_key)

    def release_axis_button(self, hold_key):
        """Called under the repeat lock, so an old nonzero tick cannot follow an up."""
        event_data = self.held_axis_button_events.pop(hold_key, None)
        if event_data is not None and event_data not in self.held_axis_button_events.values():
            self.event_queue.put(dict(event_data, value=0))

    def process_mapped_keyboard_event(self, virtual_key, is_down):
        matched_targets = [
            (target_id, registered_spec, target)
            for target_id, registered_spec, target in self.mapped_target_entries()
            if registered_spec.get("event_type") == "keyboard"
            and registered_spec.get("control_id") == virtual_key
        ]
        source = ("keyboard", virtual_key)
        for target_id, _, target in matched_targets:
            if target["kind"] == "button":
                event_data = target_to_event_data(
                    target, state="down" if is_down else "up"
                )
                self.dispatch_event_data(
                    event_data, count_notes=is_down, count_key=is_down, source=source
                )
            elif target["kind"] == "axis_dir":
                self.update_axis_button(source, target_id, target, is_down)

    def process_joystick_event(self, event):
        """1つのジョイパッド入力イベントを読み込んでwebsocket出力に変換する。

        Args:
            event (pygame.event): 入力イベント
        """
        event_data = None

        controller_side = self.controller_side(event)
        if event.type == pygame.JOYAXISMOTION:
            axis_key = (event.instance_id, event.axis)
            out_direction = axis_motion_direction(
                self.pre_scr_val.get(axis_key), event.value
            )
            self.pre_scr_val[axis_key] = event.value
            event_data = {
                "type": "axis",
                "axis": event.axis,
                "direction": out_direction,
                "pos": event.axis * 2 + out_direction,
                "value": 1,
                "controller_side": controller_side,
                "value_org": event.value,
            }
            if out_direction != self.pre_scr_direction.get(axis_key, -1):
                self.increment_counter(count_other=True)
            self.pre_scr_direction[axis_key] = out_direction
        elif event.type == pygame.JOYBUTTONDOWN:
            self.increment_counter(count_key=True)
            event_data = {
                "type": "button",
                "button": event.button,
                "state": "down",
                "controller_side": controller_side,
            }
        elif event.type == pygame.JOYBUTTONUP:
            event_data = {
                "type": "button",
                "button": event.button,
                "state": "up",
                "controller_side": controller_side,
            }
        if event_data:
            self.dispatch_event_data(event_data, source=event.instance_id)

    def reset_counter(self):
        with self.input_lock:
            self.save_current_mode_session_history()
            self.today_notes = 0
            self.today_keys = 0
            self.today_others = 0
            self.store_current_mode_counts()
            self.time_start = time.perf_counter()
            self.counter_label.setText(f"notes: {self.today_notes}")
            self.event_queue.put(self.notes_event())

    def update_counter_display(self):
        if self.active_mode == playmode.sdvx:
            self.counter_label.setText(
                f"notes: {self.today_notes} (key: {self.today_keys} + vol: {self.today_others})"
            )
        else:  # 1p or 2p
            self.counter_label.setText(
                f"notes: {self.today_notes} (key: {self.today_keys} + scr: {self.today_others})"
            )

    async def websocket_handler(self, websocket):
        self.clients.add(websocket)
        try:
            await websocket.send(json.dumps([self.notes_event()]))
            async for message in websocket:
                pass
        finally:
            self.clients.discard(websocket)

    async def send_joystick_events(self):
        while self.running:
            events = []
            # キュー内の全イベントを取得
            while not self.event_queue.empty():
                events.append(self.event_queue.get())

            if events:
                message = json.dumps(events)  # 配列形式で送信
                for client in self.clients.copy():
                    try:
                        await client.send(message)
                    except:
                        self.clients.discard(client)
            await asyncio.sleep(0.001)  # 送信間隔調整

    def run_websocket_server(self):
        asyncio.set_event_loop(asyncio.new_event_loop())
        self.loop = asyncio.get_event_loop()
        try:
            self.loop.run_until_complete(self.main_server())
        except OSError as error:
            logger.exception("WebSocket server failed")
            self.server_error_requested.emit(
                f"WebSocketポート {self.settings.port} を使用できません。\n"
                "別のOtoge Input Viewerが起動していないか確認してください。\n\n"
                f"詳細: {error}"
            )
        finally:
            self.loop.close()

    def update_server_status_display(self):
        status_text = "停止中" if not self.running else "稼働中"
        self.server_status.setText(
            f"WebSocket: {status_text} (ポート: {self.settings.port}) / "
            f"HTML: {self.html_server_port}"
        )

    def load_settings(self):
        if os.path.exists(self.CONFIG_FILE):
            try:
                with open(self.CONFIG_FILE, "r") as f:
                    return {**self.DEFAULT_SETTINGS, **json.load(f)}
            except:
                return self.DEFAULT_SETTINGS.copy()
        return self.DEFAULT_SETTINGS.copy()

    async def main_server(self):
        async with websockets.serve(
            self.websocket_handler,
            "0.0.0.0",
            self.settings.port,
        ):
            await self.send_joystick_events()

    def start_html_server(self):
        self.stop_html_server()
        self.html_server = None
        for port in range(
            self.settings.port + 1, min(self.settings.port + 11, 65536)
        ):
            try:
                self.html_server = create_html_server(self.html_dir, port)
            except OSError as error:
                logger.warning(f"HTML server port {port} unavailable: {error}")
                continue
            self.html_server_port = port
            break
        if self.html_server is None:
            raise OSError("HTML配信用の空きポートを確保できませんでした。")
        if (
            self.html_catalog_window is not None
            and self.html_catalog_window.server_port != self.html_server_port
        ):
            self.html_catalog_window.close()
            self.html_catalog_window = None
        self.html_server_thread = threading.Thread(
            target=self.html_server.serve_forever, daemon=True
        )
        self.html_server_thread.start()

    def stop_html_server(self):
        if self.html_server is None:
            return
        self.html_server.shutdown()
        self.html_server.server_close()
        if self.html_server_thread is not None:
            self.html_server_thread.join(timeout=2)
        self.html_server = None
        self.html_server_thread = None

    def toggle_server(self):
        logger.debug("")
        if self.server_thread.is_alive():
            self.running = False
            self.server_thread.join()
            self.update_server_status_display()

        self.running = True
        self.start_html_server()
        self.server_thread = threading.Thread(
            target=self.run_websocket_server, daemon=True
        )
        self.server_thread.start()

        self.update_server_status_display()

    def save_count_history(self):
        if not self.settings.count_log_enabled:
            return
        self.store_current_mode_counts()
        ended_at = datetime.now()
        for mode_name, counts in self.mode_session_counts.items():
            self.count_history.add_session(
                mode_name,
                counts.get("key", 0),
                counts.get("other", 0),
                ended_at=ended_at,
            )
        if self.settings.count_log_auto_reset:
            for mode_name in playmode.get_names():
                self.count_history.set_carryover(mode_name, 0, 0)
        else:
            for mode_name, counts in self.mode_display_counts.items():
                self.count_history.set_carryover(
                    mode_name,
                    counts.get("key", 0),
                    counts.get("other", 0),
                )
        self.count_history.save()

    def save_current_mode_session_history(self):
        if not self.settings.count_log_enabled:
            return
        mode_name = self.active_mode.name
        counts = self.mode_session_counts.setdefault(
            mode_name, {"key": 0, "other": 0}
        )
        self.count_history.add_session(
            mode_name,
            counts.get("key", 0),
            counts.get("other", 0),
            ended_at=datetime.now(),
        )
        self.mode_session_counts[mode_name] = {"key": 0, "other": 0}
        if not self.settings.count_log_auto_reset:
            self.count_history.set_carryover(mode_name, 0, 0)
        self.count_history.save()

    def on_close(self):
        """メインウィンドウ終了時に実行される関数"""
        logger.debug("exit")
        self.running = False
        self.stop_html_server()
        self.monitor_stop.set()
        self.joystick_thread.join()
        if self.settings.auto_tweet_on_exit:
            self.tweet()
        self.save_count_history()
        self.settings.lx = self.x()
        self.settings.ly = self.y()
        self.settings.lw = self.width()
        self.settings.lh = self.height()
        self.settings.save()
        pygame.quit()
        QApplication.quit()

    def closeEvent(self, event):
        self.on_close()
        event.accept()


if __name__ == "__main__":
    try:
        qt_app = QApplication(sys.argv)
        qt_app.setWindowIcon(QIcon("src/icon.ico"))
        app = JoystickWebSocketServer()
        app.setMinimumSize(300, 200)
        app.show()
        sys.exit(qt_app.exec())
    except Exception as e:
        logger.error(traceback.format_exc())
