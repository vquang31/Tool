from __future__ import annotations

from pathlib import Path

from change_link_tool.domain.enums import NETWORK_BY_CASEFOLD, NetworkId
from change_link_tool.domain.errors import ArchiveError
from change_link_tool.domain.models import ArchiveInventory, BundleInventory
from change_link_tool.infrastructure.safe_zip import ZipSafetyLimits, inspect_archive


def build_bundle_inventory(
    path: Path,
    limits: ZipSafetyLimits | None = None,
    *,
    verify_crc: bool = True,
) -> BundleInventory:
    """Validate a bundle and identify its top-level network directories."""
    archive = inspect_archive(path, limits=limits, verify_crc=verify_crc)
    return identify_networks(archive)


def identify_networks(archive: ArchiveInventory) -> BundleInventory:
    top_levels: dict[str, set[str]] = {}
    for entry in archive.entries:
        top_level = entry.normalized_name.split("/", maxsplit=1)[0]
        top_levels.setdefault(top_level.casefold(), set()).add(top_level)

    networks: list[NetworkId] = []
    unknown: list[str] = []
    for folded, originals in sorted(top_levels.items()):
        if len(originals) > 1:
            rendered = ", ".join(repr(item) for item in sorted(originals))
            raise ArchiveError(f"Top-level paths are ambiguous on Windows: {rendered}")
        original = next(iter(originals))
        network = NETWORK_BY_CASEFOLD.get(folded)
        if network is None:
            unknown.append(original)
            continue
        networks.append(network)

    networks.sort(key=lambda item: item.value.casefold())
    return BundleInventory(
        archive=archive,
        networks=tuple(networks),
        unknown_top_level_entries=tuple(sorted(unknown, key=str.casefold)),
    )
