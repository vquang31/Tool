from __future__ import annotations

from pathlib import Path

import pytest

from change_link_tool.domain.errors import LunaConfigError
from change_link_tool.infrastructure.luna_config_editor import (
    ANDROID_LINK,
    APPLICATION_NAME,
    IOS_LINK,
    edit_luna_config,
    parse_luna_config,
)


def _html(package_properties: str, *, extra_scripts: str = "") -> str:
    return (
        "<!doctype html><html><head>"
        f"{extra_scripts}"
        "<script>window.$environment={"
        'resourceConfig:{json:"inline"},'
        f"packageConfig:Object.assign({{{package_properties}}},"
        "window.LUNA_PLAYGROUND_PACKAGE_CONFIG||{}),"
        'targetPlatform:"applovin"'
        "}</script></head><body></body></html>"
    )


VALID_PROPERTIES = (
    '"applicationName":"Fixture Game",'
    '"iosLink":"https://apps.apple.com/app/id123",'
    '"androidLink":"https://play.google.com/store/apps/details?id=com.example.fixture",'
    '"languages":["en","en"],"inlineScripts":!0'
)


def test_parses_minimal_fixture_file() -> None:
    fixture = (Path(__file__).parents[1] / "fixtures" / "minimal_luna.html").read_text(
        encoding="utf-8"
    )

    parsed = parse_luna_config(fixture)

    assert parsed.application_name == "Fixture Game"
    assert parsed.ios_link == "https://apps.apple.com/app/id123"
    assert parsed.android_link.endswith("id=com.example.fixture")
    for key, span in parsed.value_spans.items():
        assert fixture[span.start] == '"', key
        assert fixture[span.end - 1] == '"', key


def test_parses_formatted_config_comments_escapes_and_unicode() -> None:
    html = _html(
        """
        // editable values
        "applicationName": "Mèo \\"Vui\\"",
        "iosLink": "https://apps.apple.com/app/id123?x=a\\\\b",
        /* keep this comment */
        "androidLink": "https://play.google.com/store/apps/details?id=com.example",
        "nested": {"applicationName":"not the editable value"},
        "languages": ["en", "en"],
        """
    )

    parsed = parse_luna_config(html)

    assert parsed.application_name == 'Mèo "Vui"'
    assert parsed.ios_link.endswith("a\\b")
    assert parsed.android_link.endswith("com.example")


def test_ignores_same_keys_outside_scoped_object() -> None:
    extra = (
        '<script>const shadow={"applicationName":"Wrong","iosLink":"Wrong",'
        '"androidLink":"Wrong"};window.$environmentReadOnly=true</script>'
    )
    parsed = parse_luna_config(_html(VALID_PROPERTIES, extra_scripts=extra))

    assert parsed.application_name == "Fixture Game"


def test_package_config_must_be_direct_environment_member() -> None:
    html = (
        "<script>window.$environment={nested:{packageConfig:Object.assign("
        f"{{{VALID_PROPERTIES}}},{{}})}}}}</script>"
    )

    with pytest.raises(LunaConfigError, match="found 0"):
        parse_luna_config(html)


@pytest.mark.parametrize(  # type: ignore[misc]
    ("properties", "message"),
    [
        (
            '"applicationName":"Game","iosLink":"ios"',
            "missing: androidLink",
        ),
        (
            '"applicationName":"One","applicationName":"Two",'
            '"iosLink":"ios","androidLink":"android"',
            "Duplicate",
        ),
        (
            '"applicationName":42,"iosLink":"ios","androidLink":"android"',
            "must be a JSON string",
        ),
        (
            '"applicationName":"Bad" trailing,"iosLink":"ios","androidLink":"android"',
            "Unexpected expression",
        ),
    ],
)
def test_rejects_missing_duplicate_or_non_string_fields(properties: str, message: str) -> None:
    with pytest.raises(LunaConfigError, match=message):
        parse_luna_config(_html(properties))


def test_rejects_multiple_environment_assignments() -> None:
    duplicate = _html(VALID_PROPERTIES) + _html(VALID_PROPERTIES)

    with pytest.raises(LunaConfigError, match="found 2"):
        parse_luna_config(duplicate)


def test_rejects_unclosed_environment_object() -> None:
    html = '<script>window.$environment={packageConfig:Object.assign({}, {})</script>'

    with pytest.raises(LunaConfigError, match="Unclosed"):
        parse_luna_config(html)


def test_edits_only_requested_value_span_and_verifies_result() -> None:
    html = _html(VALID_PROPERTIES)
    original = parse_luna_config(html)
    span = original.value_spans[APPLICATION_NAME]
    new_name = 'Mèo </script> & "Friends"\u2028Next'

    edited = edit_luna_config(html, {APPLICATION_NAME: new_name})
    parsed = parse_luna_config(edited)

    assert parsed.application_name == new_name
    assert parsed.ios_link == original.ios_link
    assert parsed.android_link == original.android_link
    assert edited[: span.start] == html[: span.start]
    replacement_end = edited.find('"', span.start + 1)
    assert replacement_end > span.start
    assert "\\u003c/script\\u003e" in edited
    assert "\\u0026" in edited
    assert "\\u2028" in edited


def test_edits_multiple_spans_from_right_to_left() -> None:
    html = _html(VALID_PROPERTIES)

    edited = edit_luna_config(
        html,
        {
            APPLICATION_NAME: "New Game",
            IOS_LINK: "https://apps.apple.com/app/id999",
            ANDROID_LINK: "https://play.google.com/store/apps/details?id=com.new.game",
        },
    )
    parsed = parse_luna_config(edited)

    assert parsed.application_name == "New Game"
    assert parsed.ios_link.endswith("id999")
    assert parsed.android_link.endswith("com.new.game")


def test_no_updates_or_same_value_preserves_document_exactly() -> None:
    html = _html(VALID_PROPERTIES)

    assert edit_luna_config(html, {}) is html
    assert edit_luna_config(html, {APPLICATION_NAME: "Fixture Game"}) == html


def test_rejects_unknown_edit_key() -> None:
    with pytest.raises(LunaConfigError, match="Unsupported"):
        edit_luna_config(_html(VALID_PROPERTIES), {"orientation": "portrait"})
