from __future__ import annotations

import io
import re
import shutil
import stat
import zipfile
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from types import TracebackType
from typing import BinaryIO

from change_link_tool.domain.errors import (
    ArchiveError,
    ArchiveIntegrityError,
    ArchiveLimitError,
    ArchivePathError,
    ExtractionError,
)
from change_link_tool.domain.models import ArchiveEntry, ArchiveInventory

ArchiveSource = Path | bytes

_DRIVE_PREFIX = re.compile(r"^[A-Za-z]:")
_WINDOWS_INVALID_CHARS = frozenset(':*?"<>|')
_WINDOWS_RESERVED_NAMES = {
    "CON",
    "PRN",
    "AUX",
    "NUL",
    *(f"COM{number}" for number in range(1, 10)),
    *(f"LPT{number}" for number in range(1, 10)),
}


@dataclass(frozen=True, slots=True)
class ZipSafetyLimits:
    max_entries_per_archive: int = 10_000
    max_entry_uncompressed_bytes: int = 256 * 1024 * 1024
    max_total_expanded_bytes: int = 1024 * 1024 * 1024
    max_compression_ratio: float = 200.0
    max_nesting_depth: int = 1
    max_nested_archive_bytes: int = 256 * 1024 * 1024

    def __post_init__(self) -> None:
        integer_limits = (
            self.max_entries_per_archive,
            self.max_entry_uncompressed_bytes,
            self.max_total_expanded_bytes,
            self.max_nesting_depth,
            self.max_nested_archive_bytes,
        )
        if any(value < 0 for value in integer_limits):
            raise ValueError("ZIP safety limits cannot be negative")
        if self.max_compression_ratio <= 0:
            raise ValueError("Compression ratio limit must be positive")


@dataclass(slots=True)
class _InspectionBudget:
    expanded_bytes: int = 0


class _ZipHandle:
    """Small typed context manager for path- and bytes-backed ZipFile instances."""

    def __init__(self, source: ArchiveSource) -> None:
        self._buffer: io.BytesIO | None = io.BytesIO(source) if isinstance(source, bytes) else None
        zip_source: Path | BinaryIO
        if self._buffer is not None:
            zip_source = self._buffer
        else:
            assert isinstance(source, Path)
            zip_source = source
        self.archive = zipfile.ZipFile(zip_source, mode="r")

    def __enter__(self) -> zipfile.ZipFile:
        return self.archive

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        self.archive.close()
        if self._buffer is not None:
            self._buffer.close()


def inspect_archive(
    source: ArchiveSource,
    limits: ZipSafetyLimits | None = None,
    *,
    verify_crc: bool = True,
    inspect_nested: bool = True,
) -> ArchiveInventory:
    """Validate ZIP structure and recursively inventory ZIP entries within configured limits."""
    active_limits = limits or ZipSafetyLimits()
    if isinstance(source, Path) and not source.is_file():
        raise ArchiveError(f"ZIP input does not exist or is not a file: {source}")
    try:
        return _inspect_archive(
            source,
            limits=active_limits,
            budget=_InspectionBudget(),
            depth=0,
            verify_crc=verify_crc,
            inspect_nested=inspect_nested,
            label=str(source) if isinstance(source, Path) else "<bytes>",
        )
    except (zipfile.BadZipFile, OSError, RuntimeError) as error:
        if isinstance(error, ArchiveError):
            raise
        raise ArchiveIntegrityError(f"Cannot read ZIP archive: {error}") from error


def _inspect_archive(
    source: ArchiveSource,
    *,
    limits: ZipSafetyLimits,
    budget: _InspectionBudget,
    depth: int,
    verify_crc: bool,
    inspect_nested: bool,
    label: str,
) -> ArchiveInventory:
    try:
        handle = _ZipHandle(source)
    except (zipfile.BadZipFile, OSError) as error:
        raise ArchiveIntegrityError(f"Cannot open ZIP {label}: {error}") from error

    with handle as archive:
        infos = archive.infolist()
        if len(infos) > limits.max_entries_per_archive:
            raise ArchiveLimitError(
                f"ZIP {label} has {len(infos)} entries; limit is "
                f"{limits.max_entries_per_archive}"
            )

        entries: list[ArchiveEntry] = []
        seen_names: dict[str, str] = {}
        for info in infos:
            normalized = normalize_entry_name(info.filename)
            folded = normalized.casefold()
            previous = seen_names.get(folded)
            if previous is not None:
                raise ArchivePathError(
                    f"ZIP {label} contains ambiguous duplicate paths: "
                    f"{previous!r} and {info.filename!r}"
                )
            seen_names[folded] = info.filename
            _validate_entry_metadata(info, normalized, limits, budget, label)
            entries.append(
                ArchiveEntry(
                    raw_name=info.filename,
                    normalized_name=normalized,
                    compressed_size=info.compress_size,
                    uncompressed_size=info.file_size,
                    crc=info.CRC,
                    is_directory=info.is_dir(),
                )
            )

        if verify_crc:
            try:
                bad_entry = archive.testzip()
            except (zipfile.BadZipFile, RuntimeError, OSError) as error:
                raise ArchiveIntegrityError(
                    f"CRC validation failed for ZIP {label}: {error}"
                ) from error
            if bad_entry is not None:
                raise ArchiveIntegrityError(
                    f"CRC validation failed for entry {bad_entry!r} in ZIP {label}"
                )

        nested: dict[str, ArchiveInventory] = {}
        if inspect_nested:
            for info, entry in zip(infos, entries, strict=True):
                if entry.is_directory or not entry.normalized_name.casefold().endswith(".zip"):
                    continue
                if depth >= limits.max_nesting_depth:
                    raise ArchiveLimitError(
                        f"Nested ZIP {entry.normalized_name!r} exceeds depth limit "
                        f"{limits.max_nesting_depth}"
                    )
                if info.file_size > limits.max_nested_archive_bytes:
                    raise ArchiveLimitError(
                        f"Nested ZIP {entry.normalized_name!r} is {info.file_size} bytes; limit is "
                        f"{limits.max_nested_archive_bytes}"
                    )
                try:
                    nested_bytes = archive.read(info)
                except (zipfile.BadZipFile, RuntimeError, OSError) as error:
                    raise ArchiveIntegrityError(
                        f"Cannot read nested ZIP {entry.normalized_name!r}: {error}"
                    ) from error
                nested[entry.normalized_name] = _inspect_archive(
                    nested_bytes,
                    limits=limits,
                    budget=budget,
                    depth=depth + 1,
                    verify_crc=verify_crc,
                    inspect_nested=True,
                    label=f"{label}!/{entry.normalized_name}",
                )

        return ArchiveInventory(entries=tuple(entries), nested_archives=nested)


def normalize_entry_name(raw_name: str) -> str:
    """Return a safe POSIX path or reject names ambiguous on Windows."""
    if not raw_name or "\x00" in raw_name:
        raise ArchivePathError("ZIP entry name is empty or contains NUL")
    candidate = raw_name.replace("\\", "/")
    if candidate.startswith("/") or _DRIVE_PREFIX.match(candidate):
        raise ArchivePathError(f"ZIP entry uses an absolute path: {raw_name!r}")

    is_directory = candidate.endswith("/")
    body = candidate[:-1] if is_directory else candidate
    parts = body.split("/")
    if not body or any(part in {"", ".", ".."} for part in parts):
        raise ArchivePathError(f"ZIP entry path is unsafe or ambiguous: {raw_name!r}")
    for part in parts:
        _validate_windows_segment(part, raw_name)

    normalized = PurePosixPath(*parts).as_posix()
    return f"{normalized}/" if is_directory else normalized


def _validate_windows_segment(segment: str, raw_name: str) -> None:
    if segment.endswith((" ", ".")):
        raise ArchivePathError(f"ZIP entry is ambiguous on Windows: {raw_name!r}")
    if any(character in _WINDOWS_INVALID_CHARS or ord(character) < 32 for character in segment):
        raise ArchivePathError(f"ZIP entry contains Windows-invalid characters: {raw_name!r}")
    base_name = segment.split(".", maxsplit=1)[0].upper()
    if base_name in _WINDOWS_RESERVED_NAMES:
        raise ArchivePathError(f"ZIP entry uses a reserved Windows name: {raw_name!r}")


def _validate_entry_metadata(
    info: zipfile.ZipInfo,
    normalized: str,
    limits: ZipSafetyLimits,
    budget: _InspectionBudget,
    label: str,
) -> None:
    if info.flag_bits & 0x1:
        raise ArchiveError(f"Encrypted ZIP entry is not supported: {normalized!r} in {label}")
    unix_mode = info.external_attr >> 16
    if stat.S_ISLNK(unix_mode):
        raise ArchivePathError(f"Symbolic link entry is not allowed: {normalized!r} in {label}")
    if info.file_size > limits.max_entry_uncompressed_bytes:
        raise ArchiveLimitError(
            f"Entry {normalized!r} is {info.file_size} bytes; per-entry limit is "
            f"{limits.max_entry_uncompressed_bytes}"
        )
    if not info.is_dir() and info.file_size:
        if info.compress_size == 0:
            raise ArchiveLimitError(
                f"Entry {normalized!r} has an invalid infinite compression ratio"
            )
        ratio = info.file_size / info.compress_size
        if ratio > limits.max_compression_ratio:
            raise ArchiveLimitError(
                f"Entry {normalized!r} compression ratio {ratio:.1f}:1 exceeds "
                f"{limits.max_compression_ratio:.1f}:1"
            )
    budget.expanded_bytes += info.file_size
    if budget.expanded_bytes > limits.max_total_expanded_bytes:
        raise ArchiveLimitError(
            f"Expanded data across ZIP tree exceeds {limits.max_total_expanded_bytes} bytes"
        )


def safe_extract_archive(
    source: ArchiveSource,
    destination: Path,
    limits: ZipSafetyLimits | None = None,
    *,
    verify_crc: bool = True,
) -> ArchiveInventory:
    """Validate first, then extract one archive level into a new or empty directory."""
    inventory = inspect_archive(source, limits=limits, verify_crc=verify_crc)
    if destination.exists():
        if not destination.is_dir():
            raise ExtractionError(f"Extraction destination is not a directory: {destination}")
        if any(destination.iterdir()):
            raise ExtractionError(f"Extraction destination must be empty: {destination}")
    destination.mkdir(parents=True, exist_ok=True)
    root = destination.resolve()

    try:
        with _ZipHandle(source) as archive:
            for info, entry in zip(archive.infolist(), inventory.entries, strict=True):
                relative_parts = entry.normalized_name.rstrip("/").split("/")
                target = destination.joinpath(*relative_parts)
                resolved_target = target.resolve(strict=False)
                if not resolved_target.is_relative_to(root):
                    raise ExtractionError(
                        f"Entry escaped extraction root after validation: {entry.raw_name!r}"
                    )
                if entry.is_directory:
                    target.mkdir(parents=True, exist_ok=True)
                    continue
                target.parent.mkdir(parents=True, exist_ok=True)
                with archive.open(info, mode="r") as source_file, target.open("xb") as output_file:
                    shutil.copyfileobj(source_file, output_file, length=1024 * 1024)
    except (OSError, zipfile.BadZipFile, RuntimeError) as error:
        if isinstance(error, ArchiveError):
            raise
        raise ExtractionError(f"Cannot safely extract archive: {error}") from error

    return inventory
