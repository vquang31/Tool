from __future__ import annotations

import hashlib
from collections.abc import Callable
from pathlib import Path

import pytest

from change_link_tool.application.batch_export import (
    discover_bundle_zips,
    export_batch,
)
from change_link_tool.application.scan_metadata import scan_bundle_metadata
from change_link_tool.domain.enums import NetworkId
from change_link_tool.domain.errors import BatchInputError
from change_link_tool.domain.models import BatchEditRequest, StringFieldEdit
from tests.helpers import make_all_network_bundle


def _valid_edits() -> BatchEditRequest:
    return BatchEditRequest(
        application_name=StringFieldEdit(True, "Batch Changed Game"),
        ios_link=StringFieldEdit(True, "https://apps.apple.com/app/id987654"),
        android_link=StringFieldEdit(
            True,
            "https://play.google.com/store/apps/details?id=com.batch.changed",
        ),
    )


def test_discovers_zip_files_recursively_with_stable_relative_order(tmp_path: Path) -> None:
    root = tmp_path / "input"
    (root / "Nested").mkdir(parents=True)
    (root / "b.ZIP").write_bytes(b"b")
    (root / "a.zip").write_bytes(b"a")
    (root / "Nested" / "c.zip").write_bytes(b"c")
    (root / "ignore.txt").write_text("ignore")

    recursive = discover_bundle_zips(root)
    direct = discover_bundle_zips(root, recursive=False)

    assert [path.relative_to(root).as_posix() for path in recursive] == [
        "a.zip",
        "b.ZIP",
        "Nested/c.zip",
    ]
    assert [path.name for path in direct] == ["a.zip", "b.ZIP"]


def test_batch_exports_every_bundle_and_preserves_relative_tree_and_inputs(
    tmp_path: Path,
) -> None:
    input_root = tmp_path / "campaigns"
    nested = input_root / "group-a"
    nested.mkdir(parents=True)
    first = input_root / "one.zip"
    second = nested / "two.zip"
    first.write_bytes(make_all_network_bundle())
    second.write_bytes(make_all_network_bundle())
    before = {
        path: hashlib.sha256(path.read_bytes()).hexdigest() for path in (first, second)
    }
    output_root = tmp_path / "campaigns_changed"
    progress: list[tuple[int, int, str, str]] = []

    result = export_batch(
        input_root,
        output_root,
        _valid_edits(),
        progress=lambda current, total, path, stage: progress.append(
            (current, total, path, stage)
        ),
    )

    assert result.discovered_count == 2
    assert result.succeeded_count == 2
    assert result.failed_count == 0
    assert not result.cancelled
    assert (output_root / "one.zip").exists()
    assert (output_root / "group-a" / "two.zip").exists()
    assert progress[-1][0:2] == (2, 2)
    for source, source_hash in before.items():
        assert hashlib.sha256(source.read_bytes()).hexdigest() == source_hash
    for output in (output_root / "one.zip", output_root / "group-a" / "two.zip"):
        scan = scan_bundle_metadata(output)
        assert all(
            item.metadata is not None
            and item.metadata.application_name == "Batch Changed Game"
            for item in scan.network_results
        )
        assert {item.network for item in scan.network_results} == set(NetworkId)


def test_batch_isolates_bad_bundle_and_continues(tmp_path: Path) -> None:
    input_root = tmp_path / "input"
    input_root.mkdir()
    (input_root / "bad.zip").write_bytes(b"not a zip")
    (input_root / "good.zip").write_bytes(make_all_network_bundle())
    output_root = tmp_path / "output"

    result = export_batch(input_root, output_root, _valid_edits())

    assert result.discovered_count == 2
    assert result.succeeded_count == 1
    assert result.failed_count == 1
    assert not (output_root / "bad.zip").exists()
    assert (output_root / "good.zip").exists()
    failed = next(item for item in result.bundles if not item.success)
    assert failed.output_path is None
    assert failed.message


def test_cancel_before_first_bundle_creates_no_outputs(tmp_path: Path) -> None:
    input_root = tmp_path / "input"
    input_root.mkdir()
    (input_root / "bundle.zip").write_bytes(make_all_network_bundle())
    output_root = tmp_path / "output"

    result = export_batch(
        input_root,
        output_root,
        _valid_edits(),
        is_cancelled=lambda: True,
    )

    assert result.cancelled
    assert result.bundles == ()
    assert list(output_root.iterdir()) == []


@pytest.mark.parametrize(  # type: ignore[misc]
    ("output_factory", "edits", "message"),
    [
        (lambda root: root, _valid_edits(), "overwrite"),
        (lambda root: root / "inside", _valid_edits(), "inside"),
        (lambda root: root.parent / "output", BatchEditRequest(), "field"),
        (
            lambda root: root.parent / "output",
            BatchEditRequest(ios_link=StringFieldEdit(True, "http://apps.apple.com/id1")),
            "HTTPS",
        ),
    ],
)
def test_rejects_unsafe_paths_and_invalid_edits_before_creating_output(
    tmp_path: Path,
    output_factory: Callable[[Path], Path],
    edits: BatchEditRequest,
    message: str,
) -> None:
    input_root = tmp_path / "input"
    input_root.mkdir()
    (input_root / "bundle.zip").write_bytes(make_all_network_bundle())
    output_path = output_factory(input_root)

    with pytest.raises(BatchInputError, match=message):
        export_batch(input_root, output_path, edits)

    if output_path != input_root and output_path != input_root / "inside":
        assert not output_path.exists()


def test_rejects_existing_output_and_empty_input(tmp_path: Path) -> None:
    input_root = tmp_path / "input"
    output_root = tmp_path / "output"
    input_root.mkdir()
    output_root.mkdir()
    with pytest.raises(BatchInputError, match="already exists"):
        export_batch(input_root, output_root, _valid_edits())

    output_root.rmdir()
    with pytest.raises(BatchInputError, match="no ZIP"):
        export_batch(input_root, output_root, _valid_edits())
    assert not output_root.exists()
