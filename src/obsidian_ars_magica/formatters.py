# SPDX-License-Identifier: MIT
"""Formatting utilities for Obsidian notes and YAML frontmatter."""

import re
from pathlib import PurePosixPath
from typing import Any
from urllib.parse import unquote

SOURCES_FOLDER = "sources"

_MARKDOWN_LINK_RE = re.compile(
    r"(?<!!)\[([^\]]+)\]\((<[^>]+>|[^)\s]+(?:\([^)]*\)[^)\s]*)*)\)"
)
_URI_SCHEME_RE = re.compile(r"^[a-zA-Z][a-zA-Z0-9+.-]*:")


def _strip_md_suffix(name: str) -> str:
    """Remove a trailing .md extension (case-insensitive) without altering other dots."""
    return name[:-3] if name.lower().endswith(".md") else name


def rewrite_local_links(
    text: str,
    source_stem: str | None = None,
    sources_folder: str = SOURCES_FOLDER,
) -> str:
    """Rewrite local Markdown links to Obsidian wikilinks targeting files in sources/.

    Handles two forms of local Markdown links:
    - Same-file anchor links (``[label](#anchor)``): rewritten to
      ``[[sources/<source_stem>#anchor|label]]`` when ``source_stem`` is provided.
    - Relative ``.md`` file links (``[label](<Other Book.md#anchor>)`` or
      ``[label](Other%20Book.md#anchor)``): rewritten to
      ``[[sources/Other Book#anchor|label]]`` (or without ``#anchor`` if none).

    External URLs (http/https/mailto/etc.), image embeds (``![...](...)``),
    existing wikilinks (``[[...]]``), and non-Markdown relative paths are left unchanged.
    """
    folder = sources_folder.strip("/")
    normalized_source = _strip_md_suffix(source_stem) if source_stem else None

    def _format_wikilink(target: str, label: str) -> str:
        if label == target:
            return f"[[{target}]]"
        return f"[[{target}|{label}]]"

    def _replace(match: re.Match[str]) -> str:
        label = match.group(1)
        raw_target = match.group(2)

        is_angle_bracketed = raw_target.startswith("<") and raw_target.endswith(">")
        inner = raw_target[1:-1].strip() if is_angle_bracketed else raw_target.strip()

        if not inner or _URI_SCHEME_RE.match(inner):
            return match.group(0)

        # Same-file anchor link: [label](#anchor)
        if inner.startswith("#"):
            if len(inner) <= 1 or not normalized_source:
                return match.group(0)
            note_path = f"{folder}/{normalized_source}" if folder else normalized_source
            return _format_wikilink(f"{note_path}{inner}", label)

        # Cross-book local Markdown link: [label](<Book.md#anchor>) or [label](Book.md)
        if "#" in inner:
            file_part, anchor_part = inner.split("#", 1)
            fragment = f"#{anchor_part}" if anchor_part else ""
        else:
            file_part = inner
            fragment = ""

        decoded_file = file_part if is_angle_bracketed else unquote(file_part)
        filename = PurePosixPath(decoded_file.replace("\\", "/")).name
        if not filename.lower().endswith(".md"):
            return match.group(0)

        target_stem = _strip_md_suffix(filename)
        note_path = f"{folder}/{target_stem}" if folder else target_stem
        return _format_wikilink(f"{note_path}{fragment}", label)

    return _MARKDOWN_LINK_RE.sub(_replace, text)


def yaml_quote(value: str) -> str:
    """Safely quote a string for YAML frontmatter."""
    escaped = value.replace("\\", "\\\\").replace('"', '\\"')
    return f'"{escaped}"'


def sanitize_filename(name: str) -> str:
    """Sanitize a name to a valid note filename with hyphens."""
    clean = re.sub(r"[^\w]+", "-", name, flags=re.UNICODE).strip("-")
    return f"{clean}.md"


def dump_frontmatter(metadata: dict[str, Any]) -> str:
    """Serialize a dictionary into standard Obsidian YAML frontmatter block.

    Args:
        metadata: Key-value mapping of frontmatter fields.

    Returns:
        String starting and ending with '---' lines.
    """
    lines = ["---"]

    for key, value in metadata.items():
        if isinstance(value, bool):
            lines.append(f"{key}: {'true' if value else 'false'}")
        elif isinstance(value, int):
            lines.append(f"{key}: {value}")
        elif isinstance(value, float):
            lines.append(f"{key}: {int(value) if value.is_integer() else value}")
        elif isinstance(value, str):
            lines.append(f"{key}: {yaml_quote(value)}")
        elif isinstance(value, (list, tuple)):
            if not value:
                lines.append(f"{key}: []")
            else:
                lines.append(f"{key}:")
                for item in value:
                    if isinstance(item, str):
                        lines.append(f"  - {yaml_quote(item)}")
                    elif isinstance(item, bool):
                        lines.append(f"  - {'true' if item else 'false'}")
                    elif isinstance(item, float):
                        lines.append(f"  - {int(item) if item.is_integer() else item}")
                    else:
                        lines.append(f"  - {item}")
        elif value is None:
            lines.append(f"{key}:")
        else:
            lines.append(f"{key}: {yaml_quote(str(value))}")

    lines.append("---")
    return "\n".join(lines)

