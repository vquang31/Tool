from __future__ import annotations

from dataclasses import dataclass, field

from change_link_tool.domain.enums import (
    AggregateStatus,
    ImageMimeType,
    NetworkId,
    PackagingKind,
    ScanStatus,
)


@dataclass(frozen=True, slots=True)
class ArchiveEntry:
    raw_name: str
    normalized_name: str
    compressed_size: int
    uncompressed_size: int
    crc: int
    is_directory: bool


@dataclass(frozen=True, slots=True)
class ArchiveInventory:
    entries: tuple[ArchiveEntry, ...]
    nested_archives: dict[str, ArchiveInventory] = field(default_factory=dict)

    @property
    def total_uncompressed_size(self) -> int:
        return sum(entry.uncompressed_size for entry in self.entries)


@dataclass(frozen=True, slots=True)
class BundleInventory:
    archive: ArchiveInventory
    networks: tuple[NetworkId, ...]
    unknown_top_level_entries: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class ArtifactLocation:
    network: NetworkId
    packaging_kind: PackagingKind
    outer_entry: str
    inner_html_entry: str | None


@dataclass(frozen=True, slots=True)
class TextSpan:
    start: int
    end: int

    def __post_init__(self) -> None:
        if self.start < 0 or self.end < self.start:
            raise ValueError("Invalid text span")


@dataclass(frozen=True, slots=True)
class ParsedLunaConfig:
    application_name: str
    ios_link: str
    android_link: str
    value_spans: dict[str, TextSpan]
    object_span: TextSpan


@dataclass(frozen=True, slots=True)
class LogoMetadata:
    mime_type: ImageMimeType
    sha256: str
    byte_size: int
    width: int
    height: int


@dataclass(frozen=True, slots=True)
class ParsedPreloaderLogo:
    metadata: LogoMetadata
    image_bytes: bytes
    src_value_span: TextSpan


@dataclass(frozen=True, slots=True)
class ParsedMetadata:
    application_name: str
    ios_link: str
    android_link: str
    logo: LogoMetadata


@dataclass(frozen=True, slots=True)
class NetworkScanResult:
    network: NetworkId
    status: ScanStatus
    location: ArtifactLocation | None
    metadata: ParsedMetadata | None
    warnings: tuple[str, ...] = ()
    errors: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class AggregatedValue:
    status: AggregateStatus
    value: str | None
    available_count: int


@dataclass(frozen=True, slots=True)
class BundleScanResult:
    input_path: str
    input_size: int
    input_mtime_ns: int
    input_sha256: str
    bundle_inventory: BundleInventory
    network_results: tuple[NetworkScanResult, ...]
    aggregated_fields: dict[str, AggregatedValue]
    logo_payloads: dict[str, bytes]
    warnings: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class StringFieldEdit:
    apply: bool = False
    value: str = ""


@dataclass(frozen=True, slots=True)
class LogoFieldEdit:
    apply: bool = False
    image_bytes: bytes | None = None
    declared_mime: str | None = None


@dataclass(frozen=True, slots=True)
class EditRequest:
    selected_networks: frozenset[NetworkId]
    application_name: StringFieldEdit = field(default_factory=StringFieldEdit)
    ios_link: StringFieldEdit = field(default_factory=StringFieldEdit)
    android_link: StringFieldEdit = field(default_factory=StringFieldEdit)
    logo: LogoFieldEdit = field(default_factory=LogoFieldEdit)


@dataclass(frozen=True, slots=True)
class NetworkExportResult:
    network: NetworkId
    success: bool
    message: str


@dataclass(frozen=True, slots=True)
class BundleExportResult:
    output_path: str
    output_sha256: str
    output_size: int
    network_results: tuple[NetworkExportResult, ...]
    warnings: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class BatchEditRequest:
    """Edits shared by every READY network in every discovered bundle."""

    application_name: StringFieldEdit = field(default_factory=StringFieldEdit)
    ios_link: StringFieldEdit = field(default_factory=StringFieldEdit)
    android_link: StringFieldEdit = field(default_factory=StringFieldEdit)
    logo: LogoFieldEdit = field(default_factory=LogoFieldEdit)


@dataclass(frozen=True, slots=True)
class BatchBundleResult:
    input_path: str
    output_path: str | None
    success: bool
    updated_networks: tuple[NetworkId, ...]
    message: str


@dataclass(frozen=True, slots=True)
class BatchExportResult:
    input_directory: str
    output_directory: str
    bundles: tuple[BatchBundleResult, ...]
    discovered_count: int
    cancelled: bool = False

    @property
    def succeeded_count(self) -> int:
        return sum(item.success for item in self.bundles)

    @property
    def failed_count(self) -> int:
        return sum(not item.success for item in self.bundles)
