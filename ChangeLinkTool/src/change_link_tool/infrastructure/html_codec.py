from __future__ import annotations

from dataclasses import dataclass

from change_link_tool.domain.errors import HtmlCodecError

UTF8_BOM = b"\xef\xbb\xbf"


@dataclass(frozen=True, slots=True)
class DecodedHtml:
    text: str
    has_utf8_bom: bool


def decode_html(payload: bytes) -> DecodedHtml:
    """Decode Luna HTML losslessly as UTF-8, preserving BOM information."""
    has_bom = payload.startswith(UTF8_BOM)
    content = payload[len(UTF8_BOM) :] if has_bom else payload
    if content.startswith((b"\xff\xfe", b"\xfe\xff")):
        raise HtmlCodecError("UTF-16 HTML is not supported; expected UTF-8")
    try:
        text = content.decode("utf-8", errors="strict")
    except UnicodeDecodeError as error:
        raise HtmlCodecError(
            f"HTML is not valid UTF-8 at byte offset {error.start}"
        ) from error
    return DecodedHtml(text=text, has_utf8_bom=has_bom)


def encode_html(document: DecodedHtml) -> bytes:
    """Encode HTML using the same UTF-8 BOM policy as the source."""
    try:
        content = document.text.encode("utf-8", errors="strict")
    except UnicodeEncodeError as error:
        raise HtmlCodecError(
            f"HTML contains a value that cannot be encoded as UTF-8 at offset {error.start}"
        ) from error
    return (UTF8_BOM + content) if document.has_utf8_bom else content
