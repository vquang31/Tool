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

from change_link_tool.application.scan_metadata import (
    LOGO_SHA256,
    aggregate_metadata,
)
from change_link_tool.domain.enums import AggregateStatus, NetworkId, ScanStatus
from change_link_tool.domain.models import (
    AggregatedValue,
    BundleExportResult,
    BundleScanResult,
    EditRequest,
    LogoFieldEdit,
    StringFieldEdit,
)
from change_link_tool.infrastructure.luna_config_editor import (
    ANDROID_LINK,
    APPLICATION_NAME,
    IOS_LINK,
)
from change_link_tool.infrastructure.preloader_logo_editor import validate_image
from change_link_tool.ui.workers import ExportWorker, ScanWorker


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("ChangeLink Tool")
        self.setMinimumSize(980, 700)
        self._thread_pool = QThreadPool.globalInstance()
        self._active_workers: set[object] = set()
        self._cancellation: threading.Event | None = None
        self._scan_result: BundleScanResult | None = None
        self._selected_logo: bytes | None = None
        self._selected_logo_mime: str | None = None
        self._batch_window: QMainWindow | None = None
        self._settings = QSettings("ChangeLinkTool", "ChangeLinkTool")
        self._build_ui()
        geometry = self._settings.value("windowGeometry")
        if geometry is not None:
            self.restoreGeometry(geometry)

    def _build_ui(self) -> None:
        root = QWidget(self)
        layout = QVBoxLayout(root)

        mode_row = QHBoxLayout()
        mode_row.addWidget(QLabel("Chế độ hiện tại: chỉnh một bundle ZIP"))
        mode_row.addStretch(1)
        self.open_batch_button = QPushButton("Mở Batch Folder Tool")
        self.open_batch_button.clicked.connect(self._open_batch_window)
        mode_row.addWidget(self.open_batch_button)
        layout.addLayout(mode_row)

        input_row = QHBoxLayout()
        self.input_path = QLineEdit()
        self.input_path.setReadOnly(True)
        self.choose_input_button = QPushButton("Chọn bundle ZIP")
        self.choose_input_button.clicked.connect(self._choose_input)
        input_row.addWidget(QLabel("Input:"))
        input_row.addWidget(self.input_path, 1)
        input_row.addWidget(self.choose_input_button)
        layout.addLayout(input_row)

        self.network_table = QTableWidget(0, 6)
        self.network_table.setHorizontalHeaderLabels(
            ["Apply", "Network", "Status", "Game name", "Artifact", "Message"]
        )
        header = self.network_table.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(4, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(5, QHeaderView.ResizeMode.Stretch)
        self.network_table.itemChanged.connect(self._refresh_aggregates_for_selection)
        layout.addWidget(self.network_table, 1)

        editor_group = QGroupBox("Thuộc tính áp dụng cho network đã chọn")
        editor_layout = QGridLayout(editor_group)
        self.apply_name, self.game_name = self._add_edit_row(editor_layout, 0, "Game name")
        self.apply_ios, self.ios_link = self._add_edit_row(editor_layout, 1, "iOS link")
        self.apply_android, self.android_link = self._add_edit_row(
            editor_layout, 2, "Android link"
        )

        self.apply_logo = QCheckBox("Apply")
        self.logo_preview = QLabel("Chưa có logo")
        self.logo_preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.logo_preview.setMinimumSize(120, 120)
        self.logo_preview.setMaximumSize(180, 180)
        self.choose_logo_button = QPushButton("Chọn PNG/JPEG")
        self.choose_logo_button.clicked.connect(self._choose_logo)
        logo_row = QHBoxLayout()
        logo_row.addWidget(self.logo_preview)
        logo_row.addWidget(self.choose_logo_button)
        logo_row.addStretch(1)
        editor_layout.addWidget(self.apply_logo, 3, 0)
        editor_layout.addWidget(QLabel("Logo"), 3, 1)
        editor_layout.addLayout(logo_row, 3, 2)
        layout.addWidget(editor_group)

        action_row = QHBoxLayout()
        self.progress = QProgressBar()
        self.progress.setRange(0, 1)
        self.status_label = QLabel("Sẵn sàng")
        self.cancel_button = QPushButton("Hủy")
        self.cancel_button.setEnabled(False)
        self.cancel_button.clicked.connect(self._cancel_job)
        self.export_button = QPushButton("Save & Export")
        self.export_button.setEnabled(False)
        self.export_button.clicked.connect(self._choose_output_and_export)
        action_row.addWidget(self.status_label)
        action_row.addWidget(self.progress, 1)
        action_row.addWidget(self.cancel_button)
        action_row.addWidget(self.export_button)
        layout.addLayout(action_row)
        self.setCentralWidget(root)

    def _open_batch_window(self) -> None:
        from change_link_tool.ui.batch_window import BatchWindow

        if self._batch_window is None:
            self._batch_window = BatchWindow(self)
        self._batch_window.show()
        self._batch_window.raise_()
        self._batch_window.activateWindow()

    @staticmethod
    def _add_edit_row(
        layout: QGridLayout,
        row: int,
        label: str,
    ) -> tuple[QCheckBox, QLineEdit]:
        apply = QCheckBox("Apply")
        field = QLineEdit()
        layout.addWidget(apply, row, 0)
        layout.addWidget(QLabel(label), row, 1)
        layout.addWidget(field, row, 2)
        return apply, field

    def _choose_input(self) -> None:
        filename, _ = QFileDialog.getOpenFileName(
            self,
            "Chọn Luna paid-network bundle",
            str(self._settings.value("lastInputDir", "")),
            "ZIP files (*.zip)",
        )
        if filename:
            self._settings.setValue("lastInputDir", str(Path(filename).parent))
            self._start_scan(Path(filename))

    def _start_scan(self, path: Path) -> None:
        self._set_busy(True, "Đang kiểm tra bundle...")
        self.input_path.setText(str(path))
        self._scan_result = None
        self.network_table.setRowCount(0)
        self._cancellation = threading.Event()
        worker = ScanWorker(path, self._cancellation)
        self._active_workers.add(worker)
        worker.signals.progress.connect(self._on_progress)
        worker.signals.succeeded.connect(lambda result: self._on_scan_success(result, worker))
        worker.signals.failed.connect(lambda message: self._on_job_failed(message, worker))
        worker.signals.cancelled.connect(lambda message: self._on_job_cancelled(message, worker))
        self._thread_pool.start(worker)

    def _on_scan_success(self, result: object, worker: object) -> None:
        self._finish_worker(worker)
        if not isinstance(result, BundleScanResult):
            self._show_error("Scan trả về kiểu dữ liệu không hợp lệ")
            return
        self._scan_result = result
        self._populate_network_table(result)
        self._apply_aggregates(result.aggregated_fields, result.logo_payloads, reset_edits=True)
        ready = sum(item.status is ScanStatus.READY for item in result.network_results)
        self.status_label.setText(f"Đã đọc {ready}/{len(result.network_results)} network")
        self.export_button.setEnabled(ready > 0)

    def _populate_network_table(self, result: BundleScanResult) -> None:
        self.network_table.blockSignals(True)
        self.network_table.setRowCount(len(result.network_results))
        for row, item in enumerate(result.network_results):
            apply_item = QTableWidgetItem()
            apply_item.setData(Qt.ItemDataRole.UserRole, item.network.value)
            if item.status is ScanStatus.READY:
                apply_item.setFlags(apply_item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
                apply_item.setCheckState(Qt.CheckState.Checked)
            else:
                apply_item.setFlags(apply_item.flags() & ~Qt.ItemFlag.ItemIsEnabled)
                apply_item.setCheckState(Qt.CheckState.Unchecked)
            artifact = item.location.outer_entry if item.location is not None else "-"
            game_name = item.metadata.application_name if item.metadata is not None else "-"
            message = "; ".join((*item.warnings, *item.errors))
            values = (
                apply_item,
                QTableWidgetItem(item.network.value),
                QTableWidgetItem(item.status.value.upper()),
                QTableWidgetItem(game_name),
                QTableWidgetItem(artifact),
                QTableWidgetItem(message),
            )
            for column, value in enumerate(values):
                self.network_table.setItem(row, column, value)
        self.network_table.blockSignals(False)

    def _apply_aggregates(
        self,
        aggregates: dict[str, AggregatedValue],
        logo_payloads: dict[str, bytes],
        *,
        reset_edits: bool,
    ) -> None:
        if reset_edits:
            self.apply_name.setChecked(False)
            self.apply_ios.setChecked(False)
            self.apply_android.setChecked(False)
            self.apply_logo.setChecked(False)
            self._selected_logo = None
            self._selected_logo_mime = None
        if not self.apply_name.isChecked():
            self._set_aggregate_field(self.game_name, aggregates[APPLICATION_NAME])
        if not self.apply_ios.isChecked():
            self._set_aggregate_field(self.ios_link, aggregates[IOS_LINK])
        if not self.apply_android.isChecked():
            self._set_aggregate_field(self.android_link, aggregates[ANDROID_LINK])
        if self.apply_logo.isChecked():
            return
        self._selected_logo = None
        self._selected_logo_mime = None
        logo = aggregates[LOGO_SHA256]
        if logo.status is AggregateStatus.COMMON and logo.value is not None:
            payload = logo_payloads.get(logo.value)
            if payload is not None:
                self._show_logo(payload)
                return
        self.logo_preview.setPixmap(QPixmap())
        self.logo_preview.setText(
            "Nhiều logo khác nhau" if logo.status is AggregateStatus.MIXED else "Không có logo"
        )

    @staticmethod
    def _set_aggregate_field(field: QLineEdit, aggregate: AggregatedValue) -> None:
        if aggregate.status is AggregateStatus.COMMON and aggregate.value is not None:
            field.setText(aggregate.value)
            field.setPlaceholderText("")
        elif aggregate.status is AggregateStatus.MIXED:
            field.clear()
            field.setPlaceholderText("Nhiều giá trị khác nhau")
        else:
            field.clear()
            field.setPlaceholderText("Không có dữ liệu")

    def _refresh_aggregates_for_selection(self, item: QTableWidgetItem) -> None:
        if item.column() != 0 or self._scan_result is None:
            return
        aggregates = aggregate_metadata(
            self._scan_result.network_results,
            self._selected_networks(),
        )
        self._apply_aggregates(
            aggregates,
            self._scan_result.logo_payloads,
            reset_edits=False,
        )

    def _choose_logo(self) -> None:
        filename, _ = QFileDialog.getOpenFileName(
            self,
            "Chọn logo",
            str(self._settings.value("lastLogoDir", "")),
            "Images (*.png *.jpg *.jpeg)",
        )
        if not filename:
            return
        self._settings.setValue("lastLogoDir", str(Path(filename).parent))
        try:
            payload = Path(filename).read_bytes()
            metadata = validate_image(payload)
        except Exception as error:
            self._show_error(str(error))
            return
        self._selected_logo = payload
        self._selected_logo_mime = metadata.mime_type.value
        self.apply_logo.setChecked(True)
        self._show_logo(payload)
        self.status_label.setText(
            f"Logo mới: {metadata.width}x{metadata.height}, {metadata.byte_size} bytes"
        )

    def _show_logo(self, payload: bytes) -> None:
        pixmap = QPixmap()
        if not pixmap.loadFromData(payload):
            self.logo_preview.setText("Không thể preview")
            return
        self.logo_preview.setText("")
        self.logo_preview.setPixmap(
            pixmap.scaled(
                160,
                160,
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
        )

    def _selected_networks(self) -> frozenset[NetworkId]:
        selected: set[NetworkId] = set()
        for row in range(self.network_table.rowCount()):
            item = self.network_table.item(row, 0)
            if item is not None and item.checkState() == Qt.CheckState.Checked:
                selected.add(NetworkId(str(item.data(Qt.ItemDataRole.UserRole))))
        return frozenset(selected)

    def _choose_output_and_export(self) -> None:
        if self._scan_result is None:
            return
        input_path = Path(self._scan_result.input_path)
        output_directory = Path(
            str(self._settings.value("lastOutputDir", str(input_path.parent)))
        )
        suggested = output_directory / f"{input_path.stem}_changed.zip"
        filename, _ = QFileDialog.getSaveFileName(
            self,
            "Lưu bundle đã chỉnh sửa",
            str(suggested),
            "ZIP files (*.zip)",
        )
        if not filename:
            return
        self._settings.setValue("lastOutputDir", str(Path(filename).parent))
        request = EditRequest(
            selected_networks=self._selected_networks(),
            application_name=StringFieldEdit(self.apply_name.isChecked(), self.game_name.text()),
            ios_link=StringFieldEdit(self.apply_ios.isChecked(), self.ios_link.text()),
            android_link=StringFieldEdit(
                self.apply_android.isChecked(), self.android_link.text()
            ),
            logo=LogoFieldEdit(
                self.apply_logo.isChecked(), self._selected_logo, self._selected_logo_mime
            ),
        )
        self._start_export(request, Path(filename))

    def _start_export(self, request: EditRequest, output: Path) -> None:
        if self._scan_result is None:
            return
        self._set_busy(True, "Đang dựng và kiểm tra output...")
        self._cancellation = threading.Event()
        worker = ExportWorker(self._scan_result, request, output, self._cancellation)
        self._active_workers.add(worker)
        worker.signals.progress.connect(self._on_progress)
        worker.signals.succeeded.connect(lambda result: self._on_export_success(result, worker))
        worker.signals.failed.connect(lambda message: self._on_job_failed(message, worker))
        worker.signals.cancelled.connect(lambda message: self._on_job_cancelled(message, worker))
        self._thread_pool.start(worker)

    def _on_export_success(self, result: object, worker: object) -> None:
        self._finish_worker(worker)
        if not isinstance(result, BundleExportResult):
            self._show_error("Export trả về kiểu dữ liệu không hợp lệ")
            return
        self.status_label.setText("Export và verification thành công")
        networks = ", ".join(item.network.value for item in result.network_results)
        message = QMessageBox(self)
        message.setWindowTitle("Export thành công")
        message.setIcon(QMessageBox.Icon.Information)
        message.setText(
            f"Output: {result.output_path}\n"
            f"Networks: {networks}\n"
            f"SHA-256: {result.output_sha256}"
        )
        open_button = message.addButton("Mở thư mục", QMessageBox.ButtonRole.ActionRole)
        message.addButton(QMessageBox.StandardButton.Close)
        message.exec()
        if message.clickedButton() is open_button:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(Path(result.output_path).parent)))

    def _on_progress(self, current: int, total: int, network: str) -> None:
        self.progress.setRange(0, max(total, 1))
        self.progress.setValue(current)
        self.status_label.setText(f"{current}/{total}: {network}")

    def _cancel_job(self) -> None:
        if self._cancellation is not None:
            self._cancellation.set()
            self.status_label.setText("Đang hủy an toàn...")
            self.cancel_button.setEnabled(False)

    def _on_job_failed(self, message: str, worker: object) -> None:
        self._finish_worker(worker)
        self._show_error(message)

    def _on_job_cancelled(self, message: str, worker: object) -> None:
        self._finish_worker(worker)
        self.status_label.setText(message)

    def _finish_worker(self, worker: object) -> None:
        self._active_workers.discard(worker)
        self._cancellation = None
        self._set_busy(False, self.status_label.text())

    def _set_busy(self, busy: bool, status: str) -> None:
        self.choose_input_button.setEnabled(not busy)
        self.export_button.setEnabled(not busy and self._scan_result is not None)
        self.cancel_button.setEnabled(busy)
        self.status_label.setText(status)
        if busy:
            self.progress.setRange(0, 0)
        else:
            self.progress.setRange(0, 1)
            self.progress.setValue(1 if self._scan_result is not None else 0)

    def _show_error(self, message: str) -> None:
        self.status_label.setText("Có lỗi")
        QMessageBox.critical(self, "ChangeLink Tool", message)

    def closeEvent(self, event: QCloseEvent) -> None:
        if self._cancellation is not None:
            self._cancellation.set()
        self._settings.setValue("windowGeometry", self.saveGeometry())
        super().closeEvent(event)
