from __future__ import annotations

import json
import re
from collections.abc import Mapping

from change_link_tool.domain.errors import LunaConfigError
from change_link_tool.domain.models import ParsedLunaConfig, TextSpan

APPLICATION_NAME = "applicationName"
IOS_LINK = "iosLink"
ANDROID_LINK = "androidLink"
EDITABLE_KEYS = (APPLICATION_NAME, IOS_LINK, ANDROID_LINK)

_SCRIPT_OPEN = re.compile(r"<script\b[^>]*>", re.IGNORECASE)
_ENVIRONMENT_ASSIGNMENT = re.compile(r"\bwindow\s*\.\s*\$environment\s*=")
_PACKAGE_CONFIG_ASSIGN = re.compile(
    r"\bpackageConfig\s*:\s*Object\s*\.\s*assign\s*\("
)
_IDENTIFIER = re.compile(r"[A-Za-z_$][\w$]*")


def parse_luna_config(html: str) -> ParsedLunaConfig:
    """Parse the three editable fields from the scoped Luna package config object."""
    script_body, body_offset, assignment_end = _find_environment_script(html)
    mask = _code_mask(script_body)

    environment_open = _skip_mask_whitespace(mask, assignment_end)
    if environment_open >= len(mask) or mask[environment_open] != "{":
        raise LunaConfigError("window.$environment assignment must start with an object literal")
    environment_close = _find_matching(mask, environment_open, "{", "}")

    package_matches = [
        match
        for match in _PACKAGE_CONFIG_ASSIGN.finditer(
            mask,
            environment_open + 1,
            environment_close,
        )
        if _is_direct_object_member(mask, environment_open, match.start())
    ]
    if len(package_matches) != 1:
        raise LunaConfigError(
            "Expected exactly one packageConfig: Object.assign(...) in window.$environment; "
            f"found {len(package_matches)}"
        )

    object_open = _skip_mask_whitespace(mask, package_matches[0].end())
    if object_open >= environment_close or mask[object_open] != "{":
        raise LunaConfigError("The first Object.assign argument must be an object literal")
    object_close = _find_matching(mask, object_open, "{", "}")

    values, relative_spans = _parse_top_level_properties(
        script_body,
        object_open,
        object_close,
    )
    missing = [key for key in EDITABLE_KEYS if key not in values]
    if missing:
        raise LunaConfigError(f"Luna package config is missing: {', '.join(missing)}")

    absolute_spans = {
        key: TextSpan(body_offset + span.start, body_offset + span.end)
        for key, span in relative_spans.items()
    }
    return ParsedLunaConfig(
        application_name=values[APPLICATION_NAME],
        ios_link=values[IOS_LINK],
        android_link=values[ANDROID_LINK],
        value_spans=absolute_spans,
        object_span=TextSpan(body_offset + object_open, body_offset + object_close + 1),
    )


def edit_luna_config(html: str, updates: Mapping[str, str]) -> str:
    """Replace requested string spans and verify the edited config by parsing it again."""
    unknown = sorted(set(updates) - set(EDITABLE_KEYS))
    if unknown:
        raise LunaConfigError(f"Unsupported Luna config field(s): {', '.join(unknown)}")
    if not updates:
        return html

    parsed = parse_luna_config(html)
    current_values = {
        APPLICATION_NAME: parsed.application_name,
        IOS_LINK: parsed.ios_link,
        ANDROID_LINK: parsed.android_link,
    }
    replacements: list[tuple[TextSpan, str]] = []
    for key, new_value in updates.items():
        if not isinstance(new_value, str):
            raise LunaConfigError(f"Replacement for {key} must be a string")
        if new_value == current_values[key]:
            continue
        replacements.append((parsed.value_spans[key], _encode_embedded_json_string(new_value)))

    edited = html
    for span, replacement in sorted(replacements, key=lambda item: item[0].start, reverse=True):
        edited = f"{edited[:span.start]}{replacement}{edited[span.end:]}"

    verified = parse_luna_config(edited)
    verified_values = {
        APPLICATION_NAME: verified.application_name,
        IOS_LINK: verified.ios_link,
        ANDROID_LINK: verified.android_link,
    }
    for key in EDITABLE_KEYS:
        expected = updates.get(key, current_values[key])
        if verified_values[key] != expected:
            raise LunaConfigError(f"Post-edit verification failed for {key}")
    return edited


def _find_environment_script(html: str) -> tuple[str, int, int]:
    matches: list[tuple[str, int, int]] = []
    search_offset = 0
    lower_html = html.lower()
    while True:
        opening = _SCRIPT_OPEN.search(html, search_offset)
        if opening is None:
            break
        closing_start = lower_html.find("</script", opening.end())
        if closing_start < 0:
            raise LunaConfigError("HTML contains an unclosed <script> element")
        closing_end = lower_html.find(">", closing_start)
        if closing_end < 0:
            raise LunaConfigError("HTML contains an unclosed </script> tag")
        body = html[opening.end() : closing_start]
        mask = _code_mask(body)
        for assignment in _ENVIRONMENT_ASSIGNMENT.finditer(mask):
            matches.append((body, opening.end(), assignment.end()))
        search_offset = closing_end + 1

    if len(matches) != 1:
        raise LunaConfigError(
            "Expected exactly one window.$environment assignment in a script; "
            f"found {len(matches)}"
        )
    return matches[0]


def _code_mask(text: str) -> str:
    """Mask strings/comments with spaces while preserving offsets and code punctuation."""
    characters = list(text)
    index = 0
    while index < len(text):
        character = text[index]
        if character in {'"', "'", "`"}:
            quote = character
            characters[index] = " "
            index += 1
            while index < len(text):
                current = text[index]
                characters[index] = "\n" if current == "\n" else " "
                if current == "\\":
                    index += 1
                    if index < len(text):
                        characters[index] = "\n" if text[index] == "\n" else " "
                        index += 1
                    continue
                index += 1
                if current == quote:
                    break
            continue
        if text.startswith("//", index):
            while index < len(text) and text[index] not in "\r\n":
                characters[index] = " "
                index += 1
            continue
        if text.startswith("/*", index):
            characters[index] = characters[index + 1] = " "
            index += 2
            while index < len(text) and not text.startswith("*/", index):
                characters[index] = "\n" if text[index] == "\n" else " "
                index += 1
            if index < len(text):
                characters[index] = characters[index + 1] = " "
                index += 2
            continue
        index += 1
    return "".join(characters)


def _skip_mask_whitespace(mask: str, index: int) -> int:
    while index < len(mask) and mask[index].isspace():
        index += 1
    return index


def _find_matching(mask: str, opening_index: int, opening: str, closing: str) -> int:
    depth = 0
    for index in range(opening_index, len(mask)):
        if mask[index] == opening:
            depth += 1
        elif mask[index] == closing:
            depth -= 1
            if depth == 0:
                return index
    raise LunaConfigError(f"Unclosed {opening!r} starting at offset {opening_index}")


def _is_direct_object_member(mask: str, object_open: int, candidate: int) -> bool:
    depth = 1
    for character in mask[object_open + 1 : candidate]:
        if character == "{":
            depth += 1
        elif character == "}":
            depth -= 1
    return depth == 1


def _parse_top_level_properties(
    text: str,
    object_open: int,
    object_close: int,
) -> tuple[dict[str, str], dict[str, TextSpan]]:
    values: dict[str, str] = {}
    spans: dict[str, TextSpan] = {}
    index = object_open + 1
    while True:
        index = _skip_trivia(text, index, object_close)
        while index < object_close and text[index] == ",":
            index = _skip_trivia(text, index + 1, object_close)
        if index >= object_close:
            break

        key, index = _parse_property_key(text, index, object_close)
        index = _skip_trivia(text, index, object_close)
        if index >= object_close or text[index] != ":":
            raise LunaConfigError(f"Expected ':' after property {key!r}")
        value_start = _skip_trivia(text, index + 1, object_close)
        value_end = _scan_value_end(text, value_start, object_close)

        if key in EDITABLE_KEYS:
            if key in values:
                raise LunaConfigError(f"Duplicate Luna package config property: {key}")
            if value_start >= value_end or text[value_start] != '"':
                raise LunaConfigError(f"Luna package config property {key} must be a JSON string")
            value, token_end = _parse_json_string(text, value_start, value_end)
            remainder = _skip_trivia(text, token_end, value_end)
            if remainder != value_end:
                raise LunaConfigError(f"Unexpected expression after string value for {key}")
            values[key] = value
            spans[key] = TextSpan(value_start, token_end)

        index = value_end
        if index < object_close and text[index] == ",":
            index += 1
    return values, spans


def _parse_property_key(text: str, index: int, limit: int) -> tuple[str, int]:
    if text[index] == '"':
        return _parse_json_string(text, index, limit)
    match = _IDENTIFIER.match(text, index, limit)
    if match is None:
        raise LunaConfigError(f"Invalid object property at offset {index}")
    return match.group(0), match.end()


def _parse_json_string(text: str, start: int, limit: int) -> tuple[str, int]:
    index = start + 1
    escaped = False
    while index < limit:
        character = text[index]
        if escaped:
            escaped = False
        elif character == "\\":
            escaped = True
        elif character == '"':
            token = text[start : index + 1]
            try:
                value = json.loads(token)
            except (json.JSONDecodeError, UnicodeDecodeError) as error:
                raise LunaConfigError(f"Invalid JSON string at offset {start}: {error}") from error
            if not isinstance(value, str):
                raise LunaConfigError(f"Expected string at offset {start}")
            return value, index + 1
        index += 1
    raise LunaConfigError(f"Unclosed JSON string at offset {start}")


def _skip_trivia(text: str, index: int, limit: int) -> int:
    while index < limit:
        if text[index].isspace():
            index += 1
        elif text.startswith("//", index):
            newline = text.find("\n", index + 2, limit)
            index = limit if newline < 0 else newline + 1
        elif text.startswith("/*", index):
            closing = text.find("*/", index + 2, limit)
            if closing < 0:
                raise LunaConfigError(f"Unclosed block comment at offset {index}")
            index = closing + 2
        else:
            break
    return index


def _scan_value_end(text: str, start: int, object_close: int) -> int:
    index = start
    stack: list[str] = []
    pairs = {"{": "}", "[": "]", "(": ")"}
    while index < object_close:
        character = text[index]
        if character in {'"', "'", "`"}:
            index = _scan_quoted_literal(text, index, object_close)
            continue
        if text.startswith("//", index):
            newline = text.find("\n", index + 2, object_close)
            index = object_close if newline < 0 else newline + 1
            continue
        if text.startswith("/*", index):
            closing = text.find("*/", index + 2, object_close)
            if closing < 0:
                raise LunaConfigError(f"Unclosed block comment at offset {index}")
            index = closing + 2
            continue
        if character in pairs:
            stack.append(pairs[character])
        elif character in "}])":
            if not stack or stack[-1] != character:
                raise LunaConfigError(f"Unbalanced value expression at offset {index}")
            stack.pop()
        elif character == "," and not stack:
            return index
        index += 1
    if stack:
        raise LunaConfigError(f"Unclosed value expression at offset {start}")
    return object_close


def _scan_quoted_literal(text: str, start: int, limit: int) -> int:
    quote = text[start]
    index = start + 1
    while index < limit:
        if text[index] == "\\":
            index += 2
            continue
        if text[index] == quote:
            return index + 1
        index += 1
    raise LunaConfigError(f"Unclosed quoted literal at offset {start}")


def _encode_embedded_json_string(value: str) -> str:
    encoded = json.dumps(value, ensure_ascii=False, separators=(",", ":"))
    return (
        encoded.replace("<", "\\u003c")
        .replace(">", "\\u003e")
        .replace("&", "\\u0026")
        .replace("\u2028", "\\u2028")
        .replace("\u2029", "\\u2029")
    )
