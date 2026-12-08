from dataclasses import dataclass
from pathlib import Path

from PySide6.QtCore import QMimeData, QPoint, QSize, Qt, QUrl, QUrlQuery
from PySide6.QtGui import QDrag, QMouseEvent, QPixmap
from PySide6.QtWidgets import (
    QApplication,
    QButtonGroup,
    QCheckBox,
    QComboBox,
    QFrame,
    QFormLayout,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QRadioButton,
    QScrollArea,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)


@dataclass(frozen=True)
class HtmlView:
    filename: str
    title: str
    description: str
    width: int
    height: int
    width_without_labels: int | None = None
    statistics_options: bool = False
    falling_notes_options: bool = False

    @property
    def thumbnail_filename(self) -> str:
        if self.falling_notes_options:
            return f"{Path(self.filename).stem}_1p.svg"
        return f"{Path(self.filename).stem}.png"

    def thumbnail_filename_for(
        self, show_labels: bool, stats_view: str = "text", play_side: str = "1P"
    ) -> str:
        if self.falling_notes_options:
            side = play_side.lower() if play_side in ("1P", "2P", "DP") else "1p"
            return f"{Path(self.filename).stem}_{side}.svg"
        if self.statistics_options and stats_view == "graph":
            return f"{Path(self.filename).stem}_graph.png"
        if self.width_without_labels is not None and not show_labels:
            return f"{Path(self.filename).stem}_no_labels.png"
        return self.thumbnail_filename

    def width_for(self, show_labels: bool, play_side: str = "1P") -> int:
        if self.falling_notes_options and play_side == "DP":
            return self.width * 2
        if self.width_without_labels is not None and not show_labels:
            return self.width_without_labels
        return self.width


HTML_VIEWS = (
    HtmlView(
        "iidx_falling_notes.html",
        "IIDX 降下表示",
        "スクラッチと鍵盤の入力履歴を上から下へ表示",
        480,
        720,
        falling_notes_options=True,
    ),
    HtmlView(
        "iidx_1p_color.html",
        "IIDX 1P（色分け）",
        "リリースタイムを色分けして表示",
        580,
        370,
        statistics_options=True,
    ),
    HtmlView(
        "iidx_2p_color.html",
        "IIDX 2P（色分け）",
        "リリースタイムを色分けして表示",
        580,
        370,
        statistics_options=True,
    ),
    HtmlView(
        "iidx_dp_color.html",
        "IIDX DP（色分け）",
        "リリースタイムを色分けして表示",
        1200,
        370,
        statistics_options=True,
    ),
    HtmlView(
        "sdvx_color.html",
        "SDVX（色分け）",
        "リリースタイムを色分けして表示",
        870,
        430,
        statistics_options=True,
    ),
    HtmlView(
        "iidx_1p.html",
        "IIDX 1P",
        "IIDX 1P側の入力表示",
        700,
        400,
        statistics_options=True,
    ),
    HtmlView(
        "iidx_2p.html",
        "IIDX 2P",
        "IIDX 2P側の入力表示",
        700,
        400,
        statistics_options=True,
    ),
    HtmlView(
        "iidx_dp.html",
        "IIDX DP",
        "IIDX DPの入力表示",
        1400,
        400,
        statistics_options=True,
    ),
    HtmlView(
        "sdvx.html",
        "SDVX",
        "SDVXの入力表示",
        870,
        430,
        statistics_options=True,
    ),
    HtmlView(
        "stats_only.html",
        "統計情報のみ(1行)",
        "リリース・密度・打鍵数を1行で表示",
        800,
        100,
    ),
    HtmlView(
        "stats_graph.html",
        "統計情報のみ（グラフ）",
        "リリース・密度をグラフ、打鍵数を大きく表示",
        800,
        100,
    ),
    HtmlView(
        "stats_detail.html",
        "統計情報のみ（詳細）",
        "平均値と合計打鍵数の内訳を複数行で表示",
        400,
        180,
        340,
    ),
    HtmlView(
        "scratch_speed.html",
        "皿速度グラフ",
        "スクラッチの入力間隔をグラフ表示",
        610,
        300,
    ),
)


def build_obs_source_url(
    view: HtmlView,
    server_port: int,
    show_labels: bool = True,
    stats_view: str = "text",
    play_side: str = "1P",
    green_number: int = 1000,
    display_period_ms: int = 3000,
    show_header: bool = True,
) -> QUrl:
    source_url = QUrl(f"http://127.0.0.1:{server_port}/{view.filename}")
    query = QUrlQuery()
    query.addQueryItem("layer-name", view.title)
    query.addQueryItem("layer-width", str(view.width_for(show_labels, play_side)))
    query.addQueryItem("layer-height", str(view.height))
    if view.width_without_labels is not None:
        query.addQueryItem("show-labels", "1" if show_labels else "0")
    if view.statistics_options:
        query.addQueryItem("stats-view", stats_view)
    if view.falling_notes_options:
        query.addQueryItem("play-side", play_side)
        query.addQueryItem("green-number", str(green_number))
        query.addQueryItem("display-period-ms", str(display_period_ms))
        query.addQueryItem("show-header", "1" if show_header else "0")
    source_url.setQuery(query)
    return source_url


class HtmlDragLabel(QLabel):
    """HTMLファイルを外部アプリへドラッグするためのラベル。"""

    def __init__(self, source_url: QUrl, drag_pixmap: QPixmap, parent=None):
        super().__init__("ここをOBSへD&D", parent)
        self.source_url = source_url
        self.drag_pixmap = drag_pixmap
        self.drag_start_position = QPoint()
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setCursor(Qt.CursorShape.OpenHandCursor)
        self.setToolTip("この部分をOBSのプレビュー画面へドラッグしてください")
        self.setMinimumHeight(42)
        self.setStyleSheet(
            "QLabel {"
            "  border: 2px dashed #6aa9ff;"
            "  border-radius: 6px;"
            "  background: #17304f;"
            "  color: #ffffff;"
            "  font-weight: bold;"
            "  padding: 6px;"
            "}"
            "QLabel:hover { background: #214a78; }"
        )

    def set_source(self, source_url: QUrl, drag_pixmap: QPixmap):
        self.source_url = source_url
        self.drag_pixmap = drag_pixmap

    def mousePressEvent(self, event: QMouseEvent):
        if event.button() == Qt.MouseButton.LeftButton:
            self.drag_start_position = event.position().toPoint()
            self.setCursor(Qt.CursorShape.ClosedHandCursor)
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent):
        self.setCursor(Qt.CursorShape.OpenHandCursor)
        super().mouseReleaseEvent(event)

    def mouseMoveEvent(self, event: QMouseEvent):
        if not event.buttons() & Qt.MouseButton.LeftButton:
            return
        if (
            event.position().toPoint() - self.drag_start_position
        ).manhattanLength() < QApplication.startDragDistance():
            return
        mime_data = QMimeData()
        mime_data.setUrls([self.source_url])

        drag = QDrag(self)
        drag.setMimeData(mime_data)
        if not self.drag_pixmap.isNull():
            preview = self.drag_pixmap.scaled(
                QSize(240, 140),
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
            drag.setPixmap(preview)
            drag.setHotSpot(QPoint(preview.width() // 2, preview.height() // 2))
        drag.exec(Qt.DropAction.CopyAction)
        self.setCursor(Qt.CursorShape.OpenHandCursor)


class HtmlViewCard(QFrame):
    def __init__(self, view: HtmlView, html_dir: Path, server_port: int, parent=None):
        super().__init__(parent)
        self.setFrameShape(QFrame.Shape.StyledPanel)
        self.setStyleSheet(
            "QFrame {"
            "  border: 1px solid #555;"
            "  border-radius: 8px;"
            "  background: #252525;"
            "}"
            "QLabel { border: none; background: transparent; color: #eeeeee; }"
            "QRadioButton { border: none; color: #eeeeee; }"
            "QCheckBox { border: none; color: #eeeeee; }"
        )
        self.view = view
        self.html_dir = html_dir
        self.server_port = server_port
        self.show_labels = True
        self.stats_view = "text"
        self.play_side = "1P"
        self.green_number = 1000
        self.display_period_ms = 3000
        self.show_header = True

        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(7)

        self.thumbnail = QLabel()
        self.thumbnail.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.thumbnail.setFixedSize(400, 220)
        self.thumbnail.setStyleSheet("background: #111; border-radius: 5px;")
        layout.addWidget(self.thumbnail)

        title = QLabel(view.title)
        title.setStyleSheet("font-size: 16px; font-weight: bold;")
        layout.addWidget(title)

        description = QLabel(view.description)
        description.setStyleSheet("color: #cccccc;")
        layout.addWidget(description)

        if view.width_without_labels is not None:
            options = QWidget()
            options_layout = QHBoxLayout(options)
            options_layout.setContentsMargins(0, 0, 0, 0)
            options_layout.setSpacing(12)
            options_layout.addWidget(QLabel("項目名:"))
            self.labels_on_radio = QRadioButton("表示")
            self.labels_off_radio = QRadioButton("非表示")
            self.labels_on_radio.setChecked(True)
            self.label_button_group = QButtonGroup(self)
            self.label_button_group.addButton(self.labels_on_radio)
            self.label_button_group.addButton(self.labels_off_radio)
            options_layout.addWidget(self.labels_on_radio)
            options_layout.addWidget(self.labels_off_radio)
            options_layout.addStretch()
            layout.addWidget(options)

        if view.statistics_options:
            options = QWidget()
            options_layout = QHBoxLayout(options)
            options_layout.setContentsMargins(0, 0, 0, 0)
            options_layout.setSpacing(12)
            options_layout.addWidget(QLabel("統計表示:"))
            self.stats_text_radio = QRadioButton("従来の文字表示")
            self.stats_graph_radio = QRadioButton("グラフ表示")
            self.stats_text_radio.setChecked(True)
            self.stats_button_group = QButtonGroup(self)
            self.stats_button_group.addButton(self.stats_text_radio)
            self.stats_button_group.addButton(self.stats_graph_radio)
            options_layout.addWidget(self.stats_text_radio)
            options_layout.addWidget(self.stats_graph_radio)
            options_layout.addStretch()
            layout.addWidget(options)

        if view.falling_notes_options:
            options = QWidget()
            options_layout = QFormLayout(options)
            options_layout.setContentsMargins(0, 0, 0, 0)
            options_layout.setSpacing(7)

            self.play_side_combo = QComboBox()
            self.play_side_combo.addItems(("1P", "2P", "DP"))
            self.play_side_combo.setStyleSheet(
                "QComboBox { background: #f0f0f0; color: #111111; "
                "border: 1px solid #777777; border-radius: 4px; padding: 4px 8px; }"
                "QComboBox QAbstractItemView { background: #f0f0f0; color: #111111; "
                "selection-background-color: #3977bd; selection-color: #ffffff; "
                "border: 1px solid #777777; outline: none; }"
            )
            options_layout.addRow("プレイサイド:", self.play_side_combo)

            self.green_number_spin = QSpinBox()
            self.green_number_spin.setRange(100, 9999)
            self.green_number_spin.setValue(self.green_number)
            self.green_number_spin.setSuffix("  (緑数字)")
            options_layout.addRow("スクロール速度:", self.green_number_spin)

            self.display_period_spin = QSpinBox()
            self.display_period_spin.setRange(100, 60000)
            self.display_period_spin.setValue(self.display_period_ms)
            self.display_period_spin.setSuffix(" ms")
            self.display_period_spin.setToolTip(
                "スクラッチと1～7鍵の入力履歴を画面に残す時間"
            )
            options_layout.addRow("表示期間:", self.display_period_spin)

            self.show_header_checkbox = QCheckBox("表示")
            self.show_header_checkbox.setChecked(True)
            options_layout.addRow("ヘッダー:", self.show_header_checkbox)
            layout.addWidget(options)

        self.size_label = QLabel()
        self.size_label.setStyleSheet("color: #a9cfff;")
        layout.addWidget(self.size_label)

        self.drag_label = HtmlDragLabel(QUrl(), QPixmap(), self)
        layout.addWidget(self.drag_label)

        self.update_variant()

        if view.width_without_labels is not None:
            self.labels_on_radio.toggled.connect(self.update_variant)
        if view.statistics_options:
            self.stats_text_radio.toggled.connect(self.update_variant)
        if view.falling_notes_options:
            self.play_side_combo.currentTextChanged.connect(self.update_variant)
            self.green_number_spin.valueChanged.connect(self.update_variant)
            self.display_period_spin.valueChanged.connect(self.update_variant)
            self.show_header_checkbox.toggled.connect(self.update_variant)

    def update_variant(self, *_):
        show_labels = (
            self.labels_on_radio.isChecked()
            if self.view.width_without_labels is not None
            else True
        )
        stats_view = (
            "graph"
            if self.view.statistics_options and self.stats_graph_radio.isChecked()
            else "text"
        )
        self.show_labels = show_labels
        self.stats_view = stats_view
        if self.view.falling_notes_options:
            self.play_side = self.play_side_combo.currentText()
            self.green_number = self.green_number_spin.value()
            self.display_period_ms = self.display_period_spin.value()
            self.show_header = self.show_header_checkbox.isChecked()
        thumbnail_path = (
            self.html_dir
            / "thumbnails"
            / self.view.thumbnail_filename_for(show_labels, stats_view, self.play_side)
        )
        if not thumbnail_path.exists():
            thumbnail_path = self.html_dir / "thumbnails" / self.view.thumbnail_filename
        pixmap = QPixmap(str(thumbnail_path))
        self.thumbnail.clear()
        if pixmap.isNull():
            self.thumbnail.setText("プレビューなし")
        else:
            self.thumbnail.setPixmap(
                pixmap.scaled(
                    self.thumbnail.size(),
                    Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation,
                )
            )
        width = self.view.width_for(show_labels, self.play_side)
        self.size_label.setText(f"推奨サイズ: {width} × {self.view.height}")
        self.drag_label.set_source(
            build_obs_source_url(
                self.view,
                self.server_port,
                show_labels,
                stats_view,
                self.play_side,
                self.green_number,
                self.display_period_ms,
                self.show_header,
            ),
            pixmap,
        )


class HtmlCatalogWindow(QWidget):
    def __init__(self, html_dir: Path, server_port: int, parent=None):
        super().__init__(parent, Qt.WindowType.Window)
        self.server_port = server_port
        self.setWindowTitle("OBS用テンプレート - HTMLカタログ")
        self.resize(920, 720)
        self.setMinimumSize(500, 420)

        outer_layout = QVBoxLayout(self)
        outer_layout.setContentsMargins(10, 10, 10, 10)

        guide = QLabel(
            "使いたいビューの「ここをOBSへD&D」を、OBSのプレビュー画面へドラッグしてください。"
            "確認画面が表示された場合は「はい」を選んでください。"
        )
        guide.setWordWrap(True)
        guide.setStyleSheet("font-size: 14px; padding: 2px 4px 8px 4px;")
        outer_layout.addWidget(guide)

        scroll_area = QScrollArea()
        scroll_area.setWidgetResizable(True)
        scroll_area.setFrameShape(QFrame.Shape.NoFrame)
        outer_layout.addWidget(scroll_area)

        contents = QWidget()
        grid = QGridLayout(contents)
        grid.setContentsMargins(4, 4, 4, 4)
        grid.setHorizontalSpacing(10)
        grid.setVerticalSpacing(10)
        grid.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignHCenter)
        for index, view in enumerate(HTML_VIEWS):
            grid.addWidget(
                HtmlViewCard(view, html_dir, server_port), index // 2, index % 2
            )
        scroll_area.setWidget(contents)
