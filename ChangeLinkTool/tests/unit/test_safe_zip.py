from __future__ import annotations

import stat
import zipfile
from pathlib import Path

import pytest

from change_link_tool.domain.errors import (
    ArchiveIntegrityError,
    ArchiveLimitError,
    ArchivePathError,
    ExtractionError,
    InputError,
)
from change_link_tool.infrastructure.safe_zip import (
    ZipSafetyLimits,
    inspect_archive,
    normalize_entry_name,
    safe_extract_archive,
)
from tests.helpers import make_zip


def test_inspects_direct_and_nested_entries() -> None:
    inner = make_zip({"index.html": b"<html></html>", "config.json": b"{}"})
    outer = make_zip({"Facebook/game.html": b"<html></html>", "Tiktok/game.zip": inner})

    inventory = inspect_archive(outer)

    assert [entry.normalized_name for entry in inventory.entries] == [
        "Facebook/game.html",
        "Tiktok/game.zip",
    ]
    inner_names = [
        entry.normalized_name
        for entry in inventory.nested_archives["Tiktok/game.zip"].entries
    ]
    assert inner_names == [
        "index.html",
        "config.json",
    ]


@pytest.mark.parametrize(  # type: ignore[misc]
    "name",
    [
        "../escape.txt",
        "folder/../../escape.txt",
        "/absolute.txt",
        "C:/drive.txt",
        "folder\\..\\escape.txt",
        "folder//ambiguous.txt",
        "./relative.txt",
        "folder/trailing. ",
        "CON/file.txt",
        "folder/bad:name.txt",
        "folder/control\x01.txt",
        "nul\x00name.txt",
    ],
)
def test_rejects_unsafe_or_windows_ambiguous_names(name: str) -> None:
    with pytest.raises(ArchivePathError):
        normalize_entry_name(name)


def test_normalizes_backslashes_without_allowing_traversal() -> None:
    assert normalize_entry_name("Facebook\\game.html") == "Facebook/game.html"


def test_rejects_case_insensitive_duplicate_paths() -> None:
    archive = make_zip({"Facebook/Game.html": b"a", "facebook/game.HTML": b"b"})

    with pytest.raises(ArchivePathError, match="duplicate"):
        inspect_archive(archive)


def test_rejects_symbolic_link_entry() -> None:
    import io

    buffer = io.BytesIO()
    info = zipfile.ZipInfo("link")
    info.create_system = 3
    info.external_attr = (stat.S_IFLNK | 0o777) << 16
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr(info, "target")

    with pytest.raises(ArchivePathError, match="Symbolic link"):
        inspect_archive(buffer.getvalue())


def test_rejects_too_many_entries() -> None:
    archive = make_zip({"a.txt": b"a", "b.txt": b"b"})
    limits = ZipSafetyLimits(max_entries_per_archive=1)

    with pytest.raises(ArchiveLimitError, match="entries"):
        inspect_archive(archive, limits)


def test_rejects_entry_size_limit() -> None:
    archive = make_zip({"large.bin": b"12345"})
    limits = ZipSafetyLimits(max_entry_uncompressed_bytes=4)

    with pytest.raises(ArchiveLimitError, match="per-entry"):
        inspect_archive(archive, limits)


def test_rejects_total_expanded_budget_across_nested_archives() -> None:
    inner = make_zip({"data.bin": b"12345678"}, compression=zipfile.ZIP_STORED)
    outer = make_zip({"nested.zip": inner}, compression=zipfile.ZIP_STORED)
    limits = ZipSafetyLimits(max_total_expanded_bytes=len(inner) + 7)

    with pytest.raises(ArchiveLimitError, match="Expanded data"):
        inspect_archive(outer, limits)


def test_rejects_excessive_compression_ratio() -> None:
    archive = make_zip({"repeat.txt": b"x" * 20_000})
    limits = ZipSafetyLimits(max_compression_ratio=2.0)

    with pytest.raises(ArchiveLimitError, match="compression ratio"):
        inspect_archive(archive, limits)


def test_rejects_nesting_beyond_one_inner_zip() -> None:
    deepest = make_zip({"index.html": b"ok"})
    inner = make_zip({"deeper.zip": deepest})
    outer = make_zip({"network/build.zip": inner})

    with pytest.raises(ArchiveLimitError, match="depth"):
        inspect_archive(outer)


def test_can_skip_nested_inspection_for_inventory_only() -> None:
    deepest = make_zip({"index.html": b"ok"})
    inner = make_zip({"deeper.zip": deepest})
    outer = make_zip({"network/build.zip": inner})

    inventory = inspect_archive(outer, inspect_nested=False)

    assert inventory.nested_archives == {}


def test_detects_crc_corruption() -> None:
    payload = b"unique-uncompressed-payload"
    archive = bytearray(make_zip({"file.bin": payload}, compression=zipfile.ZIP_STORED))
    payload_offset = archive.find(payload)
    assert payload_offset >= 0
    archive[payload_offset] ^= 0x01

    with pytest.raises(ArchiveIntegrityError, match="CRC"):
        inspect_archive(bytes(archive))


def test_extracts_validated_archive(tmp_path: Path) -> None:
    archive = make_zip({"Facebook/game.html": b"fixture", "empty/": b""})
    destination = tmp_path / "output"

    inventory = safe_extract_archive(archive, destination)

    assert len(inventory.entries) == 2
    assert (destination / "Facebook" / "game.html").read_bytes() == b"fixture"
    assert (destination / "empty").is_dir()


def test_refuses_non_empty_extraction_destination(tmp_path: Path) -> None:
    archive = make_zip({"file.txt": b"fixture"})
    destination = tmp_path / "output"
    destination.mkdir()
    (destination / "existing.txt").write_text("keep", encoding="utf-8")

    with pytest.raises(ExtractionError, match="must be empty"):
        safe_extract_archive(archive, destination)


def test_refuses_file_as_extraction_destination(tmp_path: Path) -> None:
    archive = make_zip({"file.txt": b"fixture"})
    destination = tmp_path / "not-a-directory"
    destination.write_text("keep", encoding="utf-8")

    with pytest.raises(ExtractionError, match="not a directory"):
        safe_extract_archive(archive, destination)


def test_rejects_missing_path_source(tmp_path: Path) -> None:
    with pytest.raises(InputError, match="does not exist"):
        inspect_archive(tmp_path / "missing.zip")
