from __future__ import annotations

import base64
import io
import json
import struct
import zipfile
import zlib
from collections.abc import Mapping


def make_zip(entries: Mapping[str, bytes], *, compression: int = zipfile.ZIP_DEFLATED) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", compression=compression) as archive:
        for name, payload in entries.items():
            archive.writestr(name, payload)
    return buffer.getvalue()


def make_png(width: int = 1, height: int = 1) -> bytes:
    def chunk(chunk_type: bytes, data: bytes) -> bytes:
        return (
            struct.pack(">I", len(data))
            + chunk_type
            + data
            + struct.pack(">I", zlib.crc32(chunk_type + data) & 0xFFFFFFFF)
        )

    header = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)
    scanlines = b"".join(b"\x00" + (b"\xff\x00\x00\xff" * width) for _ in range(height))
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", header)
        + chunk(b"IDAT", zlib.compress(scanlines))
        + chunk(b"IEND", b"")
    )


def make_jpeg(width: int = 1, height: int = 1) -> bytes:
    sof_payload = bytes([8]) + struct.pack(">HH", height, width) + bytes([1, 1, 0x11, 0])
    sof = b"\xff\xc0" + struct.pack(">H", len(sof_payload) + 2) + sof_payload
    sos_payload = bytes([1, 1, 0, 0, 63, 0])
    sos = b"\xff\xda" + struct.pack(">H", len(sos_payload) + 2) + sos_payload
    return b"\xff\xd8" + sof + sos + b"\x00\xff\xd9"


def make_luna_html(
    application_name: str = "Fixture Game",
    *,
    ios_link: str = "https://apps.apple.com/app/id123",
    android_link: str = "https://play.google.com/store/apps/details?id=com.fixture",
    logo: bytes | None = None,
    include_android_link: bool = True,
    utf8_bom: bool = False,
) -> bytes:
    logo_payload = base64.b64encode(logo if logo is not None else make_png()).decode("ascii")
    properties = [
        f'"applicationName":{json.dumps(application_name, ensure_ascii=False)}',
        f'"iosLink":{json.dumps(ios_link)}',
    ]
    if include_android_link:
        properties.append(f'"androidLink":{json.dumps(android_link)}')
    properties.append('"languages":["en","en"]')
    html = (
        "<!doctype html><html><head><script>window.$environment={"
        f"packageConfig:Object.assign({{{','.join(properties)}}},"
        "window.LUNA_PLAYGROUND_PACKAGE_CONFIG||{})}</script></head><body>"
        f'<img class="preloader__icon wrapper" id="asset/preloader/icon" '
        f'src="data:image/png;base64,{logo_payload}">'
        "</body></html>"
    ).encode()
    return (b"\xef\xbb\xbf" + html) if utf8_bom else html


def make_all_network_bundle(
    overrides: Mapping[str, bytes] | None = None,
    *,
    include_unknown: bool = False,
) -> bytes:
    direct_networks = ("AppLovin", "Facebook", "IronSource", "Moloco", "Unity")
    html_by_network = {
        network: make_luna_html()
        for network in (*direct_networks, "GoogleAds", "Mintegral", "Tiktok", "Vungle")
    }
    html_by_network.update(overrides or {})
    entries = {
        **{
            f"{network}/fixture.html": html_by_network[network]
            for network in direct_networks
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
