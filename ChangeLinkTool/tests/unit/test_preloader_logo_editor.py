from __future__ import annotations

import base64
from pathlib import Path

import pytest

from change_link_tool.domain.enums import ImageMimeType
from change_link_tool.domain.errors import LogoError
from change_link_tool.infrastructure.preloader_logo_editor import (
    LogoLimits,
    edit_preloader_logo,
    parse_preloader_logo,
    validate_image,
)
from tests.helpers import make_jpeg, make_png


def _data_uri(payload: bytes, mime: str = "image/png") -> str:
    return f"data:{mime};base64,{base64.b64encode(payload).decode('ascii')}"


def _html(payload: bytes | None = None, *, mime: str = "image/png") -> str:
    image = payload if payload is not None else make_png()
    return (
        "<html><head>"
        '<script>const fake="<img id=\\"asset/preloader/icon\\" src=\\"bad\\">";</script>'
        "</head><body>"
        f'<img src="{_data_uri(make_png(2, 2))}" id="other">'
        f'<IMG data-extra="keep" SRC="{_data_uri(image, mime)}" '
        'class="preloader__icon wrapper" ID="asset/preloader/icon">'
        "</body></html>"
    )


def test_parses_fixture_and_reports_metadata() -> None:
    html = (Path(__file__).parents[1] / "fixtures" / "minimal_luna.html").read_text(
        encoding="utf-8"
    )

    parsed = parse_preloader_logo(html)

    assert parsed.metadata.mime_type is ImageMimeType.PNG
    assert (parsed.metadata.width, parsed.metadata.height) == (1, 1)
    assert parsed.metadata.byte_size == len(parsed.image_bytes)
    source_value = html[parsed.src_value_span.start : parsed.src_value_span.end]
    assert source_value.startswith("data:image/png")


def test_tag_and_attribute_names_are_html_case_insensitive() -> None:
    parsed = parse_preloader_logo(_html())

    assert (parsed.metadata.width, parsed.metadata.height) == (1, 1)


def test_ignores_img_markup_inside_script_and_other_images() -> None:
    parsed = parse_preloader_logo(_html())

    assert parsed.metadata.sha256 == validate_image(make_png()).sha256


def test_supports_jpeg_and_jpg_alias() -> None:
    parsed = parse_preloader_logo(_html(make_jpeg(3, 2), mime="image/jpg"))

    assert parsed.metadata.mime_type is ImageMimeType.JPEG
    assert (parsed.metadata.width, parsed.metadata.height) == (3, 2)


@pytest.mark.parametrize(  # type: ignore[misc]
    ("html", "message"),
    [
        ("<html></html>", "found 0"),
        (
            '<img id="asset/preloader/icon" src="x">'
            '<img id="asset/preloader/icon" src="y">',
            "found 2",
        ),
        ('<img id="asset/preloader/icon">', "src"),
        (
            '<img id="asset/preloader/icon" id="other" src="x">',
            "duplicate id",
        ),
        (
            '<img id="asset/preloader/icon" src="x" src="y">',
            "src",
        ),
        (
            '<img id="asset/preloader/icon" src="data:image/png;base64,not!base64">',
            "data URI",
        ),
    ],
)
def test_rejects_missing_ambiguous_or_malformed_logo(html: str, message: str) -> None:
    with pytest.raises(LogoError, match=message):
        parse_preloader_logo(html)


def test_rejects_mime_signature_mismatch() -> None:
    with pytest.raises(LogoError, match="does not match"):
        parse_preloader_logo(_html(make_png(), mime="image/jpeg"))


def test_rejects_invalid_png_crc() -> None:
    corrupted = bytearray(make_png())
    corrupted[-5] ^= 1

    with pytest.raises(LogoError, match="CRC"):
        validate_image(bytes(corrupted))


def test_enforces_byte_and_dimension_limits() -> None:
    image = make_png(3, 2)

    with pytest.raises(LogoError, match="bytes"):
        validate_image(image, limits=LogoLimits(max_bytes=len(image) - 1))
    with pytest.raises(LogoError, match="dimensions"):
        validate_image(image, limits=LogoLimits(max_width=2, max_height=2))


def test_rejects_unsupported_signature_and_mime() -> None:
    with pytest.raises(LogoError, match="signature"):
        validate_image(b"GIF89a")
    with pytest.raises(LogoError, match="Unsupported"):
        validate_image(make_png(), declared_mime="image/webp")


def test_edits_only_target_src_and_verifies_new_logo() -> None:
    html = _html()
    original = parse_preloader_logo(html)
    replacement = make_png(4, 3)

    edited = edit_preloader_logo(html, replacement)
    parsed = parse_preloader_logo(edited)

    assert (parsed.metadata.width, parsed.metadata.height) == (4, 3)
    assert parsed.image_bytes == replacement
    assert edited[: original.src_value_span.start] == html[: original.src_value_span.start]
    assert html.count(_data_uri(make_png(2, 2))) == edited.count(_data_uri(make_png(2, 2)))


def test_same_logo_preserves_document_exactly() -> None:
    html = _html()

    assert edit_preloader_logo(html, make_png()) == html
