from __future__ import annotations

from enum import StrEnum


class NetworkId(StrEnum):
    GOOGLE_ADS = "GoogleAds"
    FACEBOOK = "Facebook"
    TIKTOK = "Tiktok"
    MINTEGRAL = "Mintegral"
    IRON_SOURCE = "IronSource"
    UNITY = "Unity"
    APP_LOVIN = "AppLovin"
    VUNGLE = "Vungle"
    MOLOCO = "Moloco"


NETWORK_BY_CASEFOLD = {network.value.casefold(): network for network in NetworkId}


class PackagingKind(StrEnum):
    DIRECT_HTML = "direct_html"
    SINGLE_HTML_ZIP = "single_html_zip"
    TIKTOK_ZIP = "tiktok_zip"
    VUNGLE_ZIP = "vungle_zip"


class ImageMimeType(StrEnum):
    PNG = "image/png"
    JPEG = "image/jpeg"


class ScanStatus(StrEnum):
    READY = "ready"
    WARNING = "warning"
    UNSUPPORTED = "unsupported"
    ERROR = "error"


class AggregateStatus(StrEnum):
    COMMON = "common"
    MIXED = "mixed"
    UNAVAILABLE = "unavailable"
