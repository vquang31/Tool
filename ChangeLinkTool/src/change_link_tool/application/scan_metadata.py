from __future__ import annotations

import hashlib
import io
import os
import zipfile
from collections.abc import Callable, Collection, Iterable
from pathlib import Path

from change_link_tool.application.scan_bundle import build_bundle_inventory
from change_link_tool.domain.enums import AggregateStatus, NetworkId, ScanStatus
from change_link_tool.domain.errors import (
    ChangeLinkToolError,
    InputError,
    ScanCancelledError,
)
from change_link_tool.domain.models import (
    AggregatedValue,
    ArchiveInventory,
    ArtifactLocation,
    BundleInventory,
    BundleScanResult,
    NetworkScanResult,
    ParsedMetadata,
)
from change_link_tool.infrastructure.html_codec import decode_html
from change_link_tool.infrastructure.luna_config_editor import (
    ANDROID_LINK,
    APPLICATION_NAME,
    IOS_LINK,
    parse_luna_config,
)
from change_link_tool.infrastructure.network_adapters import ADAPTERS
from change_link_tool.infrastructure.preloader_logo_editor import LogoLimits, parse_preloader_logo
from change_link_tool.infrastructure.safe_zip import ZipSafetyLimits

LOGO_SHA256 = "logoSha256"
ProgressCallback = Callable[[int, int, NetworkId], None]
CancellationCheck = Callable[[], bool]


def scan_bundle_metadata(
    path: Path,
    *,
    zip_limits: ZipSafetyLimits | None = None,
    logo_limits: LogoLimits | None = None,
    verify_crc: bool = True,
    progress: ProgressCallback | None = None,
    is_cancelled: CancellationCheck | None = None,
) -> BundleScanResult:
    """Validate and parse every network independently without retaining HTML/base64 text."""
    _raise_if_cancelled(is_cancelled)
    initial_stat = _stat_input(path)
    fingerprint = _sha256_file(path, is_cancelled)
    inventory = build_bundle_inventory(path, limits=zip_limits, verify_crc=verify_crc)
    current_stat = _stat_input(path)
    _ensure_input_unchanged(initial_stat, current_stat)

    results: list[NetworkScanResult] = []
    logo_payloads: dict[str, bytes] = {}
    networks = inventory.networks
    with zipfile.ZipFile(path, mode="r") as outer:
        for index, network in enumerate(networks, start=1):
            _raise_if_cancelled(is_cancelled)
            result, logo_payload = _scan_network(outer, inventory, network, logo_limits)
            results.append(result)
            if result.metadata is not None and logo_payload is not None:
                logo_hash = result.metadata.logo.sha256
                logo_payloads.setdefault(logo_hash, logo_payload)
            if progress is not None:
                progress(index, len(networks), network)

    final_stat = _stat_input(path)
    _ensure_input_unchanged(initial_stat, final_stat)

    result_tuple = tuple(results)
    warnings = tuple(
        f"Unknown top-level entry preserved: {entry}"
        for entry in inventory.unknown_top_level_entries
    )
    return BundleScanResult(
        input_path=str(path.resolve()),
        input_size=final_stat.st_size,
        input_mtime_ns=final_stat.st_mtime_ns,
        input_sha256=fingerprint,
        bundle_inventory=inventory,
        network_results=result_tuple,
        aggregated_fields=aggregate_metadata(result_tuple),
        logo_payloads=logo_payloads,
        warnings=warnings,
    )


def _scan_network(
    outer: zipfile.ZipFile,
    inventory: BundleInventory,
    network: NetworkId,
    logo_limits: LogoLimits | None,
) -> tuple[NetworkScanResult, bytes | None]:
    adapter = ADAPTERS.get(network)
    if adapter is None:
        return (
            NetworkScanResult(
                network=network,
                status=ScanStatus.UNSUPPORTED,
                location=None,
                metadata=None,
                errors=(f"No adapter is registered for {network.value}",),
            ),
            None,
        )
    location: ArtifactLocation | None = None
    try:
        location = adapter.locate(inventory)
        payload = _read_html_payload(outer, inventory.archive, location)
        document = decode_html(payload)
        config = parse_luna_config(document.text)
        logo = parse_preloader_logo(document.text, logo_limits)
        return (
            NetworkScanResult(
                network=network,
                status=ScanStatus.READY,
                location=location,
                metadata=ParsedMetadata(
                    application_name=config.application_name,
                    ios_link=config.ios_link,
                    android_link=config.android_link,
                    logo=logo.metadata,
                ),
            ),
            logo.image_bytes,
        )
    except ChangeLinkToolError as error:
        return (
            NetworkScanResult(
                network=network,
                status=ScanStatus.ERROR,
                location=location,
                metadata=None,
                errors=(str(error),),
            ),
            None,
        )
    except (KeyError, OSError, RuntimeError, zipfile.BadZipFile) as error:
        return (
            NetworkScanResult(
                network=network,
                status=ScanStatus.ERROR,
                location=location,
                metadata=None,
                errors=(f"Cannot read {network.value} artifact: {error}",),
            ),
            None,
        )


def _read_html_payload(
    outer: zipfile.ZipFile,
    outer_inventory: ArchiveInventory,
    location: ArtifactLocation,
) -> bytes:
    outer_raw_name = _raw_entry_name(outer_inventory, location.outer_entry)
    artifact_payload = outer.read(outer_raw_name)
    if location.inner_html_entry is None:
        return artifact_payload

    nested_inventory = outer_inventory.nested_archives.get(location.outer_entry)
    if nested_inventory is None:
        raise InputError(f"Missing nested inventory for {location.outer_entry!r}")
    inner_raw_name = _raw_entry_name(nested_inventory, location.inner_html_entry)
    with zipfile.ZipFile(io.BytesIO(artifact_payload), mode="r") as inner:
        return inner.read(inner_raw_name)


def _raw_entry_name(inventory: ArchiveInventory, normalized_name: str) -> str:
    matches = [
        entry.raw_name
        for entry in inventory.entries
        if entry.normalized_name == normalized_name
    ]
    if len(matches) != 1:
        raise InputError(
            f"Expected one archive entry for normalized path {normalized_name!r}; "
            f"found {len(matches)}"
        )
    return matches[0]


def aggregate_metadata(
    results: Collection[NetworkScanResult],
    selected_networks: Collection[NetworkId] | None = None,
) -> dict[str, AggregatedValue]:
    """Aggregate only successful selected results; mixed is distinct from an empty value."""
    selected = set(selected_networks) if selected_networks is not None else None
    metadata = [
        result.metadata
        for result in results
        if result.metadata is not None
        and result.status in {ScanStatus.READY, ScanStatus.WARNING}
        and (selected is None or result.network in selected)
    ]
    return {
        APPLICATION_NAME: _aggregate_values(item.application_name for item in metadata),
        IOS_LINK: _aggregate_values(item.ios_link for item in metadata),
        ANDROID_LINK: _aggregate_values(item.android_link for item in metadata),
        LOGO_SHA256: _aggregate_values(item.logo.sha256 for item in metadata),
    }


def _aggregate_values(values: Iterable[str]) -> AggregatedValue:
    materialized = list(values)
    unique = set(materialized)
    if not materialized:
        return AggregatedValue(AggregateStatus.UNAVAILABLE, None, 0)
    if len(unique) == 1:
        return AggregatedValue(AggregateStatus.COMMON, materialized[0], len(materialized))
    return AggregatedValue(AggregateStatus.MIXED, None, len(materialized))


def _sha256_file(path: Path, is_cancelled: CancellationCheck | None) -> str:
    digest = hashlib.sha256()
    try:
        with path.open("rb") as source:
            while chunk := source.read(1024 * 1024):
                _raise_if_cancelled(is_cancelled)
                digest.update(chunk)
    except OSError as error:
        raise InputError(f"Cannot fingerprint input ZIP: {error}") from error
    return digest.hexdigest()


def _stat_input(path: Path) -> os.stat_result:
    try:
        return path.stat()
    except OSError as error:
        raise InputError(f"Cannot stat input ZIP: {error}") from error


def _ensure_input_unchanged(before: os.stat_result, after: os.stat_result) -> None:
    if before.st_size != after.st_size or before.st_mtime_ns != after.st_mtime_ns:
        raise InputError("Input ZIP changed while it was being scanned")


def _raise_if_cancelled(is_cancelled: CancellationCheck | None) -> None:
    if is_cancelled is not None and is_cancelled():
        raise ScanCancelledError("Bundle scan was cancelled")
