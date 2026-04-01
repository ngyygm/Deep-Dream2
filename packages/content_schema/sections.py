"""Section-level Markdown content diff and merge."""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field


@dataclass
class Section:
    key: str
    content: str
    hash: str = ""

    def __post_init__(self):
        if not self.hash:
            self.hash = hashlib.sha256(self.content.encode()).hexdigest()[:16]


SECTION_RE = re.compile(r"^##\s+(.+)$", re.MULTILINE)


def parse_sections(markdown: str) -> list[Section]:
    """Parse markdown into named sections based on ## headings."""
    parts = SECTION_RE.split(markdown)
    if len(parts) < 2:
        # No headings — single unnamed section
        return [Section(key="main", content=markdown.strip())]

    sections = []
    # parts[0] is content before first heading (intro)
    if parts[0].strip():
        sections.append(Section(key="_intro", content=parts[0].strip()))

    # pairs of (heading, content)
    for i in range(1, len(parts), 2):
        heading = parts[i].strip()
        content = parts[i + 1].strip() if i + 1 < len(parts) else ""
        sections.append(Section(key=heading, content=content))

    return sections


def diff_sections(old_sections: list[Section], new_sections: list[Section]) -> list[dict]:
    """Compare two lists of sections, producing a diff."""
    old_map = {s.key: s for s in old_sections}
    new_map = {s.key: s for s in new_sections}

    diffs = []
    for key in new_map:
        new_sec = new_map[key]
        old_sec = old_map.get(key)
        if old_sec is None:
            diffs.append({"key": key, "change": "added", "content": new_sec.content})
        elif old_sec.hash != new_sec.hash:
            diffs.append({"key": key, "change": "modified", "old": old_sec.content, "new": new_sec.content})

    for key in old_map:
        if key not in new_map:
            diffs.append({"key": key, "change": "removed"})

    return diffs
