"""Deterministic sliding window chunker.

Given content + pipeline_version, always produces the same chunk list.
This ensures replay produces identical results.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass

PIPELINE_VERSION = 1


@dataclass
class Chunk:
    index: int
    text: str
    start: int
    end: int
    content_hash: str

    @staticmethod
    def compute_hash(index: int, text: str, pipeline_version: int) -> str:
        """Deterministic hash: (index, text, pipeline_version) → hash."""
        raw = f"{pipeline_version}:{index}:{text}"
        return hashlib.sha256(raw.encode()).hexdigest()[:16]


def chunk_content(
    content: str,
    window_size: int = 1000,
    overlap: int = 200,
    pipeline_version: int = PIPELINE_VERSION,
) -> list[Chunk]:
    """Split content into overlapping chunks deterministically.

    The output depends only on:
      - content text
      - window_size
      - overlap
      - pipeline_version

    Changing any of these produces different chunks (and thus different hashes).
    """
    if not content:
        return []

    if len(content) <= window_size:
        return [
            Chunk(
                index=0,
                text=content,
                start=0,
                end=len(content),
                content_hash=Chunk.compute_hash(0, content, pipeline_version),
            )
        ]

    chunks = []
    step = window_size - overlap
    index = 0
    pos = 0

    while pos < len(content):
        end = min(pos + window_size, len(content))
        text = content[pos:end]
        chunks.append(
            Chunk(
                index=index,
                text=text,
                start=pos,
                end=end,
                content_hash=Chunk.compute_hash(index, text, pipeline_version),
            )
        )
        index += 1
        pos += step
        if end == len(content):
            break

    return chunks
