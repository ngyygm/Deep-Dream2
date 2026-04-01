"""Unit tests for content schema sections."""

from packages.content_schema.sections import parse_sections, diff_sections, Section


def test_parse_sections_no_headings():
    sections = parse_sections("Just plain text")
    assert len(sections) == 1
    assert sections[0].key == "main"


def test_parse_sections_with_headings():
    md = """## Summary
This is a summary.

## Details
These are details.
"""
    sections = parse_sections(md)
    assert len(sections) == 2
    assert sections[0].key == "Summary"
    assert sections[1].key == "Details"


def test_diff_sections_added():
    old = [Section(key="a", content="hello")]
    new = [Section(key="a", content="hello"), Section(key="b", content="world")]
    diffs = diff_sections(old, new)
    assert len(diffs) == 1
    assert diffs[0]["key"] == "b"
    assert diffs[0]["change"] == "added"


def test_diff_sections_modified():
    old = [Section(key="a", content="hello")]
    new = [Section(key="a", content="world")]
    diffs = diff_sections(old, new)
    assert len(diffs) == 1
    assert diffs[0]["change"] == "modified"


def test_diff_sections_removed():
    old = [Section(key="a", content="hello"), Section(key="b", content="world")]
    new = [Section(key="a", content="hello")]
    diffs = diff_sections(old, new)
    assert len(diffs) == 1
    assert diffs[0]["key"] == "b"
    assert diffs[0]["change"] == "removed"
