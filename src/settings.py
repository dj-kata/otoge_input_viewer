# 設定用クラス及び設定ダイアログをここに書く
import pickle, os
from collections import Counter
from enum import Enum
import ipaddress
from PySide6.QtCore import Qt

from PySide6.QtWidgets import (
    QButtonGroup,
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QRadioButton,
    QVBoxLayout,
)

savefile = 'oiv_conf.pkl'

class playmode(Enum):
    iidx_sp=0
    iidx_dp=1
    sdvx=2

    @classmethod
    def get_names(cls) -> list:
        return [i.name for i in cls]

class Settings:
    def __init__(self):
        self.lx = 50
        self.ly = 50
        self.lw = 0
        self.lh = 0
        self.ln_threshold = 225
        self.size_release_hist = 200
        self.size_release_key_hist = 30
        self.density_interval = 0.5
        self.port = 8765
        self.connected_idx = [None,None]
        self.debug_mode = False # コントローラ入力の全dumpなど
        self.auto_update = True # 自動アップデート
        self.auto_tweet_on_exit = False # 終了時に打鍵数を自動ツイート
        self.count_log_enabled = False # 打鍵数ログ取得
        self.count_log_auto_reset = True # 打鍵数ログ有効時、起動時にカウンターを0に戻す
        self.playmode = playmode.iidx_sp
        self.auto_controller_mode = True
        self.controller_profiles = {}
        self.key_config = {}
        #self.log_offset = '0'
        self.table_url = ['https://stellabms.xyz/sl/table.html', 'https://mirai-yokohama.sakura.ne.jp/bms/insane_bms.html']

        self.load()
        profiles = self.controller_profiles
        self.controller_profiles = {
            identity: mode for identity, mode in profiles.items()
            if isinstance(identity, tuple) and len(identity) == 2
            and all(isinstance(part, str) for part in identity)
            and mode in playmode.get_names()
        } if isinstance(profiles, dict) else {}
        if not hasattr(self, 'key_config') or type(self.key_config) is not dict:
            self.key_config = {}
        if not hasattr(self, 'auto_tweet_on_exit'):
            self.auto_tweet_on_exit = False
        if not hasattr(self, 'count_log_enabled'):
            self.count_log_enabled = False
        if not hasattr(self, 'count_log_auto_reset'):
            self.count_log_auto_reset = True
        if not hasattr(self, 'lw'):
            self.lw = 0
        if not hasattr(self, 'lh'):
            self.lh = 0
        self.save()
        self.write_websocket_settings()

    def disp(self):
        print(f"lx, ly = {self.lx}, {self.ly}")
        print(f"lw, lh = {self.lw}, {self.lh}")
        print(f"ln_threshold={self.ln_threshold}")
        print(f"port = {self.port}")
        print(f"size_release_hist={self.size_release_hist}")
        print(f"size_release_key_hist={self.size_release_key_hist}")
        print(f"density_interval={self.density_interval}")
        print(f"connected_idx={self.connected_idx}")
        print(f"playmode={self.playmode.name}")
        print(f"debug_mode={self.debug_mode}")
        print(f"auto_update={self.auto_update}")
        print(f"auto_tweet_on_exit={self.auto_tweet_on_exit}")
        print(f"count_log_enabled={self.count_log_enabled}")
        print(f"count_log_auto_reset={self.count_log_auto_reset}")
        print(f"key_config={self.key_config}")

    def load(self):
        try:
            with open(savefile, 'rb') as f:
                tmp = pickle.load(f)
                for k in tmp.__dict__.keys():
                    if k == 'connected_idx' and type(getattr(tmp, k)) is not list:
                        print(f'connected_idxをListに変更します')
                        setattr(self, k, [None, None])
                    else:
                        setattr(self, k, getattr(tmp, k))
        except Exception: # 読み込みエラー時はデフォルトで使う
            pass
        self.disp()

    def save(self):
        with open(savefile, 'wb') as f:
            pickle.dump(self, f)

    def write_websocket_settings(self):
        """websocketサーバのパラメータをcssファイルに出力
        """
        # 呼び出される時点で正しいパラメータが設定されている想定
        with open('html/websocket.css', 'w', encoding='utf-8') as f:
            f.write(':root {\n')
            f.write('    --port:'+str(self.port)+';\n')
            f.write('}')

class SettingsDialog(QDialog):
    def __init__(self, parent, settings:Settings):
        super().__init__(parent)
        self.setWindowTitle("設定")
        self.settings = settings
        self.setModal(True)

        self.create_widgets()
        self.load_current_settings()

    def create_widgets(self):
        layout = QVBoxLayout(self)

        mode_layout = QHBoxLayout()
        mode_layout.addWidget(QLabel("手動モード:"))
        self.playmode_group = QButtonGroup(self)
        for i in range(len(playmode.get_names())):
            radio = QRadioButton(playmode.get_names()[i])
            self.playmode_group.addButton(radio, i)
            mode_layout.addWidget(radio)
        mode_layout.addStretch()
        layout.addLayout(mode_layout)
        self.auto_controller_mode_check = QCheckBox("登録済みコントローラーでモードを自動切替")
        layout.addWidget(self.auto_controller_mode_check)

        form = QFormLayout()
        layout.addLayout(form)

        self.ln_threshold = QLineEdit()
        form.addRow("LongNotes判定しきい値(ms) (default=225):", self.ln_threshold)

        self.size_release_hist_entry = QLineEdit()
        form.addRow("リリース速度計算用ノーツ数 (default=200):", self.size_release_hist_entry)

        self.size_release_key_hist_entry = QLineEdit()
        form.addRow("単鍵リリース速度計算用ノーツ数 (default=30)", self.size_release_key_hist_entry)

        self.density_interval_entry = QLineEdit()
        form.addRow("譜面密度計算周期(s) (default=0.5)", self.density_interval_entry)

        self.port_entry = QLineEdit()
        self.port_entry.setToolTip(
            "変更後は、カタログから追加したOBSブラウザソースを削除し、\n"
            "新しいポートで再度D&Dしてください。"
        )
        form.addRow("WebSocketポート: (default=8765)", self.port_entry)

        self.debug_mode_check = QCheckBox('debug_mode (default=off)')
        layout.addWidget(self.debug_mode_check)

        self.auto_update_check = QCheckBox('起動時にアプリを自動更新する (default=on)')
        layout.addWidget(self.auto_update_check)

        self.auto_tweet_on_exit_check = QCheckBox('終了時に打鍵数を自動でツイートする (default=off)')
        layout.addWidget(self.auto_tweet_on_exit_check)

        self.count_log_enabled_check = QCheckBox('打鍵数ログ取得 (default=off)')
        self.count_log_enabled_check.stateChanged.connect(self.update_count_log_options)
        layout.addWidget(self.count_log_enabled_check)

        self.count_log_auto_reset_check = QCheckBox('打鍵数ログ: 起動時に自動リセットする (default=on)')
        layout.addWidget(self.count_log_auto_reset_check)

        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.save)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def load_current_settings(self):
        self.ln_threshold.setText(str(self.settings.ln_threshold))
        self.size_release_hist_entry.setText(str(self.settings.size_release_hist))
        self.size_release_key_hist_entry.setText(str(self.settings.size_release_key_hist))
        self.density_interval_entry.setText(str(self.settings.density_interval))
        self.port_entry.setText(str(self.settings.port))
        self.debug_mode_check.setChecked(self.settings.debug_mode)
        self.auto_update_check.setChecked(self.settings.auto_update)
        self.auto_tweet_on_exit_check.setChecked(self.settings.auto_tweet_on_exit)
        self.count_log_enabled_check.setChecked(self.settings.count_log_enabled)
        self.count_log_auto_reset_check.setChecked(self.settings.count_log_auto_reset)
        self.auto_controller_mode_check.setChecked(self.settings.auto_controller_mode)
        self.update_count_log_options()
        button = self.playmode_group.button(self.settings.playmode.value)
        if button is not None:
            button.setChecked(True)

    def update_count_log_options(self):
        self.count_log_auto_reset_check.setEnabled(self.count_log_enabled_check.isChecked())

    def is_valid_ip(self, address):
        try:
            ipaddress.ip_address(address)
            return True
        except ValueError:
            return False

    def save(self):
        """入力内容を検証し、保存前の設定に反映する。"""
        try:
            port = int(self.port_entry.text())
            ln_threshold = int(self.ln_threshold.text())
            size_release_hist = int(self.size_release_hist_entry.text())
            size_release_key_hist = int(self.size_release_key_hist_entry.text())
            density_interval = float(self.density_interval_entry.text())
            if not (1 <= port <= 65535):
                raise ValueError("ポート番号が無効です")
            if not (ln_threshold > 0):
                raise ValueError("LongNotes判定しきい値が無効です")
            if not (density_interval > 0):
                raise ValueError("譜面密度計算周期が無効です")
            if not (size_release_hist > 0):
                raise ValueError("リリース速度計算用ノーツ数が無効です")
            if not (size_release_key_hist > 0):
                raise ValueError("単鍵リリース速度計算用ノーツ数が無効です")
            self.settings.port = port
            self.settings.ln_threshold = ln_threshold
            self.settings.size_release_hist = size_release_hist
            self.settings.size_release_key_hist = size_release_key_hist
            self.settings.density_interval = density_interval
            self.settings.debug_mode = self.debug_mode_check.isChecked()
            self.settings.auto_update = self.auto_update_check.isChecked()
            self.settings.auto_tweet_on_exit = self.auto_tweet_on_exit_check.isChecked()
            self.settings.count_log_enabled = self.count_log_enabled_check.isChecked()
            self.settings.count_log_auto_reset = self.count_log_auto_reset_check.isChecked()
            self.settings.playmode = playmode(self.playmode_group.checkedId())
            self.settings.auto_controller_mode = self.auto_controller_mode_check.isChecked()
            self.accept()
        except ValueError as e:
            QMessageBox.warning(self, "入力エラー", str(e))


class ControllerProfilesDialog(QDialog):
    def __init__(self, parent, connected, profiles):
        super().__init__(parent)
        self.setWindowTitle("コントローラー登録")
        layout = QVBoxLayout(self)
        message = QLabel(
            "接続したコントローラーに、使いたいモードを割り当てます。\n"
            "同じ機種・接続方式のコントローラーは設定を共有します。"
        )
        message.setWordWrap(True)
        layout.addWidget(message)
        form = QFormLayout()
        layout.addLayout(form)
        self.combos = {}
        identities = connected.keys() | profiles.keys()
        name_counts = Counter(name for _, name in identities)
        for identity in sorted(identities, key=lambda key: (key[1], key[0])):
            guid, name = identity
            label_text = name
            if name_counts[name] > 1:
                indices = connected.get(identity)
                label_text += f" (ID: {', '.join(map(str, indices))})" if indices else f" ({guid})"
            if identity not in connected:
                label_text += "（未接続）"
            label = QLabel(label_text)
            label.setTextFormat(Qt.PlainText)
            label.setToolTip(guid)
            combo = QComboBox()
            combo.addItem("未登録", None)
            for label_text, mode in (("IIDX SP", "iidx_sp"), ("IIDX DP", "iidx_dp"), ("SDVX", "sdvx")):
                combo.addItem(label_text, mode)
            combo.setCurrentIndex(max(0, combo.findData(profiles.get(identity))))
            self.combos[identity] = combo
            form.addRow(label, combo)
        if not self.combos:
            layout.addWidget(QLabel("登録するコントローラーを接続してから開き直してください。"))
        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def profiles(self):
        return {
            identity: combo.currentData()
            for identity, combo in self.combos.items()
            if combo.currentData() is not None
        }

if __name__ == '__main__':
    a = Settings()
    a.save()
    print(a.is_valid())
