from __future__ import annotations

import os
from collections.abc import Callable
from pathlib import Path

from change_link_tool.application.export_bundle import export_bundle, validate_edit_values
from change_link_tool.application.scan_metadata import scan_bundle_metadata
from change_link_tool.domain.enums import ScanStatus
from change_link_tool.domain.errors import (
    BatchInputError,
    ChangeLinkToolError,
    ExportCancelledError,
    ScanCancelledError,
)
from change_link_tool.domain.models import (
    BatchBundleResult,
    BatchEditRequest,
    BatchExportResult,
    EditRequest,
)

BatchProgressCallback = Callable[[int, int, str, str], None]
CancellationCheck = Callable[[], bool]


def discover_bundle_zips(input_directory: Path, *, recursive: bool = True) -> tuple[Path, ...]:
    """Return stable, case-insensitively sorted ZIP candidates from a directory."""
    root = input_directory.resolve()
    if not root.exists() or not root.is_dir():
        raise BatchInputError(f"Input folder does not exist or is not a directory: {root}")
    if root.is_symlink():
        raise BatchInputError("Input folder cannot be a symbolic link")

    candidates = root.rglob("*") if recursive else root.iterdir()
    paths = tuple(
        sorted(
            (
                path
                for path in candidates
                if path.is_file() and not path.is_symlink() and path.suffix.casefold() == ".zip"
            ),
            key=lambda path: str(path.relative_to(root)).casefold(),
        )
    )
    return paths


def export_batch(
    input_directory: Path,
    output_directory: Path,
    edits: BatchEditRequest,
    *,
    recursive: bool = True,
    progress: BatchProgressCallback | None = None,
    is_cancelled: CancellationCheck | None = None,
) -> BatchExportResult:
    """Scan and transactionally edit every ZIP, isolating failures per bundle."""
    input_root = input_directory.resolve()
    output_root = output_directory.resolve()
    _validate_batch_paths(input_root, output_root)
    _validate_batch_edits(edits)
    inputs = discover_bundle_zips(input_root, recursive=recursive)
    if not inputs:
        raise BatchInputError("The selected folder contains no ZIP bundles")

    output_root.mkdir(parents=True, exist_ok=False)
    results: list[BatchBundleResult] = []
    total = len(inputs)
    cancelled = False

    for index, input_path in enumerate(inputs, start=1):
        if _is_cancelled(is_cancelled):
            cancelled = True
            break
        relative_path = input_path.relative_to(input_root)
        output_path = output_root / relative_path
        _report(progress, index - 1, total, relative_path, "Scanning")
        try:
            scan = scan_bundle_metadata(input_path, is_cancelled=is_cancelled)
            ready_networks = frozenset(
                item.network
                for item in scan.network_results
                if item.status is ScanStatus.READY
            )
            if not ready_networks:
                raise BatchInputError("Bundle has no READY networks")
            request = EditRequest(
                selected_networks=ready_networks,
                application_name=edits.application_name,
                ios_link=edits.ios_link,
                android_link=edits.android_link,
                logo=edits.logo,
            )
            _report(progress, index - 1, total, relative_path, "Exporting and verifying")
            export = export_bundle(
                scan,
                request,
                output_path,
                is_cancelled=is_cancelled,
            )
        except (ScanCancelledError, ExportCancelledError):
            cancelled = True
            break
        except (ChangeLinkToolError, OSError) as error:
            results.append(
                BatchBundleResult(
                    input_path=str(input_path),
                    output_path=None,
                    success=False,
                    updated_networks=(),
                    message=str(error),
                )
            )
        else:
            results.append(
                BatchBundleResult(
                    input_path=str(input_path),
                    output_path=export.output_path,
                    success=True,
                    updated_networks=tuple(
                        sorted(ready_networks, key=lambda network: network.value.casefold())
                    ),
                    message="Updated and verified",
                )
            )
        _report(progress, index, total, relative_path, "Completed")

    return BatchExportResult(
        input_directory=str(input_root),
        output_directory=str(output_root),
        bundles=tuple(results),
        discovered_count=total,
        cancelled=cancelled,
    )


def _validate_batch_paths(input_root: Path, output_root: Path) -> None:
    if not input_root.exists() or not input_root.is_dir():
        raise BatchInputError(f"Input folder does not exist or is not a directory: {input_root}")
    if output_root == input_root:
        raise BatchInputError("Output folder cannot overwrite the input folder")
    try:
        output_root.relative_to(input_root)
    except ValueError:
        pass
    else:
        raise BatchInputError("Output folder cannot be inside the input folder")
    if output_root.exists():
        raise BatchInputError(f"Output folder already exists: {output_root}")
def _validate_batch_edits(edits: BatchEditRequest) -> None:
    request = EditRequest(
        selected_networks=frozenset(),
        application_name=edits.application_name,
        ios_link=edits.ios_link,
        android_link=edits.android_link,
        logo=edits.logo,
    )
    try:
        validate_edit_values(request)
    except ChangeLinkToolError as error:
        raise BatchInputError(str(error)) from error


def _is_cancelled(is_cancelled: CancellationCheck | None) -> bool:
    return is_cancelled is not None and is_cancelled()


def _report(
    progress: BatchProgressCallback | None,
    completed: int,
    total: int,
    relative_path: Path,
    stage: str,
) -> None:
    if progress is not None:
        progress(completed, total, os.fspath(relative_path), stage)
