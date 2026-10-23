from __future__ import annotations

import hashlib
import time
import zipfile
from pathlib import Path

import pytest

import change_link_tool.application.export_bundle as export_module
from change_link_tool.application.export_bundle import export_bundle
from change_link_tool.application.scan_metadata import scan_bundle_metadata
from change_link_tool.domain.enums import NetworkId, ScanStatus
from change_link_tool.domain.errors import (
    EditValidationError,
    ExportCancelledError,
    ExportError,
    VerificationError,
)
from change_link_tool.domain.models import (
    EditRequest,
    LogoFieldEdit,
    StringFieldEdit,
)
from tests.helpers import make_all_network_bundle, make_luna_html, make_png


def _input_bundle(tmp_path: Path, payload: bytes | None = None) -> Path:
    path = tmp_path / "input.zip"
    path.write_bytes(payload if payload is not None else make_all_network_bundle())
    return path


def _request(*networks: NetworkId, with_logo: bool = True) -> EditRequest:
    return EditRequest(
        selected_networks=frozenset(networks),
        application_name=StringFieldEdit(True, "Changed Game"),
        ios_link=StringFieldEdit(True, "https://apps.apple.com/app/id999"),
        android_link=StringFieldEdit(
            True,
            "https://play.google.com/store/apps/details?id=com.changed.game",
        ),
        logo=LogoFieldEdit(True, make_png(3, 2), "image/png")
        if with_logo
        else LogoFieldEdit(),
    )


def test_exports_direct_and_nested_networks_then_verifies_output(tmp_path: Path) -> None:
    source = _input_bundle(tmp_path)
    source_hash = hashlib.sha256(source.read_bytes()).hexdigest()
    scan = scan_bundle_metadata(source)
    output = tmp_path / "changed.zip"
    selected = (NetworkId.FACEBOOK, NetworkId.TIKTOK, NetworkId.VUNGLE)

    result = export_bundle(scan, _request(*selected), output)
    output_scan = scan_bundle_metadata(output)
    by_network = {item.network: item for item in output_scan.network_results}

    assert output.exists()
    assert result.output_sha256 == hashlib.sha256(output.read_bytes()).hexdigest()
    assert {item.network for item in result.network_results} == set(selected)
    assert hashlib.sha256(source.read_bytes()).hexdigest() == source_hash
    for network in selected:
        metadata = by_network[network].metadata
        assert metadata is not None
        assert metadata.application_name == "Changed Game"
        assert metadata.ios_link.endswith("id999")
        assert (metadata.logo.width, metadata.logo.height) == (3, 2)
    untouched = by_network[NetworkId.APP_LOVIN].metadata
    assert untouched is not None and untouched.application_name == "Fixture Game"

    with zipfile.ZipFile(output) as outer:
        vungle_payload = outer.read("Vungle/fixture.zip")
    from io import BytesIO

    with zipfile.ZipFile(BytesIO(vungle_payload)) as vungle:
        assert vungle.read("assets/image.png") == b"runtime-media"


def test_preserves_utf8_bom_on_modified_html(tmp_path: Path) -> None:
    source = _input_bundle(
        tmp_path,
        make_all_network_bundle({"Facebook": make_luna_html(utf8_bom=True)}),
    )
    scan = scan_bundle_metadata(source)
    output = tmp_path / "changed.zip"

    export_bundle(scan, _request(NetworkId.FACEBOOK, with_logo=False), output)

    with zipfile.ZipFile(output) as archive:
        assert archive.read("Facebook/fixture.html").startswith(b"\xef\xbb\xbf")


@pytest.mark.parametrize(  # type: ignore[misc]
    ("edit_request", "message"),
    [
        (EditRequest(frozenset()), "network"),
        (EditRequest(frozenset({NetworkId.FACEBOOK})), "field"),
        (
            EditRequest(
                frozenset({NetworkId.FACEBOOK}),
                application_name=StringFieldEdit(True, "  "),
            ),
            "name",
        ),
        (
            EditRequest(
                frozenset({NetworkId.FACEBOOK}),
                ios_link=StringFieldEdit(True, "http://apps.apple.com/app/id1"),
            ),
            "HTTPS",
        ),
        (
            EditRequest(
                frozenset({NetworkId.FACEBOOK}),
                android_link=StringFieldEdit(True, "https://evil.example/app"),
            ),
            "play.google.com",
        ),
        (
            EditRequest(
                frozenset({NetworkId.FACEBOOK}),
                logo=LogoFieldEdit(True, None),
            ),
            "no image",
        ),
    ],
)
def test_rejects_invalid_edit_requests(
    tmp_path: Path,
    edit_request: EditRequest,
    message: str,
) -> None:
    source = _input_bundle(tmp_path)
    scan = scan_bundle_metadata(source)

    with pytest.raises(EditValidationError, match=message):
        export_bundle(scan, edit_request, tmp_path / "output.zip")


def test_refuses_input_overwrite_and_existing_output(tmp_path: Path) -> None:
    source = _input_bundle(tmp_path)
    scan = scan_bundle_metadata(source)
    request = _request(NetworkId.FACEBOOK, with_logo=False)

    with pytest.raises(EditValidationError, match="overwrite"):
        export_bundle(scan, request, source)
    existing = tmp_path / "existing.zip"
    existing.write_bytes(b"keep")
    with pytest.raises(EditValidationError, match="exists"):
        export_bundle(scan, request, existing)
    assert existing.read_bytes() == b"keep"


def test_rejects_network_that_was_not_ready(tmp_path: Path) -> None:
    source = _input_bundle(
        tmp_path,
        make_all_network_bundle({"Facebook": make_luna_html(include_android_link=False)}),
    )
    scan = scan_bundle_metadata(source)
    facebook = next(
        item for item in scan.network_results if item.network is NetworkId.FACEBOOK
    )
    assert facebook.status is ScanStatus.ERROR

    with pytest.raises(EditValidationError, match="not ready"):
        export_bundle(scan, _request(NetworkId.FACEBOOK), tmp_path / "output.zip")


def test_changed_input_fingerprint_blocks_export(tmp_path: Path) -> None:
    source = _input_bundle(tmp_path)
    scan = scan_bundle_metadata(source)
    time.sleep(0.01)
    source.write_bytes(make_all_network_bundle({"Facebook": make_luna_html("Changed Source")}))
    output = tmp_path / "output.zip"

    with pytest.raises(ExportError, match="changed"):
        export_bundle(scan, _request(NetworkId.FACEBOOK), output)
    assert not output.exists()


def test_verification_failure_rolls_back_without_output(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    source = _input_bundle(tmp_path)
    scan = scan_bundle_metadata(source)
    output = tmp_path / "output.zip"

    def fail_verification(*args: object, **kwargs: object) -> None:
        del args, kwargs
        raise VerificationError("forced verification failure")

    monkeypatch.setattr(export_module, "_verify_candidate", fail_verification)
    with pytest.raises(VerificationError, match="forced"):
        export_bundle(scan, _request(NetworkId.FACEBOOK), output)
    assert not output.exists()


def test_cancel_between_selected_networks_rolls_back(tmp_path: Path) -> None:
    source = _input_bundle(tmp_path)
    scan = scan_bundle_metadata(source)
    output = tmp_path / "output.zip"
    cancelled = False

    def progress(current: int, total: int, network: NetworkId) -> None:
        nonlocal cancelled
        del total, network
        if current == 1:
            cancelled = True

    with pytest.raises(ExportCancelledError):
        export_bundle(
            scan,
            _request(NetworkId.FACEBOOK, NetworkId.TIKTOK),
            output,
            progress=progress,
            is_cancelled=lambda: cancelled,
        )
    assert not output.exists()
