from __future__ import annotations

import pytest

from change_link_tool.domain.errors import HtmlCodecError
from change_link_tool.infrastructure.html_codec import (
    UTF8_BOM,
    DecodedHtml,
    decode_html,
    encode_html,
)


@pytest.mark.parametrize("has_bom", [False, True])  # type: ignore[misc]
def test_utf8_round_trip_preserves_bom_policy(has_bom: bool) -> None:
    content = "<html>Trò chơi Việt</html>".encode()
    payload = (UTF8_BOM + content) if has_bom else content

    decoded = decode_html(payload)

    assert decoded.has_utf8_bom is has_bom
    assert encode_html(decoded) == payload


def test_rejects_invalid_utf8() -> None:
    with pytest.raises(HtmlCodecError, match="byte offset"):
        decode_html(b"<html>\xff</html>")


def test_rejects_utf16_bom() -> None:
    with pytest.raises(HtmlCodecError, match="UTF-16"):
        decode_html(b"\xff\xfe<\x00h\x00")


def test_rejects_unpaired_surrogate_on_encode() -> None:
    document = DecodedHtml(text="bad\ud800", has_utf8_bom=False)

    with pytest.raises(HtmlCodecError, match="cannot be encoded"):
        encode_html(document)

