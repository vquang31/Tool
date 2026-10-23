from __future__ import annotations

import base64
import binascii
import hashlib
import html as html_module
import re
import struct
import zlib
from collections.abc import Iterator
from dataclasses import dataclass

from change_link_tool.domain.enums import ImageMimeType
from change_link_tool.domain.errors import LogoError
from change_link_tool.domain.models import LogoMetadata, ParsedPreloaderLogo, TextSpan

PRELOADER_ICON_ID = "asset/preloader/icon"
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
JPEG_SIGNATURE = b"\xff\xd8"

_TAG_NAME = re.compile(r"[A-Za-z][A-Za-z0-9:-]*")
_ATTRIBUTE_NAME = re.compile(r"[^\s=/>]+")
_DATA_URI = re.compile(r"data:([^;,]+);base64,([A-Za-z0-9+/]*={0,2})", re.IGNORECASE)
_JPEG_SOF_MARKERS = frozenset(
    {0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF}
)


@dataclass(frozen=True, slots=True)
class LogoLimits:
    max_bytes: int = 2 * 1024 * 1024
    max_width: int = 4096
    max_height: int = 4096

    def __post_init__(self) -> None:
        if self.max_bytes <= 0 or self.max_width <= 0 or self.max_height <= 0:
            raise ValueError("Logo limits must be positive")


@dataclass(frozen=True, slots=True)
class _Attribute:
    name: str
    value: str | None
    value_span: TextSpan | None


@dataclass(frozen=True, slots=True)
class _StartTag:
    name: str
    attributes: tuple[_Attribute, ...]
    end: int


def parse_preloader_logo(
    html: str,
    limits: LogoLimits | None = None,
) -> ParsedPreloaderLogo:
    """Find the exact preloader image and validate its inline PNG/JPEG payload."""
    active_limits = limits or LogoLimits()
    matches: list[_StartTag] = []
    for tag in _iter_start_tags(html):
        if tag.name != "img":
            continue
        ids = [attribute for attribute in tag.attributes if attribute.name == "id"]
        if len(ids) > 1:
            raise LogoError("An <img> tag contains duplicate id attributes")
        if ids and ids[0].value == PRELOADER_ICON_ID:
            matches.append(tag)

    if len(matches) != 1:
        raise LogoError(
            f"Expected exactly one preloader icon with id={PRELOADER_ICON_ID!r}; "
            f"found {len(matches)}"
        )
    sources = [attribute for attribute in matches[0].attributes if attribute.name == "src"]
    if len(sources) != 1 or sources[0].value is None or sources[0].value_span is None:
        raise LogoError("Preloader icon must have exactly one src value")

    image_bytes, mime_type = _decode_data_uri(sources[0].value)
    metadata = validate_image(image_bytes, declared_mime=mime_type, limits=active_limits)
    return ParsedPreloaderLogo(
        metadata=metadata,
        image_bytes=image_bytes,
        src_value_span=sources[0].value_span,
    )


def edit_preloader_logo(
    html: str,
    replacement: bytes,
    *,
    declared_mime: str | ImageMimeType | None = None,
    limits: LogoLimits | None = None,
) -> str:
    """Replace only the preloader src span and verify the new payload by parsing again."""
    active_limits = limits or LogoLimits()
    current = parse_preloader_logo(html, active_limits)
    metadata = validate_image(replacement, declared_mime=declared_mime, limits=active_limits)
    if metadata.sha256 == current.metadata.sha256:
        return html

    payload = base64.b64encode(replacement).decode("ascii")
    data_uri = f"data:{metadata.mime_type.value};base64,{payload}"
    span = current.src_value_span
    edited = f"{html[:span.start]}{data_uri}{html[span.end:]}"
    verified = parse_preloader_logo(edited, active_limits)
    if verified.metadata.sha256 != metadata.sha256:
        raise LogoError("Post-edit logo verification failed")
    return edited


def validate_image(
    payload: bytes,
    *,
    declared_mime: str | ImageMimeType | None = None,
    limits: LogoLimits | None = None,
) -> LogoMetadata:
    """Validate signature, structure, dimensions and configured resource limits."""
    active_limits = limits or LogoLimits()
    if len(payload) > active_limits.max_bytes:
        raise LogoError(
            f"Logo is {len(payload)} bytes; limit is {active_limits.max_bytes} bytes"
        )
    actual_mime = _infer_mime(payload)
    if declared_mime is not None:
        normalized_declared = _normalize_mime(str(declared_mime))
        if normalized_declared is not actual_mime:
            raise LogoError(
                f"Declared MIME {normalized_declared.value} does not match "
                f"file signature {actual_mime.value}"
            )

    if actual_mime is ImageMimeType.PNG:
        width, height = _validate_png(payload)
    else:
        width, height = _validate_jpeg(payload)
    if width > active_limits.max_width or height > active_limits.max_height:
        raise LogoError(
            f"Logo dimensions {width}x{height} exceed "
            f"{active_limits.max_width}x{active_limits.max_height}"
        )
    return LogoMetadata(
        mime_type=actual_mime,
        sha256=hashlib.sha256(payload).hexdigest(),
        byte_size=len(payload),
        width=width,
        height=height,
    )


def _decode_data_uri(value: str) -> tuple[bytes, ImageMimeType]:
    match = _DATA_URI.fullmatch(value)
    if match is None:
        raise LogoError("Preloader src must be a strict base64 data URI")
    mime_type = _normalize_mime(match.group(1))
    try:
        payload = base64.b64decode(match.group(2), validate=True)
    except (binascii.Error, ValueError) as error:
        raise LogoError("Preloader data URI contains invalid base64") from error
    return payload, mime_type


def _normalize_mime(value: str) -> ImageMimeType:
    normalized = value.strip().casefold()
    if normalized == "image/jpg":
        normalized = ImageMimeType.JPEG.value
    try:
        return ImageMimeType(normalized)
    except ValueError as error:
        raise LogoError(f"Unsupported logo MIME type: {value!r}") from error


def _infer_mime(payload: bytes) -> ImageMimeType:
    if payload.startswith(PNG_SIGNATURE):
        return ImageMimeType.PNG
    if payload.startswith(JPEG_SIGNATURE):
        return ImageMimeType.JPEG
    raise LogoError("Logo signature is not PNG or JPEG")


def _validate_png(payload: bytes) -> tuple[int, int]:
    if not payload.startswith(PNG_SIGNATURE):
        raise LogoError("Invalid PNG signature")
    offset = len(PNG_SIGNATURE)
    width = height = 0
    saw_ihdr = saw_idat = saw_iend = False
    chunk_index = 0
    while offset < len(payload):
        if offset + 12 > len(payload):
            raise LogoError("PNG contains a truncated chunk header")
        length = struct.unpack(">I", payload[offset : offset + 4])[0]
        chunk_type = payload[offset + 4 : offset + 8]
        data_start = offset + 8
        data_end = data_start + length
        crc_end = data_end + 4
        if crc_end > len(payload):
            raise LogoError("PNG contains a truncated chunk")
        expected_crc = struct.unpack(">I", payload[data_end:crc_end])[0]
        actual_crc = zlib.crc32(chunk_type + payload[data_start:data_end]) & 0xFFFFFFFF
        if actual_crc != expected_crc:
            raise LogoError(f"PNG chunk {chunk_type!r} has an invalid CRC")
        if chunk_index == 0 and chunk_type != b"IHDR":
            raise LogoError("PNG first chunk must be IHDR")
        if chunk_type == b"IHDR":
            if saw_ihdr or length != 13:
                raise LogoError("PNG must contain one valid IHDR chunk")
            width, height = struct.unpack(">II", payload[data_start : data_start + 8])
            if width == 0 or height == 0:
                raise LogoError("PNG dimensions must be positive")
            saw_ihdr = True
        elif chunk_type == b"IDAT":
            saw_idat = True
        elif chunk_type == b"IEND":
            if length != 0:
                raise LogoError("PNG IEND chunk must be empty")
            saw_iend = True
            offset = crc_end
            break
        offset = crc_end
        chunk_index += 1
    if not (saw_ihdr and saw_idat and saw_iend):
        raise LogoError("PNG is missing IHDR, IDAT, or IEND")
    if offset != len(payload):
        raise LogoError("PNG contains trailing bytes after IEND")
    return width, height


def _validate_jpeg(payload: bytes) -> tuple[int, int]:
    if not payload.startswith(JPEG_SIGNATURE) or not payload.endswith(b"\xff\xd9"):
        raise LogoError("JPEG must start with SOI and end with EOI")
    index = 2
    dimensions: tuple[int, int] | None = None
    while index < len(payload) - 2:
        if payload[index] != 0xFF:
            index += 1
            continue
        while index < len(payload) and payload[index] == 0xFF:
            index += 1
        if index >= len(payload):
            break
        marker = payload[index]
        index += 1
        if marker in {0x01, *range(0xD0, 0xDA)}:
            continue
        if marker in {0xD8, 0xD9}:
            continue
        if index + 2 > len(payload):
            raise LogoError("JPEG contains a truncated segment length")
        segment_length = struct.unpack(">H", payload[index : index + 2])[0]
        if segment_length < 2 or index + segment_length > len(payload):
            raise LogoError("JPEG contains an invalid segment length")
        if marker in _JPEG_SOF_MARKERS:
            if segment_length < 7:
                raise LogoError("JPEG SOF segment is too short")
            height, width = struct.unpack(">HH", payload[index + 3 : index + 7])
            if width == 0 or height == 0:
                raise LogoError("JPEG dimensions must be positive")
            dimensions = (width, height)
        elif marker == 0xDA:
            if dimensions is None:
                raise LogoError("JPEG SOS appears before a supported SOF segment")
            return dimensions
        index += segment_length
    raise LogoError("JPEG does not contain supported SOF and SOS segments")


def _iter_start_tags(html: str) -> Iterator[_StartTag]:
    position = 0
    lower_html = html.lower()
    while position < len(html):
        opening = html.find("<", position)
        if opening < 0:
            break
        if html.startswith("<!--", opening):
            closing = html.find("-->", opening + 4)
            if closing < 0:
                raise LogoError("HTML contains an unclosed comment")
            position = closing + 3
            continue
        if opening + 1 >= len(html) or html[opening + 1] in "/!?":
            position = opening + 1
            continue
        name_match = _TAG_NAME.match(html, opening + 1)
        if name_match is None:
            position = opening + 1
            continue
        tag = _parse_start_tag(html, name_match.group(0), name_match.end())
        yield tag
        position = tag.end
        if tag.name in {"script", "style"}:
            closing_start = lower_html.find(f"</{tag.name}", position)
            if closing_start < 0:
                raise LogoError(f"HTML contains an unclosed <{tag.name}> element")
            closing_end = html.find(">", closing_start)
            if closing_end < 0:
                raise LogoError(f"HTML contains an unclosed </{tag.name}> tag")
            position = closing_end + 1


def _parse_start_tag(html: str, raw_name: str, attributes_start: int) -> _StartTag:
    tag_end = _scan_tag_end(html, attributes_start)
    attributes: list[_Attribute] = []
    index = attributes_start
    while index < tag_end - 1:
        while index < tag_end - 1 and html[index].isspace():
            index += 1
        if index >= tag_end - 1 or html[index] in "/>":
            break
        name_match = _ATTRIBUTE_NAME.match(html, index, tag_end - 1)
        if name_match is None:
            raise LogoError(f"Invalid HTML attribute at offset {index}")
        attribute_name = name_match.group(0).casefold()
        index = name_match.end()
        while index < tag_end - 1 and html[index].isspace():
            index += 1
        value: str | None = None
        value_span: TextSpan | None = None
        if index < tag_end - 1 and html[index] == "=":
            index += 1
            while index < tag_end - 1 and html[index].isspace():
                index += 1
            if index >= tag_end - 1:
                raise LogoError(f"Attribute {attribute_name!r} has no value")
            if html[index] in {'"', "'"}:
                quote = html[index]
                value_start = index + 1
                value_end = html.find(quote, value_start, tag_end - 1)
                if value_end < 0:
                    raise LogoError(f"Attribute {attribute_name!r} has an unclosed quote")
                index = value_end + 1
            else:
                value_start = index
                while index < tag_end - 1 and not html[index].isspace() and html[index] != ">":
                    index += 1
                value_end = index
            value = html_module.unescape(html[value_start:value_end])
            value_span = TextSpan(value_start, value_end)
        attributes.append(_Attribute(attribute_name, value, value_span))
    return _StartTag(name=raw_name.casefold(), attributes=tuple(attributes), end=tag_end)


def _scan_tag_end(html: str, start: int) -> int:
    quote: str | None = None
    for index in range(start, len(html)):
        character = html[index]
        if quote is not None:
            if character == quote:
                quote = None
        elif character in {'"', "'"}:
            quote = character
        elif character == ">":
            return index + 1
    raise LogoError(f"HTML contains an unclosed start tag at offset {start}")
