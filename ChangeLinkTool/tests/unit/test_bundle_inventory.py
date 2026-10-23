from __future__ import annotations

import pytest

from change_link_tool.application.scan_bundle import identify_networks
from change_link_tool.domain.enums import NetworkId
from change_link_tool.domain.errors import ArchiveError
from change_link_tool.infrastructure.safe_zip import inspect_archive
from tests.helpers import make_zip


def test_identifies_all_verified_networks_and_unknown_entries() -> None:
    archive = make_zip(
        {
            "GoogleAds/game.zip": b"not inspected",
            "Facebook/game.html": b"html",
            "Tiktok/game.zip": b"not inspected",
            "Mintegral/game.zip": b"not inspected",
            "IronSource/game.html": b"html",
            "Unity/game.html": b"html",
            "AppLovin/game.html": b"html",
            "Vungle/game.zip": b"not inspected",
            "Moloco/game.html": b"html",
            "notes.txt": b"preserve me",
        },
    )
    raw_inventory = inspect_archive(archive, inspect_nested=False)

    result = identify_networks(raw_inventory)

    assert set(result.networks) == set(NetworkId)
    assert result.unknown_top_level_entries == ("notes.txt",)


def test_accepts_network_directory_case_insensitively() -> None:
    archive = make_zip({"facebook/game.html": b"html"})

    result = identify_networks(inspect_archive(archive))

    assert result.networks == (NetworkId.FACEBOOK,)


def test_rejects_two_top_level_spellings_that_collide_on_windows() -> None:
    archive = make_zip({"Facebook/a.html": b"a", "facebook/b.html": b"b"})

    with pytest.raises(ArchiveError, match="ambiguous"):
        identify_networks(inspect_archive(archive))

