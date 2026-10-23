from __future__ import annotations

import logging
import threading
from pathlib import Path

from PySide6.QtCore import QObject, QRunnable, Signal, Slot

from change_link_tool.application.batch_export import export_batch
from change_link_tool.application.export_bundle import export_bundle
from change_link_tool.application.scan_metadata import scan_bundle_metadata
from change_link_tool.domain.errors import ExportCancelledError, ScanCancelledError
from change_link_tool.domain.models import (
    BatchEditRequest,
    BundleScanResult,
    EditRequest,
)

LOGGER = logging.getLogger(__name__)


class WorkerSignals(QObject):
    succeeded = Signal(object)
    failed = Signal(str)
    cancelled = Signal(str)
    progress = Signal(int, int, str)


class ScanWorker(QRunnable):
    def __init__(self, path: Path, cancellation: threading.Event) -> None:
        super().__init__()
        self.path = path
        self.cancellation = cancellation
        self.signals = WorkerSignals()

    @Slot()
    def run(self) -> None:
        try:
            result = scan_bundle_metadata(
                self.path,
                progress=lambda current, total, network: self.signals.progress.emit(
                    current, total, network.value
                ),
                is_cancelled=self.cancellation.is_set,
            )
        except ScanCancelledError as error:
            self.signals.cancelled.emit(str(error))
        except Exception as error:  # UI boundary reports unexpected errors to the user.
            LOGGER.exception("Bundle scan failed")
            self.signals.failed.emit(str(error))
        else:
            self.signals.succeeded.emit(result)


class ExportWorker(QRunnable):
    def __init__(
        self,
        scan_result: BundleScanResult,
        request: EditRequest,
        output_path: Path,
        cancellation: threading.Event,
    ) -> None:
        super().__init__()
        self.scan_result = scan_result
        self.request = request
        self.output_path = output_path
        self.cancellation = cancellation
        self.signals = WorkerSignals()

    @Slot()
    def run(self) -> None:
        try:
            result = export_bundle(
                self.scan_result,
                self.request,
                self.output_path,
                progress=lambda current, total, network: self.signals.progress.emit(
                    current, total, network.value
                ),
                is_cancelled=self.cancellation.is_set,
            )
        except ExportCancelledError as error:
            self.signals.cancelled.emit(str(error))
        except Exception as error:  # UI boundary reports validation and unexpected errors.
            LOGGER.exception("Bundle export failed")
            self.signals.failed.emit(str(error))
        else:
            self.signals.succeeded.emit(result)


class BatchWorkerSignals(QObject):
    succeeded = Signal(object)
    failed = Signal(str)
    progress = Signal(int, int, str, str)


class BatchExportWorker(QRunnable):
    def __init__(
        self,
        input_directory: Path,
        output_directory: Path,
        edits: BatchEditRequest,
        recursive: bool,
        cancellation: threading.Event,
    ) -> None:
        super().__init__()
        self.input_directory = input_directory
        self.output_directory = output_directory
        self.edits = edits
        self.recursive = recursive
        self.cancellation = cancellation
        self.signals = BatchWorkerSignals()

    @Slot()
    def run(self) -> None:
        try:
            result = export_batch(
                self.input_directory,
                self.output_directory,
                self.edits,
                recursive=self.recursive,
                progress=self.signals.progress.emit,
                is_cancelled=self.cancellation.is_set,
            )
        except Exception as error:  # UI boundary reports validation and unexpected errors.
            LOGGER.exception("Batch export failed")
            self.signals.failed.emit(str(error))
        else:
            self.signals.succeeded.emit(result)
