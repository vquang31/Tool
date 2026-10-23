from __future__ import annotations

import base64
import hashlib
import json
from pathlib import Path

import pytest

from change_link_tool.application.scan_metadata import (
    LOGO_SHA256,
    aggregate_metadata,
    scan_bundle_metadata,
)
from change_link_tool.domain.enums import AggregateStatus, NetworkId, ScanStatus
from change_link_tool.domain.errors import ScanCancelledError
from change_link_tool.infrastructure.luna_config_editor import APPLICATION_NAME
from tests.helpers import make_png, make_zip

DIRECT_NETWORKS = ("AppLovin", "Facebook", "IronSource", "Moloco", "Unity")


def _luna_html(
    application_name: str = "Fixture Game",
    *,
    logo: bytes | None = None,
    include_android_link: bool = True,
) -> bytes:
    logo_payload = base64.b64encode(logo if logo is not None else make_png()).decode("ascii")
    properties = [
        f'"applicationName":{json.dumps(application_name, ensure_ascii=False)}',
        '"iosLink":"https://apps.apple.com/app/id123"',
    ]
    if include_android_link:
        properties.append(
            '"androidLink":"https://play.google.com/store/apps/details?id=com.fixture"'
        )
    properties.append('"languages":["en","en"]')
    html = (
        "<!doctype html><html><head><script>window.$environment={"
        f"packageConfig:Object.assign({{{','.join(properties)}}},"
        "window.LUNA_PLAYGROUND_PACKAGE_CONFIG||{})}</script></head><body>"
        f'<img class="preloader__icon wrapper" id="asset/preloader/icon" '
        f'src="data:image/png;base64,{logo_payload}">'
        "</body></html>"
    )
    return html.encode("utf-8")


def _all_network_bundle(
    overrides: dict[str, bytes] | None = None,
    *,
    include_unknown: bool = False,
) -> bytes:
    html_by_network = {network: _luna_html() for network in DIRECT_NETWORKS}
    html_by_network.update(
        {
            "GoogleAds": _luna_html(),
            "Mintegral": _luna_html(),
            "Tiktok": _luna_html(),
            "Vungle": _luna_html(),
        }
    )
    html_by_network.update(overrides or {})
    entries = {
        **{
            f"{network}/fixture.html": html_by_network[network]
            for network in DIRECT_NETWORKS
        },
        "GoogleAds/fixture.zip": make_zip({"fixture.html": html_by_network["GoogleAds"]}),
        "Mintegral/fixture.zip": make_zip({"fixture.html": html_by_network["Mintegral"]}),
        "Tiktok/fixture.zip": make_zip(
            {
                "index.html": html_by_network["Tiktok"],
                "config.json": b'{"playable_orientation":0}',
            }
        ),
        "Vungle/fixture.zip": make_zip(
            {
                "index.html": html_by_network["Vungle"],
                "assets/image.png": b"runtime-media",
            }
        ),
    }
    if include_unknown:
        entries["FutureNetwork/preserve.bin"] = b"preserve"
    return make_zip(entries)


def _write_bundle(tmp_path: Path, payload: bytes) -> Path:
    path = tmp_path / "bundle.zip"
    path.write_bytes(payload)
    return path


def test_scans_all_networks_aggregates_common_values_and_deduplicates_logo(
    tmp_path: Path,
) -> None:
    path = _write_bundle(tmp_path, _all_network_bundle())
    progress: list[tuple[int, int, NetworkId]] = []

    result = scan_bundle_metadata(
        path,
        progress=lambda current, total, network: progress.append((current, total, network)),
    )

    assert len(result.network_results) == 9
    assert all(item.status is ScanStatus.READY for item in result.network_results)
    assert result.aggregated_fields[APPLICATION_NAME].status is AggregateStatus.COMMON
    assert result.aggregated_fields[APPLICATION_NAME].value == "Fixture Game"
    assert result.aggregated_fields[APPLICATION_NAME].available_count == 9
    assert result.aggregated_fields[LOGO_SHA256].status is AggregateStatus.COMMON
    assert len(result.logo_payloads) == 1
    assert len(result.input_sha256) == 64
    assert result.input_sha256 == hashlib.sha256(path.read_bytes()).hexdigest()
    assert progress[-1][:2] == (9, 9)


def test_reports_mixed_values_and_can_reaggregate_selected_networks(tmp_path: Path) -> None:
    path = _write_bundle(
        tmp_path,
        _all_network_bundle({"Facebook": _luna_html("Different Game", logo=make_png(2, 2))}),
    )

    result = scan_bundle_metadata(path)

    assert result.aggregated_fields[APPLICATION_NAME].status is AggregateStatus.MIXED
    assert result.aggregated_fields[APPLICATION_NAME].value is None
    assert result.aggregated_fields[LOGO_SHA256].status is AggregateStatus.MIXED
    assert len(result.logo_payloads) == 2
    facebook_only = aggregate_metadata(result.network_results, {NetworkId.FACEBOOK})
    assert facebook_only[APPLICATION_NAME].status is AggregateStatus.COMMON
    assert facebook_only[APPLICATION_NAME].value == "Different Game"


def test_one_network_parse_error_does_not_hide_other_results(tmp_path: Path) -> None:
    path = _write_bundle(
        tmp_path,
        _all_network_bundle({"Facebook": _luna_html(include_android_link=False)}),
    )

    result = scan_bundle_metadata(path)
    by_network = {item.network: item for item in result.network_results}

    assert by_network[NetworkId.FACEBOOK].status is ScanStatus.ERROR
    assert "androidLink" in by_network[NetworkId.FACEBOOK].errors[0]
    assert sum(item.status is ScanStatus.READY for item in result.network_results) == 8
    assert result.aggregated_fields[APPLICATION_NAME].available_count == 8


def test_network_artifact_error_is_a_result_not_bundle_failure(tmp_path: Path) -> None:
    tiktok_without_config = make_zip({"index.html": _luna_html()})
    path = _write_bundle(tmp_path, make_zip({"Tiktok/fixture.zip": tiktok_without_config}))

    result = scan_bundle_metadata(path)

    assert result.network_results[0].status is ScanStatus.ERROR
    assert "config.json" in result.network_results[0].errors[0]
    assert result.aggregated_fields[APPLICATION_NAME].status is AggregateStatus.UNAVAILABLE


def test_unknown_top_level_entry_becomes_bundle_warning(tmp_path: Path) -> None:
    path = _write_bundle(tmp_path, _all_network_bundle(include_unknown=True))

    result = scan_bundle_metadata(path)

    assert result.warnings == ("Unknown top-level entry preserved: FutureNetwork",)


def test_scan_can_be_cancelled_before_file_work(tmp_path: Path) -> None:
    path = _write_bundle(tmp_path, _all_network_bundle())

    with pytest.raises(ScanCancelledError, match="cancelled"):
        scan_bundle_metadata(path, is_cancelled=lambda: True)


def test_scan_cancels_between_networks(tmp_path: Path) -> None:
    path = _write_bundle(tmp_path, _all_network_bundle())
    cancelled = False

    def progress(current: int, total: int, network: NetworkId) -> None:
        nonlocal cancelled
        del total, network
        if current == 1:
            cancelled = True

    with pytest.raises(ScanCancelledError):
        scan_bundle_metadata(path, progress=progress, is_cancelled=lambda: cancelled)
