from __future__ import annotations

from pathlib import Path

from change_link_tool.application.scan_bundle import build_bundle_inventory
from change_link_tool.domain.enums import NetworkId
from tests.helpers import make_zip


def test_scans_fixture_bundle_with_all_nine_verified_networks(tmp_path: Path) -> None:
    fixture_html = (Path(__file__).parents[1] / "fixtures" / "minimal_luna.html").read_bytes()
    single_html_zip = make_zip({"fixture.html": fixture_html})
    tiktok_zip = make_zip(
        {
            "index.html": fixture_html,
            "config.json": b'{"playable_orientation":0,"playable_languages":["en","en"]}',
        }
    )
    vungle_zip = make_zip(
        {
            "index.html": fixture_html,
            "assets/bundles/-1/logo.png": b"fixture-media",
        }
    )
    outer = make_zip(
        {
            "GoogleAds/fixture.zip": single_html_zip,
            "Mintegral/fixture.zip": single_html_zip,
            "AppLovin/fixture.html": fixture_html,
            "Facebook/fixture.html": fixture_html,
            "IronSource/fixture.html": fixture_html,
            "Moloco/fixture.html": fixture_html,
            "Tiktok/fixture.zip": tiktok_zip,
            "Unity/fixture.html": fixture_html,
            "Vungle/fixture.zip": vungle_zip,
        }
    )
    bundle_path = tmp_path / "all-networks.zip"
    bundle_path.write_bytes(outer)

    result = build_bundle_inventory(bundle_path)

    assert set(result.networks) == set(NetworkId)
    assert result.unknown_top_level_entries == ()
    assert set(result.archive.nested_archives) == {
        "GoogleAds/fixture.zip",
        "Mintegral/fixture.zip",
        "Tiktok/fixture.zip",
        "Vungle/fixture.zip",
    }
    assert {
        entry.normalized_name
        for entry in result.archive.nested_archives["Tiktok/fixture.zip"].entries
    } == {"index.html", "config.json"}

