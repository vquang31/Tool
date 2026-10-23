from __future__ import annotations

import hashlib
import io
import os
import tempfile
import zipfile
from collections.abc import Callable
from dataclasses import dataclass, replace
from pathlib import Path
from urllib.parse import urlsplit

from change_link_tool.application.scan_metadata import scan_bundle_metadata
from change_link_tool.domain.enums import NetworkId, ScanStatus
from change_link_tool.domain.errors import (
    EditValidationError,
    ExportCancelledError,
    ExportError,
    VerificationError,
)
from change_link_tool.domain.models import (
    ArchiveInventory,
    ArtifactLocation,
    BundleExportResult,
    BundleScanResult,
    EditRequest,
    NetworkExportResult,
    NetworkScanResult,
)
from change_link_tool.infrastructure.html_codec import DecodedHtml, decode_html, encode_html
from change_link_tool.infrastructure.luna_config_editor import (
    ANDROID_LINK,
    APPLICATION_NAME,
    IOS_LINK,
    edit_luna_config,
)
from change_link_tool.infrastructure.preloader_logo_editor import (
    LogoLimits,
    edit_preloader_logo,
    validate_image,
)
from change_link_tool.infrastructure.safe_zip import ZipSafetyLimits, normalize_entry_name

ProgressCallback = Callable[[int, int, NetworkId], None]
CancellationCheck = Callable[[], bool]


@dataclass(frozen=True, slots=True)
class _LogicalSnapshot:
    sha256: str
    date_time: tuple[int, int, int, int, int, int]
    compress_type: int
    external_attr: int
    internal_attr: int
    create_system: int
    comment: bytes
    extra: bytes


def export_bundle(
    scan_result: BundleScanResult,
    request: EditRequest,
    output_path: Path,
    *,
    zip_limits: ZipSafetyLimits | None = None,
    logo_limits: LogoLimits | None = None,
    progress: ProgressCallback | None = None,
    is_cancelled: CancellationCheck | None = None,
) -> BundleExportResult:
    """Rebuild, verify, and atomically commit a changed bundle."""
    _validate_request(scan_result, request, output_path, logo_limits)
    _raise_if_cancelled(is_cancelled)
    input_path = Path(scan_result.input_path)
    _verify_input_fingerprint(input_path, scan_result)

    output_path = output_path.resolve()
    try:
        output_path.parent.mkdir(parents=True, exist_ok=True)
    except OSError as error:
        raise ExportError(f"Cannot create output directory: {error}") from error
    selected_results = _selected_ready_results(scan_result, request.selected_networks)
    selected_by_outer = {
        result.location.outer_entry: result
        for result in selected_results
        if result.location is not None
    }

    candidate_sha256 = ""
    candidate_size = 0
    try:
        with tempfile.TemporaryDirectory(
            prefix=".change-link-",
            dir=output_path.parent,
        ) as workspace:
            candidate = Path(workspace) / "candidate.zip"
            _rebuild_outer_zip(
                input_path,
                candidate,
                scan_result.bundle_inventory.archive,
                selected_by_outer,
                request,
                logo_limits,
                progress,
                is_cancelled,
            )
            _raise_if_cancelled(is_cancelled)
            candidate_scan = scan_bundle_metadata(
                candidate,
                zip_limits=zip_limits,
                logo_limits=logo_limits,
            )
            _verify_candidate(input_path, candidate, scan_result, candidate_scan, request)
            _raise_if_cancelled(is_cancelled)
            candidate_sha256 = _sha256_file(candidate)
            candidate_size = candidate.stat().st_size
            if output_path.exists():
                raise ExportError(
                    f"Output appeared during export; refusing overwrite: {output_path}"
                )
            try:
                os.rename(candidate, output_path)
            except OSError as error:
                raise ExportError(f"Cannot atomically commit output ZIP: {error}") from error
    except (OSError, zipfile.BadZipFile, RuntimeError) as error:
        if isinstance(error, ExportError):
            raise
        raise ExportError(f"Cannot rebuild output ZIP: {error}") from error

    network_results = tuple(
        NetworkExportResult(
            network=network,
            success=True,
            message="Updated and verified",
        )
        for network in sorted(request.selected_networks, key=lambda item: item.value.casefold())
    )
    return BundleExportResult(
        output_path=str(output_path),
        output_sha256=candidate_sha256,
        output_size=candidate_size,
        network_results=network_results,
        warnings=scan_result.warnings,
    )


def _validate_request(
    scan_result: BundleScanResult,
    request: EditRequest,
    output_path: Path,
    logo_limits: LogoLimits | None,
) -> None:
    if not request.selected_networks:
        raise EditValidationError("At least one network must be selected")
    validate_edit_values(request, logo_limits=logo_limits)

    input_path = Path(scan_result.input_path).resolve()
    resolved_output = output_path.resolve()
    if resolved_output == input_path:
        raise EditValidationError("Output path cannot overwrite the input ZIP")
    if resolved_output.suffix.casefold() != ".zip":
        raise EditValidationError("Output file must use the .zip extension")
    if resolved_output.exists():
        raise EditValidationError(f"Output already exists: {resolved_output}")

    by_network = {result.network: result for result in scan_result.network_results}
    for network in request.selected_networks:
        result = by_network.get(network)
        if result is None:
            raise EditValidationError(f"Selected network is not present: {network.value}")
        if result.status is not ScanStatus.READY or result.location is None:
            raise EditValidationError(f"Selected network is not ready: {network.value}")


def validate_edit_values(
    request: EditRequest,
    *,
    logo_limits: LogoLimits | None = None,
) -> None:
    """Validate shared edit values without requiring a scanned bundle or network selection."""
    if not any(
        edit.apply
        for edit in (
            request.application_name,
            request.ios_link,
            request.android_link,
            request.logo,
        )
    ):
        raise EditValidationError("At least one field must have Apply enabled")
    if request.application_name.apply and not request.application_name.value.strip():
        raise EditValidationError("Application name cannot be empty")
    if request.ios_link.apply:
        _validate_store_url(request.ios_link.value, "apps.apple.com", "iOS link")
    if request.android_link.apply:
        _validate_store_url(request.android_link.value, "play.google.com", "Android link")
    if request.logo.apply:
        if request.logo.image_bytes is None:
            raise EditValidationError("Logo Apply is enabled but no image was selected")
        validate_image(
            request.logo.image_bytes,
            declared_mime=request.logo.declared_mime,
            limits=logo_limits,
        )


def _validate_store_url(value: str, expected_host: str, label: str) -> None:
    if not value.strip():
        raise EditValidationError(f"{label} cannot be empty")
    parsed = urlsplit(value)
    host = (parsed.hostname or "").casefold()
    has_credentials = parsed.username is not None or parsed.password is not None
    if parsed.scheme.casefold() != "https" or host != expected_host or has_credentials:
        raise EditValidationError(
            f"{label} must be an HTTPS URL on {expected_host} without credentials"
        )


def _selected_ready_results(
    scan_result: BundleScanResult,
    selected: frozenset[NetworkId],
) -> list[NetworkScanResult]:
    by_network = {result.network: result for result in scan_result.network_results}
    return [by_network[network] for network in selected]


def _rebuild_outer_zip(
    input_path: Path,
    candidate: Path,
    inventory: ArchiveInventory,
    selected_by_outer: dict[str, NetworkScanResult],
    request: EditRequest,
    logo_limits: LogoLimits | None,
    progress: ProgressCallback | None,
    is_cancelled: CancellationCheck | None,
) -> None:
    completed = 0
    total = len(selected_by_outer)
    with (
        zipfile.ZipFile(input_path, mode="r") as source,
        zipfile.ZipFile(candidate, mode="w", strict_timestamps=False) as destination,
    ):
        destination.comment = source.comment
        normalized_by_raw = {entry.raw_name: entry.normalized_name for entry in inventory.entries}
        for info in source.infolist():
            _raise_if_cancelled(is_cancelled)
            data = source.read(info)
            normalized = normalized_by_raw[info.filename]
            selected_result = selected_by_outer.get(normalized)
            if selected_result is not None:
                location = selected_result.location
                if location is None:
                    raise ExportError(
                        f"Selected network has no location: {selected_result.network}"
                    )
                data = _modify_artifact(
                    data,
                    inventory,
                    location,
                    request,
                    logo_limits,
                )
                completed += 1
                if progress is not None:
                    progress(completed, total, selected_result.network)
            _write_entry(destination, info, data)


def _modify_artifact(
    artifact_payload: bytes,
    outer_inventory: ArchiveInventory,
    location: ArtifactLocation,
    request: EditRequest,
    logo_limits: LogoLimits | None,
) -> bytes:
    if location.inner_html_entry is None:
        return _modify_html(artifact_payload, request, logo_limits)

    nested_inventory = outer_inventory.nested_archives.get(location.outer_entry)
    if nested_inventory is None:
        raise ExportError(f"Missing nested inventory for {location.outer_entry}")
    normalized_by_raw = {
        entry.raw_name: entry.normalized_name for entry in nested_inventory.entries
    }
    output = io.BytesIO()
    with (
        zipfile.ZipFile(io.BytesIO(artifact_payload), mode="r") as source,
        zipfile.ZipFile(output, mode="w", strict_timestamps=False) as destination,
    ):
        destination.comment = source.comment
        found = 0
        for info in source.infolist():
            data = source.read(info)
            if normalized_by_raw[info.filename] == location.inner_html_entry:
                data = _modify_html(data, request, logo_limits)
                found += 1
            _write_entry(destination, info, data)
    if found != 1:
        raise ExportError(
            f"Expected one inner HTML {location.inner_html_entry!r}; found {found}"
        )
    return output.getvalue()


def _modify_html(payload: bytes, request: EditRequest, logo_limits: LogoLimits | None) -> bytes:
    document = decode_html(payload)
    updates: dict[str, str] = {}
    if request.application_name.apply:
        updates[APPLICATION_NAME] = request.application_name.value
    if request.ios_link.apply:
        updates[IOS_LINK] = request.ios_link.value
    if request.android_link.apply:
        updates[ANDROID_LINK] = request.android_link.value
    edited = edit_luna_config(document.text, updates)
    if request.logo.apply:
        if request.logo.image_bytes is None:
            raise ExportError("Validated logo payload disappeared before export")
        edited = edit_preloader_logo(
            edited,
            request.logo.image_bytes,
            declared_mime=request.logo.declared_mime,
            limits=logo_limits,
        )
    return encode_html(DecodedHtml(edited, document.has_utf8_bom))


def _write_entry(destination: zipfile.ZipFile, source_info: zipfile.ZipInfo, data: bytes) -> None:
    cloned = zipfile.ZipInfo(source_info.filename, source_info.date_time)
    cloned.compress_type = source_info.compress_type
    cloned.comment = source_info.comment
    cloned.extra = source_info.extra
    cloned.internal_attr = source_info.internal_attr
    cloned.external_attr = source_info.external_attr
    cloned.create_system = source_info.create_system
    cloned.create_version = source_info.create_version
    cloned.extract_version = source_info.extract_version
    cloned.flag_bits = source_info.flag_bits & ~0x1
    destination.writestr(cloned, data)


def _verify_candidate(
    source_path: Path,
    candidate_path: Path,
    original: BundleScanResult,
    candidate: BundleScanResult,
    request: EditRequest,
) -> None:
    original_by_network = {item.network: item for item in original.network_results}
    candidate_by_network = {item.network: item for item in candidate.network_results}
    if set(original_by_network) != set(candidate_by_network):
        raise VerificationError("Output network set differs from input")

    expected_logo_hash = None
    if request.logo.apply and request.logo.image_bytes is not None:
        expected_logo_hash = hashlib.sha256(request.logo.image_bytes).hexdigest()
    for network, before in original_by_network.items():
        after = candidate_by_network[network]
        if before.location != after.location:
            raise VerificationError(f"Artifact location changed for {network.value}")
        if network in request.selected_networks:
            if (
                after.status is not ScanStatus.READY
                or before.metadata is None
                or after.metadata is None
            ):
                raise VerificationError(f"Updated network did not verify: {network.value}")
            expected_name = (
                request.application_name.value
                if request.application_name.apply
                else before.metadata.application_name
            )
            expected_ios = (
                request.ios_link.value
                if request.ios_link.apply
                else before.metadata.ios_link
            )
            expected_android = (
                request.android_link.value
                if request.android_link.apply
                else before.metadata.android_link
            )
            if (
                after.metadata.application_name != expected_name
                or after.metadata.ios_link != expected_ios
                or after.metadata.android_link != expected_android
            ):
                raise VerificationError(f"Metadata mismatch after export: {network.value}")
            expected_hash = expected_logo_hash or before.metadata.logo.sha256
            if after.metadata.logo.sha256 != expected_hash:
                raise VerificationError(f"Logo mismatch after export: {network.value}")
        elif before.metadata != after.metadata or before.status != after.status:
            raise VerificationError(f"Unselected network changed logically: {network.value}")

    source_snapshots, source_comments = _logical_snapshots(source_path)
    output_snapshots, output_comments = _logical_snapshots(candidate_path)
    if source_comments != output_comments or set(source_snapshots) != set(output_snapshots):
        raise VerificationError("ZIP structure or archive comment changed")
    allowed_content_changes = _allowed_snapshot_changes(original, request.selected_networks)
    for key, before_snapshot in source_snapshots.items():
        after_snapshot = output_snapshots[key]
        if not _metadata_equivalent(before_snapshot, after_snapshot):
            raise VerificationError(f"ZIP metadata changed for {key}")
        if (
            key not in allowed_content_changes
            and before_snapshot.sha256 != after_snapshot.sha256
        ):
            raise VerificationError(f"Unmodified entry content changed: {key}")


def _allowed_snapshot_changes(
    scan_result: BundleScanResult,
    selected: frozenset[NetworkId],
) -> set[str]:
    allowed: set[str] = set()
    for result in scan_result.network_results:
        if result.network not in selected or result.location is None:
            continue
        allowed.add(f"outer:{result.location.outer_entry}")
        if result.location.inner_html_entry is not None:
            allowed.add(
                f"inner:{result.location.outer_entry}!/{result.location.inner_html_entry}"
            )
    return allowed


def _metadata_equivalent(
    before: _LogicalSnapshot,
    after: _LogicalSnapshot,
) -> bool:
    """Allow zipfile's unavoidable default mode for Windows entries with zero attributes."""
    normalized_after = after
    python_default_file_mode = 0o600 << 16
    if (
        before.create_system == 0
        and before.external_attr == 0
        and after.external_attr == python_default_file_mode
    ):
        normalized_after = replace(after, external_attr=0)
    return replace(before, sha256=after.sha256) == normalized_after


def _logical_snapshots(
    path: Path,
) -> tuple[dict[str, _LogicalSnapshot], dict[str, bytes]]:
    snapshots: dict[str, _LogicalSnapshot] = {}
    comments: dict[str, bytes] = {}
    with zipfile.ZipFile(path, mode="r") as outer:
        comments["outer"] = outer.comment
        for info in outer.infolist():
            normalized = normalize_entry_name(info.filename)
            payload = outer.read(info)
            snapshots[f"outer:{normalized}"] = _snapshot(info, payload)
            if not info.is_dir() and normalized.casefold().endswith(".zip"):
                with zipfile.ZipFile(io.BytesIO(payload), mode="r") as inner:
                    comments[f"inner:{normalized}"] = inner.comment
                    for inner_info in inner.infolist():
                        inner_name = normalize_entry_name(inner_info.filename)
                        snapshots[f"inner:{normalized}!/{inner_name}"] = _snapshot(
                            inner_info,
                            inner.read(inner_info),
                        )
    return snapshots, comments


def _snapshot(info: zipfile.ZipInfo, payload: bytes) -> _LogicalSnapshot:
    return _LogicalSnapshot(
        sha256=hashlib.sha256(payload).hexdigest(),
        date_time=info.date_time,
        compress_type=info.compress_type,
        external_attr=info.external_attr,
        internal_attr=info.internal_attr,
        create_system=info.create_system,
        comment=info.comment,
        extra=info.extra,
    )


def _verify_input_fingerprint(path: Path, scan_result: BundleScanResult) -> None:
    try:
        stat = path.stat()
    except OSError as error:
        raise ExportError(f"Cannot stat scanned input ZIP: {error}") from error
    if stat.st_size != scan_result.input_size or stat.st_mtime_ns != scan_result.input_mtime_ns:
        raise ExportError("Input ZIP changed after scan")
    if _sha256_file(path) != scan_result.input_sha256:
        raise ExportError("Input ZIP fingerprint changed after scan")


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    try:
        with path.open("rb") as source:
            while chunk := source.read(1024 * 1024):
                digest.update(chunk)
    except OSError as error:
        raise ExportError(f"Cannot hash file {path}: {error}") from error
    return digest.hexdigest()


def _raise_if_cancelled(is_cancelled: CancellationCheck | None) -> None:
    if is_cancelled is not None and is_cancelled():
        raise ExportCancelledError("Export was cancelled before commit")
