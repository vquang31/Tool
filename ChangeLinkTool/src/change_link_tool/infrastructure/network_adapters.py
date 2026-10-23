from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from change_link_tool.domain.enums import NetworkId, PackagingKind
from change_link_tool.domain.errors import ArtifactLocationError
from change_link_tool.domain.models import (
    ArchiveEntry,
    ArchiveInventory,
    ArtifactLocation,
    BundleInventory,
)


class NetworkAdapter(Protocol):
    @property
    def network(self) -> NetworkId:
        """Network handled by this adapter."""

    @property
    def packaging_kind(self) -> PackagingKind:
        """Artifact shape handled by this adapter."""

    def locate(self, bundle: BundleInventory) -> ArtifactLocation:
        """Locate and validate one network artifact."""


def _network_files(bundle: BundleInventory, network: NetworkId) -> list[ArchiveEntry]:
    prefix = f"{network.value}/".casefold()
    return [
        entry
        for entry in bundle.archive.entries
        if not entry.is_directory and entry.normalized_name.casefold().startswith(prefix)
    ]


def _direct_children_with_suffix(
    bundle: BundleInventory,
    network: NetworkId,
    suffix: str,
) -> list[ArchiveEntry]:
    return [
        entry
        for entry in _network_files(bundle, network)
        if entry.normalized_name.count("/") == 1
        and entry.normalized_name.casefold().endswith(suffix.casefold())
    ]


def _require_one_candidate(
    bundle: BundleInventory,
    network: NetworkId,
    suffix: str,
) -> ArchiveEntry:
    candidates = _direct_children_with_suffix(bundle, network, suffix)
    if len(candidates) != 1:
        rendered = ", ".join(entry.normalized_name for entry in candidates) or "none"
        raise ArtifactLocationError(
            f"{network.value} requires exactly one direct {suffix} artifact; "
            f"found {len(candidates)}: {rendered}"
        )
    return candidates[0]


def _nested_inventory(bundle: BundleInventory, outer_entry: str) -> ArchiveInventory:
    nested = bundle.archive.nested_archives.get(outer_entry)
    if nested is None:
        raise ArtifactLocationError(
            f"Nested ZIP inventory is unavailable for artifact {outer_entry!r}"
        )
    return nested


def _inner_files(inventory: ArchiveInventory) -> list[ArchiveEntry]:
    return [entry for entry in inventory.entries if not entry.is_directory]


@dataclass(frozen=True, slots=True)
class DirectHtmlAdapter:
    network: NetworkId
    packaging_kind: PackagingKind = PackagingKind.DIRECT_HTML

    def locate(self, bundle: BundleInventory) -> ArtifactLocation:
        html = _require_one_candidate(bundle, self.network, ".html")
        return ArtifactLocation(
            network=self.network,
            packaging_kind=self.packaging_kind,
            outer_entry=html.normalized_name,
            inner_html_entry=None,
        )


@dataclass(frozen=True, slots=True)
class SingleHtmlZipAdapter:
    network: NetworkId
    packaging_kind: PackagingKind = PackagingKind.SINGLE_HTML_ZIP

    def locate(self, bundle: BundleInventory) -> ArtifactLocation:
        artifact = _require_one_candidate(bundle, self.network, ".zip")
        inner_files = _inner_files(_nested_inventory(bundle, artifact.normalized_name))
        html_files = [
            entry for entry in inner_files if entry.normalized_name.casefold().endswith(".html")
        ]
        if len(inner_files) != 1 or len(html_files) != 1:
            rendered = ", ".join(entry.normalized_name for entry in inner_files) or "none"
            raise ArtifactLocationError(
                f"{self.network.value} ZIP must contain exactly one HTML file; found: {rendered}"
            )
        return ArtifactLocation(
            network=self.network,
            packaging_kind=self.packaging_kind,
            outer_entry=artifact.normalized_name,
            inner_html_entry=html_files[0].normalized_name,
        )


@dataclass(frozen=True, slots=True)
class RequiredFilesZipAdapter:
    network: NetworkId
    packaging_kind: PackagingKind
    html_entry_name: str
    required_entry_names: frozenset[str]

    def locate(self, bundle: BundleInventory) -> ArtifactLocation:
        artifact = _require_one_candidate(bundle, self.network, ".zip")
        inner_files = _inner_files(_nested_inventory(bundle, artifact.normalized_name))
        names_by_casefold: dict[str, list[str]] = {}
        for entry in inner_files:
            names_by_casefold.setdefault(entry.normalized_name.casefold(), []).append(
                entry.normalized_name
            )

        required = {name.casefold() for name in self.required_entry_names}
        missing = sorted(name for name in required if name not in names_by_casefold)
        duplicates = sorted(
            original
            for name in required
            for original in names_by_casefold.get(name, [])
            if len(names_by_casefold.get(name, [])) > 1
        )
        if missing or duplicates:
            details: list[str] = []
            if missing:
                details.append(f"missing {', '.join(missing)}")
            if duplicates:
                details.append(f"ambiguous {', '.join(duplicates)}")
            raise ArtifactLocationError(
                f"{self.network.value} ZIP contract failed: {'; '.join(details)}"
            )

        html_matches = names_by_casefold.get(self.html_entry_name.casefold(), [])
        if len(html_matches) != 1:
            raise ArtifactLocationError(
                f"{self.network.value} ZIP requires exactly one {self.html_entry_name!r}"
            )
        return ArtifactLocation(
            network=self.network,
            packaging_kind=self.packaging_kind,
            outer_entry=artifact.normalized_name,
            inner_html_entry=html_matches[0],
        )


DIRECT_NETWORKS = (
    NetworkId.APP_LOVIN,
    NetworkId.FACEBOOK,
    NetworkId.IRON_SOURCE,
    NetworkId.MOLOCO,
    NetworkId.UNITY,
)

ADAPTERS: dict[NetworkId, NetworkAdapter] = {
    **{network: DirectHtmlAdapter(network) for network in DIRECT_NETWORKS},
    NetworkId.GOOGLE_ADS: SingleHtmlZipAdapter(NetworkId.GOOGLE_ADS),
    NetworkId.MINTEGRAL: SingleHtmlZipAdapter(NetworkId.MINTEGRAL),
    NetworkId.TIKTOK: RequiredFilesZipAdapter(
        network=NetworkId.TIKTOK,
        packaging_kind=PackagingKind.TIKTOK_ZIP,
        html_entry_name="index.html",
        required_entry_names=frozenset({"index.html", "config.json"}),
    ),
    NetworkId.VUNGLE: RequiredFilesZipAdapter(
        network=NetworkId.VUNGLE,
        packaging_kind=PackagingKind.VUNGLE_ZIP,
        html_entry_name="index.html",
        required_entry_names=frozenset({"index.html"}),
    ),
}


def locate_artifacts(bundle: BundleInventory) -> tuple[ArtifactLocation, ...]:
    """Locate artifacts for all networks present in a validated bundle."""
    locations = [ADAPTERS[network].locate(bundle) for network in bundle.networks]
    locations.sort(key=lambda location: location.network.value.casefold())
    return tuple(locations)
