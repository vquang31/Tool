from __future__ import annotations

from pathlib import Path

import pytest

from change_link_tool.application.scan_bundle import identify_networks
from change_link_tool.domain.enums import NetworkId, PackagingKind
from change_link_tool.domain.errors import ArtifactLocationError
from change_link_tool.domain.models import BundleInventory
from change_link_tool.infrastructure.network_adapters import locate_artifacts
from change_link_tool.infrastructure.safe_zip import inspect_archive
from tests.helpers import make_zip


def _bundle(entries: dict[str, bytes]) -> BundleInventory:
    return identify_networks(inspect_archive(make_zip(entries)))


def test_locates_all_four_packaging_kinds() -> None:
    html = b"<html></html>"
    single = make_zip({"game.html": html})
    tiktok = make_zip({"index.html": html, "config.json": b"{}"})
    vungle = make_zip({"index.html": html, "assets/image.png": b"image"})
    bundle = _bundle(
        {
            "GoogleAds/game.zip": single,
            "Mintegral/game.zip": single,
            "AppLovin/game.html": html,
            "Facebook/game.html": html,
            "IronSource/game.html": html,
            "Moloco/game.html": html,
            "Tiktok/game.zip": tiktok,
            "Unity/game.html": html,
            "Vungle/game.zip": vungle,
        }
    )

    locations = locate_artifacts(bundle)
    by_network = {location.network: location for location in locations}

    assert set(by_network) == set(NetworkId)
    assert by_network[NetworkId.FACEBOOK].packaging_kind is PackagingKind.DIRECT_HTML
    assert by_network[NetworkId.FACEBOOK].inner_html_entry is None
    assert (
        by_network[NetworkId.GOOGLE_ADS].packaging_kind
        is PackagingKind.SINGLE_HTML_ZIP
    )
    assert by_network[NetworkId.GOOGLE_ADS].inner_html_entry == "game.html"
    assert by_network[NetworkId.TIKTOK].packaging_kind is PackagingKind.TIKTOK_ZIP
    assert by_network[NetworkId.TIKTOK].inner_html_entry == "index.html"
    assert by_network[NetworkId.VUNGLE].packaging_kind is PackagingKind.VUNGLE_ZIP
    assert by_network[NetworkId.VUNGLE].inner_html_entry == "index.html"


def test_direct_adapter_rejects_multiple_html_candidates() -> None:
    bundle = _bundle(
        {
            "Facebook/one.html": b"one",
            "Facebook/two.html": b"two",
        }
    )

    with pytest.raises(ArtifactLocationError, match="exactly one"):
        locate_artifacts(bundle)


def test_single_html_zip_rejects_extra_file() -> None:
    inner = make_zip({"game.html": b"html", "unexpected.txt": b"extra"})
    bundle = _bundle({"GoogleAds/game.zip": inner})

    with pytest.raises(ArtifactLocationError, match="exactly one HTML"):
        locate_artifacts(bundle)


def test_tiktok_requires_config_json() -> None:
    inner = make_zip({"index.html": b"html"})
    bundle = _bundle({"Tiktok/game.zip": inner})

    with pytest.raises(ArtifactLocationError, match="config.json"):
        locate_artifacts(bundle)


def test_tiktok_preserves_contract_when_extra_entries_exist() -> None:
    inner = make_zip(
        {
            "index.html": b"html",
            "config.json": b"{}",
            "future-metadata.json": b"{}",
        }
    )
    bundle = _bundle({"Tiktok/game.zip": inner})

    (location,) = locate_artifacts(bundle)

    assert location.inner_html_entry == "index.html"


def test_vungle_requires_root_index_html() -> None:
    inner = make_zip({"nested/index.html": b"html", "asset.png": b"data"})
    bundle = _bundle({"Vungle/game.zip": inner})

    with pytest.raises(ArtifactLocationError, match="index.html"):
        locate_artifacts(bundle)


def test_location_uses_normalized_archive_addresses(tmp_path: Path) -> None:
    del tmp_path  # The adapter is intentionally independent of extracted filesystem paths.
    bundle = _bundle({"facebook\\game.html": b"html"})

    (location,) = locate_artifacts(bundle)

    assert location.outer_entry == "facebook/game.html"
