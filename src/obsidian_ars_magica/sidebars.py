# SPDX-License-Identifier: MIT
"""Shared utilities for recognizing, unwrapping, and formatting sidebar notes."""

import re
from dataclasses import dataclass

from obsidian_ars_magica.formatters import dump_frontmatter, sanitize_filename
from obsidian_ars_magica.models import SidebarEntry

_HTML_COMMENT_OR_ANCHOR_RE = re.compile(r"<!--.*?-->|<a\b[^>]*>.*?</a>", re.DOTALL)
_WIKILINK_RE = re.compile(r"\[\[[^\]|]+\|([^\]]+)\]\]|\[\[([^\]]+)\]\]")
_MD_LINK_RE = re.compile(r"\[([^\]]+)\]\([^)]+\)")

PAGE_MARKER_LINE_RE = re.compile(r"^\s*(?:<!--.*?-->\s*|<a\b[^>]*>\s*</a>\s*)+$")
SIDEBAR_HEADING_RE = re.compile(r"^>\s*#{3,5}\s+(.*\S)\s*$")
GENERIC_SIDEBAR_TITLES: frozenset[str] = frozenset({"example", "examples", "note", "notes"})
SIDEBAR_STOPWORDS: frozenset[str] = frozenset(
    {
        "a",
        "an",
        "the",
        "of",
        "in",
        "on",
        "for",
        "and",
        "or",
        "to",
        "with",
        "how",
        "works",
        "work",
        "sample",
        "example",
        "examples",
        "note",
        "notes",
        "possible",
        "character",
        "characters",
        "ability",
        "abilities",
        "virtue",
        "virtues",
        "flaw",
        "flaws",
    }
)


@dataclass
class RawSidebar:
    """Intermediate blockquote sidebar extracted during section parsing."""

    raw_text: str
    title: str
    headings: list[str]
    source_line: int
    section_category: str  # e.g. "Virtue", "Flaw", or "Ability"
    after_entry_index: int
    preceded_by_page_break: bool


def normalize_plain_text(text: str) -> str:
    """Strip markup/links and normalize typography for reliable matching."""
    cleaned = _HTML_COMMENT_OR_ANCHOR_RE.sub(" ", text)
    cleaned = _WIKILINK_RE.sub(lambda m: m.group(1) or m.group(2) or "", cleaned)
    cleaned = _MD_LINK_RE.sub(r"\1", cleaned)
    cleaned = cleaned.replace("\u2019", "'").replace("\u2018", "'")
    cleaned = cleaned.replace("\u201c", '"').replace("\u201d", '"')
    cleaned = cleaned.replace("\u2014", "—").replace("\u2013", "–")
    return cleaned


def singularize_word(word: str) -> str:
    """Apply lightweight English singularization for sidebar topic matching."""
    low = word.lower()
    if low == "foci":
        return "focus"
    if len(low) > 4 and low.endswith("ies"):
        return low[:-3] + "y"
    if len(low) > 3 and low.endswith("s") and not low.endswith(("ss", "us", "is")):
        return low[:-1]
    return low


def significant_tokens(text: str) -> set[str]:
    """Extract normalized, non-stopword topic tokens from prose or headings."""
    tokens: set[str] = set()
    for raw_tok in re.findall(r"[A-Za-z0-9']+", normalize_plain_text(text).lower()):
        cleaned = raw_tok.strip("'")
        if len(cleaned) <= 1 or cleaned in SIDEBAR_STOPWORDS:
            continue
        singular = singularize_word(cleaned)
        if singular not in SIDEBAR_STOPWORDS:
            tokens.add(singular)
    return tokens


def entry_match_names(entry_name: str) -> list[str]:
    """Return canonical name variants (full and placeholder-stripped core) for matching."""
    names = [entry_name.strip()]
    stripped = re.sub(r"\([^)]*\)", "", entry_name).strip()
    stripped = re.sub(r"\s+", " ", stripped)
    if (
        stripped
        and stripped != entry_name
        and len(stripped) >= 4
        and stripped.lower() not in SIDEBAR_STOPWORDS
    ):
        names.append(stripped)
    return names


def contains_phrase(text: str, phrase: str) -> bool:
    """Check whether phrase appears in text on word boundaries (case-insensitive)."""
    if not phrase:
        return False
    return bool(re.search(r"(?<!\w)" + re.escape(phrase) + r"(?!\w)", text, re.IGNORECASE))


def heading_matches_entry(heading: str, entry_name: str) -> bool:
    """Return True if a sidebar heading explicitly names or matches an entry."""
    for candidate in entry_match_names(entry_name):
        if contains_phrase(heading, candidate):
            return True

    # Token-level singularized match (e.g. "Sample Major Magical Foci" <-> "Major Magical Focus")
    heading_tokens = significant_tokens(heading)
    if not heading_tokens:
        return False
    for candidate in entry_match_names(entry_name):
        cand_tokens = significant_tokens(candidate)
        if cand_tokens and cand_tokens <= heading_tokens:
            return True
    return False


def is_section_end_marker(lines: list[str], idx: int, end_line_idx: int) -> bool:
    """Return True if a horizontal rule '---' marks the end of a chapter section.

    Matches '---' followed (after optional blank lines and page-anchor comments) by
    either a chapter-end blockquote epigraph or the end of the section.
    """
    if lines[idx].strip() != "---":
        return False
    probe = idx + 1
    while probe < end_line_idx:
        stripped = lines[probe].strip()
        if not stripped or PAGE_MARKER_LINE_RE.match(stripped):
            probe += 1
            continue
        return lines[probe].startswith(">")
    return True


def strip_trailing_page_markers(buf: list[str]) -> bool:
    """Pop trailing blank lines and page-marker comments from buf.

    Returns True if at least one page-marker comment was removed.
    """
    saw_page_break = False
    while buf:
        stripped = buf[-1].strip()
        if not stripped:
            buf.pop()
        elif PAGE_MARKER_LINE_RE.match(stripped):
            saw_page_break = True
            buf.pop()
        else:
            break
    return saw_page_break


def split_entry_and_sidebars(
    body_lines: list[str],
    body_start_line_no: int,
    section_category: str,
    entry_index: int,
) -> tuple[str, list[RawSidebar]]:
    """Separate entry prose from any titled blockquote sidebars in body_lines.

    Handles both trailing sidebars (after an entry's prose) and mid-entry sidebars
    (such as tables appearing between paragraphs of an Ability), preserving clean
    paragraph breaks when prose resumes after a removed sidebar.
    """
    prose_lines: list[str] = []
    sidebars: list[RawSidebar] = []
    idx = 0
    n = len(body_lines)
    inherited_page_break = False
    just_extracted_sidebar = False

    while idx < n:
        if body_lines[idx].startswith(">"):
            block_start = idx
            while idx < n and body_lines[idx].startswith(">"):
                idx += 1
            block_lines = body_lines[block_start:idx]

            headings = [
                m.group(1).strip()
                for line in block_lines
                if (m := SIDEBAR_HEADING_RE.match(line))
            ]
            if headings:
                saw_page_break = strip_trailing_page_markers(prose_lines)
                preceded_by_page_break = saw_page_break or inherited_page_break
                inherited_page_break = preceded_by_page_break
                just_extracted_sidebar = True

                raw_text = "".join(block_lines).strip()
                sidebars.append(
                    RawSidebar(
                        raw_text=raw_text,
                        title=headings[0],
                        headings=headings,
                        source_line=body_start_line_no + block_start,
                        section_category=section_category,
                        after_entry_index=entry_index,
                        preceded_by_page_break=preceded_by_page_break,
                    )
                )
            else:
                # Untitled blockquote (not a sidebar): keep inline in prose
                if just_extracted_sidebar and prose_lines:
                    prose_lines.append("\n")
                inherited_page_break = False
                just_extracted_sidebar = False
                prose_lines.extend(block_lines)
        else:
            line = body_lines[idx]
            stripped = line.strip()
            if just_extracted_sidebar and (not stripped or PAGE_MARKER_LINE_RE.match(stripped)):
                if PAGE_MARKER_LINE_RE.match(stripped):
                    inherited_page_break = True
            else:
                if just_extracted_sidebar and prose_lines:
                    prose_lines.append("\n")
                inherited_page_break = False
                just_extracted_sidebar = False
                prose_lines.append(line)
            idx += 1

    if sidebars:
        strip_trailing_page_markers(prose_lines)

    return "".join(prose_lines).strip(), sidebars


def unwrap_sidebar_markdown(raw_blockquote: str, title: str) -> str:
    """Convert a blockquote sidebar into standalone note markdown body text."""
    unquoted: list[str] = []
    removed_title = False
    for line in raw_blockquote.splitlines():
        if line.startswith("> "):
            content = line[2:]
        elif line.startswith(">"):
            content = line[1:]
        else:
            content = line

        # Drop the leading heading matching the note's H1 title
        if not removed_title:
            m = re.match(r"^#{3,5}\s+(.*\S)\s*$", content)
            if m and m.group(1).strip() == title:
                removed_title = True
                continue

        # Normalize inner sidebar headings (#### / ##### -> ##)
        m_sub = re.match(r"^#{4,5}\s+(.*\S)\s*$", content)
        if m_sub:
            content = f"## {m_sub.group(1).strip()}"

        unquoted.append(content)

    return "\n".join(unquoted).strip()


def make_unique_sidebar_name(base_name: str, used_filenames: set[str]) -> str:
    """Return a sidebar note name whose sanitized filename does not collide with used_filenames."""
    candidate = base_name.strip()
    filename = sanitize_filename(candidate)
    if filename not in used_filenames:
        used_filenames.add(filename)
        return candidate

    counter = 2
    while True:
        numbered = f"{candidate} {counter}"
        filename = sanitize_filename(numbered)
        if filename not in used_filenames:
            used_filenames.add(filename)
            return numbered
        counter += 1


def format_related_sidebars_footer(sidebar_links: list[str]) -> str:
    """Format a clickable Related Sidebar(s) markdown footer line."""
    if not sidebar_links:
        return ""
    label = "Related Sidebar" if len(sidebar_links) == 1 else "Related Sidebars"
    return f"**{label}:** {', '.join(sidebar_links)}"


def format_sidebar_frontmatter(sidebar: SidebarEntry) -> str:
    """Format the YAML frontmatter for a standalone sidebar note."""
    return dump_frontmatter(
        {
            "name": sidebar.name,
            "category": sidebar.category,
            "related": sidebar.related_links,
            "aliases": sidebar.aliases,
            "tags": sidebar.tags,
        }
    )


def format_sidebar_markdown(sidebar: SidebarEntry) -> str:
    """Format full markdown document for a standalone sidebar note."""
    frontmatter = format_sidebar_frontmatter(sidebar)
    body_text = sidebar.body.strip()
    parts = [frontmatter, f"# {sidebar.name}", body_text]
    if sidebar.related_links:
        related_lines = "\n".join(f"- {link}" for link in sidebar.related_links)
        parts.append(f"## Related\n\n{related_lines}")
    return "\n\n".join(parts) + "\n"


__all__ = [
    "GENERIC_SIDEBAR_TITLES",
    "PAGE_MARKER_LINE_RE",
    "SIDEBAR_HEADING_RE",
    "SIDEBAR_STOPWORDS",
    "RawSidebar",
    "contains_phrase",
    "entry_match_names",
    "format_related_sidebars_footer",
    "format_sidebar_frontmatter",
    "format_sidebar_markdown",
    "heading_matches_entry",
    "is_section_end_marker",
    "make_unique_sidebar_name",
    "normalize_plain_text",
    "significant_tokens",
    "singularize_word",
    "split_entry_and_sidebars",
    "strip_trailing_page_markers",
    "unwrap_sidebar_markdown",
]
