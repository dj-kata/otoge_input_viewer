import copy

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QKeySequence
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)


MODE_LABELS = {
    "iidx_sp": "IIDX SP",
    "iidx_dp": "IIDX DP",
    "sdvx": "SDVX",
}

DIALOG_SIZES = {
    "iidx_sp": (640, 360),
    "iidx_dp": (1120, 380),
    "sdvx": (640, 470),
}


def target_definitions(mode_name):
    if mode_name == "iidx_sp":
        return [
            {"id": "scr_up", "label": "SCR 上", "kind": "axis_dir", "axis": 0, "direction": 1, "output_direction": 0, "controller_side": 0, "row": 0, "col": 0},
            {"id": "scr_down", "label": "SCR 下", "kind": "axis_dir", "axis": 0, "direction": 0, "output_direction": 1, "controller_side": 0, "row": 1, "col": 0},
            {"id": "k2", "label": "2", "kind": "button", "button": 1, "controller_side": 0, "row": 0, "col": 3, "colspan": 2},
            {"id": "k4", "label": "4", "kind": "button", "button": 3, "controller_side": 0, "row": 0, "col": 5, "colspan": 2},
            {"id": "k6", "label": "6", "kind": "button", "button": 5, "controller_side": 0, "row": 0, "col": 7, "colspan": 2},
            {"id": "k1", "label": "1", "kind": "button", "button": 0, "controller_side": 0, "row": 1, "col": 2, "colspan": 2},
            {"id": "k3", "label": "3", "kind": "button", "button": 2, "controller_side": 0, "row": 1, "col": 4, "colspan": 2},
            {"id": "k5", "label": "5", "kind": "button", "button": 4, "controller_side": 0, "row": 1, "col": 6, "colspan": 2},
            {"id": "k7", "label": "7", "kind": "button", "button": 6, "controller_side": 0, "row": 1, "col": 8, "colspan": 2},
        ]
    if mode_name == "iidx_dp":
        defs = []
        for side, offset, side_label in ((0, 0, "左"), (1, 12, "右")):
            scratch_col = 0 if side == 0 else 22
            scr_up_output = 1 if side == 0 else 0
            scr_down_output = 0 if side == 0 else 1
            defs.extend([
                {"id": f"p{side+1}_scr_up", "label": f"{side_label}SCR 上", "kind": "axis_dir", "axis": 0, "direction": 1, "output_direction": scr_up_output, "controller_side": side, "row": 0, "col": scratch_col},
                {"id": f"p{side+1}_scr_down", "label": f"{side_label}SCR 下", "kind": "axis_dir", "axis": 0, "direction": 0, "output_direction": scr_down_output, "controller_side": side, "row": 1, "col": scratch_col},
                {"id": f"p{side+1}_k2", "label": f"{side_label}2", "kind": "button", "button": 1, "controller_side": side, "row": 0, "col": offset + 3, "colspan": 2},
                {"id": f"p{side+1}_k4", "label": f"{side_label}4", "kind": "button", "button": 3, "controller_side": side, "row": 0, "col": offset + 5, "colspan": 2},
                {"id": f"p{side+1}_k6", "label": f"{side_label}6", "kind": "button", "button": 5, "controller_side": side, "row": 0, "col": offset + 7, "colspan": 2},
                {"id": f"p{side+1}_k1", "label": f"{side_label}1", "kind": "button", "button": 0, "controller_side": side, "row": 1, "col": offset + 2, "colspan": 2},
                {"id": f"p{side+1}_k3", "label": f"{side_label}3", "kind": "button", "button": 2, "controller_side": side, "row": 1, "col": offset + 4, "colspan": 2},
                {"id": f"p{side+1}_k5", "label": f"{side_label}5", "kind": "button", "button": 4, "controller_side": side, "row": 1, "col": offset + 6, "colspan": 2},
                {"id": f"p{side+1}_k7", "label": f"{side_label}7", "kind": "button", "button": 6, "controller_side": side, "row": 1, "col": offset + 8, "colspan": 2},
            ])
        return defs
    if mode_name == "sdvx":
        return [
            {"id": "vol_l_up", "label": "VOL-L 上", "kind": "axis_dir", "axis": 0, "direction": 1, "controller_side": 0, "row": 0, "col": 0},
            {"id": "vol_l_down", "label": "VOL-L 下", "kind": "axis_dir", "axis": 0, "direction": 0, "controller_side": 0, "row": 1, "col": 0},
            {"id": "vol_r_up", "label": "VOL-R 上", "kind": "axis_dir", "axis": 1, "direction": 1, "controller_side": 0, "row": 0, "col": 5},
            {"id": "vol_r_down", "label": "VOL-R 下", "kind": "axis_dir", "axis": 1, "direction": 0, "controller_side": 0, "row": 1, "col": 5},
            {"id": "bt_a", "label": "BT-A", "kind": "button", "button": 1, "controller_side": 0, "row": 1, "col": 1},
            {"id": "bt_b", "label": "BT-B", "kind": "button", "button": 2, "controller_side": 0, "row": 1, "col": 2},
            {"id": "bt_c", "label": "BT-C", "kind": "button", "button": 3, "controller_side": 0, "row": 1, "col": 3},
            {"id": "bt_d", "label": "BT-D", "kind": "button", "button": 4, "controller_side": 0, "row": 1, "col": 4},
            {"id": "fx_l", "label": "FX-L", "kind": "button", "button": 5, "controller_side": 0, "row": 2, "col": 2},
            {"id": "fx_r", "label": "FX-R", "kind": "button", "button": 6, "controller_side": 0, "row": 2, "col": 3},
        ]
    return []


def empty_key_config():
    return {mode_name: {} for mode_name in MODE_LABELS}


def event_to_spec(event, joystick_name="", event_type_name=None, direction=None, value_sign=None):
    if not hasattr(event, "joy"):
        return None
    if event_type_name == "button":
        return {
            "controller_name": joystick_name,
            "controller_id": event.joy,
            "event_type": "button",
            "control_id": event.button,
        }
    if event_type_name == "axis":
        return {
            "controller_name": joystick_name,
            "controller_id": event.joy,
            "event_type": "axis",
            "control_id": event.axis,
            "direction": direction,
            "value_sign": value_sign,
        }
    return None


def keyboard_event_to_spec(event):
    """Qtのキーイベントを保存可能なPCキーボード設定へ変換する。"""
    virtual_key = int(event.nativeVirtualKey())
    if virtual_key <= 0:
        return None
    key_name = QKeySequence(event.key()).toString(QKeySequence.NativeText)
    if not key_name:
        key_name = event.text() or f"VK {virtual_key}"
    return {
        "event_type": "keyboard",
        "control_id": virtual_key,
        "key_name": key_name,
    }


def spec_key(spec):
    return (
        spec.get("controller_name", ""),
        spec.get("controller_id"),
        spec.get("event_type"),
        spec.get("control_id"),
        spec.get("direction"),
    )


def same_physical_control(registered_spec, event_spec, *, dp_slot=None):
    if not registered_spec or not event_spec:
        return False
    keys = ("controller_name", "event_type", "control_id")
    if any(registered_spec.get(key) != event_spec.get(key) for key in keys):
        return False
    guid = registered_spec.get("controller_guid")
    if guid is not None and guid != event_spec.get("controller_guid"):
        return False
    if dp_slot is not None:
        # An SDL model may be shared by both slots. Instance-to-slot routing,
        # not the transient index or remaining model count, distinguishes them.
        return event_spec.get("controller_slot") == dp_slot
    if guid is not None:
        if event_spec.get("unique_model"):
            return True
    elif registered_spec.get("controller_name") and event_spec.get("unique_name"):
        # Old configs have just a name + index. Preserve them across reordering
        # only when the name unambiguously identifies a connected device.
        return True
    return registered_spec.get("controller_id") == event_spec.get("controller_id")


def spec_matches(registered_spec, event_spec, *, dp_slot=None):
    if not same_physical_control(registered_spec, event_spec, dp_slot=dp_slot):
        return False
    direction = registered_spec.get("direction")
    return direction is None or direction == event_spec.get("direction")


def format_spec(spec):
    if not spec:
        return ""
    if spec.get("event_type") == "keyboard":
        key_name = spec.get("key_name") or f"VK {spec.get('control_id')}"
        return f"PCキーボード / {key_name}"
    event_label = "button" if spec.get("event_type") == "button" else "axis"
    direction_label = ""
    if spec.get("event_type") == "axis" and spec.get("direction") is not None:
        direction_label = " 上" if spec.get("direction") == 1 else " 下"
    sign_label = ""
    if spec.get("event_type") == "axis" and spec.get("value_sign") is not None:
        sign_label = " +" if spec.get("value_sign") > 0 else " -"
    return f"{spec.get('controller_name', '')} / ID:{spec.get('controller_id')} / {event_label}:{spec.get('control_id')}{direction_label}{sign_label}"


def set_invert_axis(spec, checked):
    if spec is not None:
        spec["invert_axis"] = checked


def target_to_event_data(target, state=None, direction=None, value=1, value_org=0.0):
    if target["kind"] == "button":
        return {
            "type": "button",
            "button": target["button"],
            "state": state,
            "controller_side": target["controller_side"],
        }
    direction = target.get("output_direction", target.get("direction", direction))
    return {
        "type": "axis",
        "axis": target["axis"],
        "direction": direction,
        "pos": target["axis"] * 2 + direction,
        "value": value,
        "controller_side": target["controller_side"],
        "value_org": value_org,
    }


class CaptureLineEdit(QLineEdit):
    def __init__(self, target_id, parent):
        super().__init__(parent)
        self.target_id = target_id
        self.dialog = parent
        self.setReadOnly(True)
        self.setPlaceholderText("クリックして入力")

    def mousePressEvent(self, event):
        self.dialog.start_capture(self.target_id)
        super().mousePressEvent(event)

    def keyPressEvent(self, event):
        if self.dialog.capture_keyboard_event(event):
            return
        super().keyPressEvent(event)


class KeyConfigDialog(QDialog):
    def __init__(self, parent, settings, initial_mode=None):
        super().__init__(parent)
        self.setWindowTitle("キーイベント登録")
        self.setModal(True)
        self.settings = settings
        self.initial_mode = initial_mode or settings.playmode.name
        self.key_config = copy.deepcopy(getattr(settings, "key_config", {}) or {})
        for mode_name in MODE_LABELS:
            self.key_config.setdefault(mode_name, {})
        self.capture_target_id = None
        self.inputs = {}
        self.invert_checks = {}
        self.mode_combo = None
        self.grid_container = None
        self.grid_layout = None
        self.scroll_area = None
        self.status_label = None
        self.parent().key_config_event_received.connect(self.receive_event)
        self.create_widgets()
        self.rebuild_grid()

    def create_widgets(self):
        layout = QVBoxLayout(self)
        top = QHBoxLayout()
        top.addWidget(QLabel("モード:"))
        self.mode_combo = QComboBox(self)
        for mode_name, label in MODE_LABELS.items():
            self.mode_combo.addItem(label, mode_name)
        top.addWidget(self.mode_combo)
        top.addStretch()
        layout.addLayout(top)

        self.status_label = QLabel("入力欄をクリックして、割り当てたいコントローラ入力またはPCキーを押してください。Escでキャンセル、Delで削除。")
        layout.addWidget(self.status_label)

        self.scroll_area = QScrollArea(self)
        self.scroll_area.setWidgetResizable(True)
        self.grid_container = QWidget(self)
        self.grid_layout = QGridLayout(self.grid_container)
        self.grid_layout.setContentsMargins(0, 0, 0, 0)
        self.grid_layout.setHorizontalSpacing(2)
        self.grid_layout.setVerticalSpacing(8)
        self.scroll_area.setWidget(self.grid_container)
        layout.addWidget(self.scroll_area)

        cur_index = self.mode_combo.findData(self.initial_mode)
        if cur_index >= 0:
            self.mode_combo.setCurrentIndex(cur_index)
        self.mode_combo.currentIndexChanged.connect(self.rebuild_grid)

        buttons_row = QHBoxLayout()
        clear_button = QPushButton("表示中モードをクリア", self)
        clear_button.clicked.connect(self.clear_current_mode)
        buttons_row.addWidget(clear_button)
        buttons_row.addStretch()
        layout.addLayout(buttons_row)

        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.save)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def current_mode_name(self):
        return self.mode_combo.currentData()

    def rebuild_grid(self):
        while self.grid_layout.count():
            item = self.grid_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()
        self.inputs = {}
        self.invert_checks = {}
        mode_name = self.current_mode_name()
        for target in target_definitions(mode_name):
            cell = QWidget(self.grid_container)
            cell_layout = QVBoxLayout(cell)
            cell_layout.setContentsMargins(0, 0, 0, 0)
            label = QLabel(target["label"])
            label.setAlignment(Qt.AlignCenter)
            entry = CaptureLineEdit(target["id"], self)
            entry.setMinimumWidth(95)
            entry.setText(format_spec(self.key_config[mode_name].get(target["id"])))
            cell_layout.addWidget(label)
            cell_layout.addWidget(entry)
            if target["kind"] == "button":
                invert_check = QCheckBox("極性反転", cell)
                invert_check.setChecked(bool((self.key_config[mode_name].get(target["id"]) or {}).get("invert_axis", False)))
                invert_check.toggled.connect(lambda checked, target_id=target["id"]: self.set_invert_axis(target_id, checked))
                cell_layout.addWidget(invert_check)
                self.invert_checks[target["id"]] = invert_check
            self.inputs[target["id"]] = entry
            self.grid_layout.addWidget(cell, target["row"], target["col"], 1, target.get("colspan", 1))
        self.capture_target_id = None
        QTimer.singleShot(0, self.resize_for_current_mode)

    def resize_for_current_mode(self):
        width, height = DIALOG_SIZES.get(self.current_mode_name(), (640, 420))
        screen = self.screen()
        if screen is not None:
            available = screen.availableGeometry()
            width = min(width, max(360, available.width() - 80))
            height = min(height, max(300, available.height() - 80))
        self.resize(width, height)

    def start_capture(self, target_id):
        self.capture_target_id = target_id
        for item_id, entry in self.inputs.items():
            entry.setStyleSheet("background: #fff3bf;" if item_id == target_id else "")
        self.status_label.setText("入力待ちです。コントローラを操作するかPCキーを押してください。Escでキャンセル、Delで削除。")

    def receive_event(self, spec):
        if self.capture_target_id is None:
            return
        mode_name = self.current_mode_name()
        target = next((item for item in target_definitions(mode_name) if item["id"] == self.capture_target_id), None)
        spec = copy.deepcopy(spec)
        if mode_name != "iidx_dp":
            spec.pop("controller_slot", None)
        invert_checked = bool((self.key_config[mode_name].get(self.capture_target_id) or {}).get("invert_axis", False))
        if self.capture_target_id in self.invert_checks:
            invert_checked = self.invert_checks[self.capture_target_id].isChecked()
        set_invert_axis(spec, invert_checked)
        if target and target["kind"] == "button" and spec.get("event_type") != "axis":
            spec["direction"] = None
        elif target and target["kind"] == "axis_dir" and spec.get("event_type") != "axis":
            spec["direction"] = None
        self.key_config[mode_name][self.capture_target_id] = spec
        self.inputs[self.capture_target_id].setText(format_spec(spec))
        self.cancel_capture("登録しました。")

    def set_invert_axis(self, target_id, checked):
        mode_name = self.current_mode_name()
        spec = self.key_config[mode_name].get(target_id)
        if spec is not None:
            set_invert_axis(spec, checked)

    def cancel_capture(self, message="キャンセルしました。"):
        self.capture_target_id = None
        for entry in self.inputs.values():
            entry.setStyleSheet("")
        self.status_label.setText(message)

    def delete_capture_target(self):
        if self.capture_target_id is None:
            return
        mode_name = self.current_mode_name()
        target_id = self.capture_target_id
        self.key_config[mode_name].pop(target_id, None)
        self.inputs[target_id].clear()
        if target_id in self.invert_checks:
            self.invert_checks[target_id].setChecked(False)
        self.cancel_capture("割当を削除しました。")

    def clear_current_mode(self):
        mode_name = self.current_mode_name()
        self.key_config[mode_name] = {}
        for entry in self.inputs.values():
            entry.clear()
        self.cancel_capture("表示中モードの割当をクリアしました。")

    def handle_capture_key(self, key):
        if self.capture_target_id is not None:
            if key == Qt.Key_Escape:
                self.cancel_capture()
                return True
            if key == Qt.Key_Delete:
                self.delete_capture_target()
                return True
        return False

    def capture_keyboard_event(self, event):
        if self.handle_capture_key(event.key()):
            return True
        if self.capture_target_id is None:
            return False
        if event.isAutoRepeat():
            return True
        spec = keyboard_event_to_spec(event)
        if spec is not None:
            self.receive_event(spec)
        return True

    def keyPressEvent(self, event):
        if self.capture_keyboard_event(event):
            return
        super().keyPressEvent(event)

    def save(self):
        self.settings.key_config = self.key_config
        self.settings.save()
        QMessageBox.information(self, "キーイベント登録", "キーイベント設定を保存しました。")
        self.accept()

    def closeEvent(self, event):
        try:
            self.parent().key_config_event_received.disconnect(self.receive_event)
        except RuntimeError:
            pass
        super().closeEvent(event)
