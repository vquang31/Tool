from __future__ import annotations

import threading
from pathlib import Path

from PySide6.QtCore import QSettings, Qt, QThreadPool, QUrl
from PySide6.QtGui import QCloseEvent, QDesktopServices, QPixmap
from PySide6.QtWidgets import (
    QCheckBox,
    QFileDialog,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from change_link_tool.application.batch_export import discover_bundle_zips
from change_link_tool.domain.models import (
    BatchEditRequest,
    BatchExportResult,
    LogoFieldEdit,
    StringFieldEdit,
)
from change_link_tool.infrastructure.preloader_logo_editor import validate_image
from change_link_tool.ui.workers import BatchExportWorker


class BatchWindow(QMainWindow):
    """Batch editor for a directory tree containing multiple Luna bundle ZIPs."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("ChangeLink Tool - Batch Folder")
        self.setMinimumSize(940, 680)
        self._settings = QSettings("ChangeLinkTool", "ChangeLinkTool")
        self._thread_pool = QThreadPool.globalInstance()
        self._worker: BatchExportWorker | None = None
        self._cancellation: threading.Event | None = None
        self._selected_logo: bytes | None = None
        self._selected_logo_mime: str | None = None
        self._build_ui()
        geometry = self._settings.value("batchWindowGeometry")
        if geometry is not None:
            self.restoreGeometry(geometry)

    def _build_ui(self) -> None:
        root = QWidget(self)
        layout = QVBoxLayout(root)

        input_row = QHBoxLayout()
        self.input_path = QLineEdit()
        self.input_path.setReadOnly(True)
        self.choose_input_button = QPushButton("Chọn folder B")
        self.choose_input_button.clicked.connect(self._choose_input)
        self.recursive = QCheckBox("Tìm trong thư mục con")
        self.recursive.setChecked(True)
        self.recursive.toggled.connect(self._refresh_candidates)
        input_row.addWidget(QLabel("Input folder:"))
        input_row.addWidget(self.input_path, 1)
        input_row.addWidget(self.choose_input_button)
        input_row.addWidget(self.recursive)
        layout.addLayout(input_row)

        output_row = QHBoxLayout()
        self.output_path = QLineEdit()
        self.choose_output_button = QPushButton("Chọn thư mục cha")
        self.choose_output_button.clicked.connect(self._choose_output_parent)
        output_row.addWidget(QLabel("Output folder mới:"))
        output_row.addWidget(self.output_path, 1)
        output_row.addWidget(self.choose_output_button)
        layout.addLayout(output_row)

        self.bundle_table = QTableWidget(0, 3)
        self.bundle_table.setHorizontalHeaderLabels(["Bundle ZIP", "Trạng thái", "Chi tiết"])
        header = self.bundle_table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        layout.addWidget(self.bundle_table, 1)

        editor = QGroupBox("Thuộc tính áp dụng cho mọi network READY trong mọi bundle")
        editor_layout = QGridLayout(editor)
        self.apply_name, self.game_name = self._add_edit_row(editor_layout, 0, "Game name")
        self.apply_ios, self.ios_link = self._add_edit_row(editor_layout, 1, "iOS link")
        self.apply_android, self.android_link = self._add_edit_row(
            editor_layout, 2, "Android link"
        )
        self.apply_logo = QCheckBox("Apply")
        self.logo_preview = QLabel("Chưa chọn logo")
        self.logo_preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.logo_preview.setFixedSize(130, 100)
        self.choose_logo_button = QPushButton("Chọn PNG/JPEG")
        self.choose_logo_button.clicked.connect(self._choose_logo)
        logo_row = QHBoxLayout()
        logo_row.addWidget(self.logo_preview)
        logo_row.addWidget(self.choose_logo_button)
        logo_row.addStretch(1)
        editor_layout.addWidget(self.apply_logo, 3, 0)
        editor_layout.addWidget(QLabel("Logo"), 3, 1)
        editor_layout.addLayout(logo_row, 3, 2)
        layout.addWidget(editor)

        action_row = QHBoxLayout()
        self.status_label = QLabel("Chọn folder chứa các bundle ZIP")
        self.progress = QProgressBar()
        self.progress.setRange(0, 1)
        self.cancel_button = QPushButton("Hủy")
        self.cancel_button.setEnabled(False)
        self.cancel_button.clicked.connect(self._cancel)
        self.run_button = QPushButton("Batch Export")
        self.run_button.setEnabled(False)
        self.run_button.clicked.connect(self._start)
        action_row.addWidget(self.status_label)
        action_row.addWidget(self.progress, 1)
        action_row.addWidget(self.cancel_button)
        action_row.addWidget(self.run_button)
        layout.addLayout(action_row)
        self.setCentralWidget(root)

    @staticmethod
    def _add_edit_row(
        layout: QGridLayout, row: int, label: str
    ) -> tuple[QCheckBox, QLineEdit]:
        apply = QCheckBox("Apply")
        field = QLineEdit()
        layout.addWidget(apply, row, 0)
        layout.addWidget(QLabel(label), row, 1)
        layout.addWidget(field, row, 2)
        return apply, field

    def _choose_input(self) -> None:
        directory = QFileDialog.getExistingDirectory(
            self,
            "Chọn folder B chứa nhiều bundle ZIP",
            str(self._settings.value("lastBatchInputDir", "")),
        )
        if not directory:
            return
        path = Path(directory)
        self._settings.setValue("lastBatchInputDir", str(path))
        self.input_path.setText(str(path))
        self.output_path.setText(str(path.parent / f"{path.name}_changed"))
        self._refresh_candidates()

    def _choose_output_parent(self) -> None:
        input_path = Path(self.input_path.text()) if self.input_path.text() else None
        start = input_path.parent if input_path is not None else Path()
        directory = QFileDialog.getExistingDirectory(self, "Chọn thư mục cha output", str(start))
        if not directory:
            return
        name = f"{input_path.name}_changed" if input_path is not None else "batch_changed"
        self.output_path.setText(str(Path(directory) / name))

    def _refresh_candidates(self) -> None:
        if not self.input_path.text():
            return
        root = Path(self.input_path.text())
        try:
            candidates = discover_bundle_zips(root, recursive=self.recursive.isChecked())
        except Exception as error:
            QMessageBox.critical(self, "Batch ChangeLink Tool", str(error))
            return
        self.bundle_table.setRowCount(len(candidates))
        for row, path in enumerate(candidates):
            self.bundle_table.setItem(row, 0, QTableWidgetItem(str(path.relative_to(root))))
            self.bundle_table.setItem(row, 1, QTableWidgetItem("Chờ xử lý"))
            self.bundle_table.setItem(row, 2, QTableWidgetItem(""))
        self.status_label.setText(f"Đã tìm thấy {len(candidates)} bundle ZIP")
        self.run_button.setEnabled(bool(candidates))

    def _choose_logo(self) -> None:
        filename, _ = QFileDialog.getOpenFileName(
            self,
            "Chọn logo dùng cho batch",
            str(self._settings.value("lastLogoDir", "")),
            "Images (*.png *.jpg *.jpeg)",
        )
        if not filename:
            return
        try:
            payload = Path(filename).read_bytes()
            metadata = validate_image(payload)
        except Exception as error:
            QMessageBox.critical(self, "Batch ChangeLink Tool", str(error))
            return
        self._settings.setValue("lastLogoDir", str(Path(filename).parent))
        self._selected_logo = payload
        self._selected_logo_mime = metadata.mime_type.value
        self.apply_logo.setChecked(True)
        pixmap = QPixmap()
        pixmap.loadFromData(payload)
        self.logo_preview.setPixmap(
            pixmap.scaled(
                120,
                90,
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
        )

    def _start(self) -> None:
        edits = BatchEditRequest(
            application_name=StringFieldEdit(self.apply_name.isChecked(), self.game_name.text()),
            ios_link=StringFieldEdit(self.apply_ios.isChecked(), self.ios_link.text()),
            android_link=StringFieldEdit(
                self.apply_android.isChecked(), self.android_link.text()
            ),
            logo=LogoFieldEdit(
                self.apply_logo.isChecked(), self._selected_logo, self._selected_logo_mime
            ),
        )
        self._cancellation = threading.Event()
        self._worker = BatchExportWorker(
            Path(self.input_path.text()),
            Path(self.output_path.text()),
            edits,
            self.recursive.isChecked(),
            self._cancellation,
        )
        self._worker.signals.progress.connect(self._on_progress)
        self._worker.signals.succeeded.connect(self._on_success)
        self._worker.signals.failed.connect(self._on_failed)
        self._set_busy(True)
        self._thread_pool.start(self._worker)

    def _on_progress(self, completed: int, total: int, path: str, stage: str) -> None:
        self.progress.setRange(0, max(total, 1))
        self.progress.setValue(completed)
        self.status_label.setText(f"{completed}/{total} - {stage}: {path}")

    def _on_success(self, value: object) -> None:
        self._set_busy(False)
        if not isinstance(value, BatchExportResult):
            self._on_failed("Batch worker trả về dữ liệu không hợp lệ")
            return
        by_input = {item.input_path: item for item in value.bundles}
        root = Path(value.input_directory)
        for row in range(self.bundle_table.rowCount()):
            path_item = self.bundle_table.item(row, 0)
            if path_item is None:
                continue
            relative = path_item.text()
            result = by_input.get(str(root / relative))
            if result is None:
                status, detail = ("Đã hủy", "Chưa xử lý")
            elif result.success:
                status = "Thành công"
                detail = f"{len(result.updated_networks)} network - {result.output_path}"
            else:
                status, detail = ("Lỗi", result.message)
            self.bundle_table.setItem(row, 1, QTableWidgetItem(status))
            self.bundle_table.setItem(row, 2, QTableWidgetItem(detail))
        suffix = " (đã hủy)" if value.cancelled else ""
        self.status_label.setText(
            f"Hoàn tất: {value.succeeded_count} thành công, "
            f"{value.failed_count} lỗi{suffix}"
        )
        message = QMessageBox(self)
        message.setWindowTitle("Kết quả batch")
        message.setText(self.status_label.text())
        open_button = message.addButton("Mở output", QMessageBox.ButtonRole.ActionRole)
        message.addButton(QMessageBox.StandardButton.Close)
        message.exec()
        if message.clickedButton() is open_button:
            QDesktopServices.openUrl(QUrl.fromLocalFile(value.output_directory))

    def _on_failed(self, message: str) -> None:
        self._set_busy(False)
        self.status_label.setText("Batch thất bại trước khi xử lý")
        QMessageBox.critical(self, "Batch ChangeLink Tool", message)

    def _cancel(self) -> None:
        if self._cancellation is not None:
            self._cancellation.set()
            self.cancel_button.setEnabled(False)
            self.status_label.setText("Đang hủy an toàn...")

    def _set_busy(self, busy: bool) -> None:
        self.choose_input_button.setEnabled(not busy)
        self.choose_output_button.setEnabled(not busy)
        self.recursive.setEnabled(not busy)
        self.run_button.setEnabled(not busy and self.bundle_table.rowCount() > 0)
        self.cancel_button.setEnabled(busy)
        if not busy:
            self._worker = None
            self._cancellation = None

    def closeEvent(self, event: QCloseEvent) -> None:
        if self._cancellation is not None:
            self._cancellation.set()
        self._settings.setValue("batchWindowGeometry", self.saveGeometry())
        super().closeEvent(event)
