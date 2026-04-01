"""PostgreSQL entity repository."""

from __future__ import annotations

from typing import Optional
from uuid import UUID

import asyncpg
import structlog

logger = structlog.get_logger()


async def upsert_entity_family(
    conn: asyncpg.Connection,
    graph_space_id: UUID,
    name: str,
    canonical_name: str = "",
) -> UUID:
    """Insert entity family, returning existing ID if name conflict."""
    row = await conn.fetchrow(
        """INSERT INTO entity_families (id, graph_space_id, name, canonical_name)
           VALUES (gen_random_uuid(), $1, $2, $3)
           ON CONFLICT (graph_space_id, name) DO UPDATE SET name = EXCLUDED.name
           RETURNING id""",
        graph_space_id, name, canonical_name or name,
    )
    return row["id"]


async def create_entity_version(
    conn: asyncpg.Connection,
    family_id: UUID,
    version_no: int,
    content: str,
    *,
    source_document: str = "",
    confidence: float = 1.0,
) -> UUID:
    """Create a new entity version."""
    row = await conn.fetchrow(
        """INSERT INTO entity_versions (id, family_id, version_no, content, source_document, confidence)
           VALUES (gen_random_uuid(), $1, $2, $3, $4, $5)
           RETURNING id""",
        family_id, version_no, content, source_document, confidence,
    )
    return row["id"]


async def get_current_entity(conn: asyncpg.Connection, family_id: UUID) -> Optional[dict]:
    """Get the current (latest valid) version of an entity."""
    return await conn.fetchrow(
        """SELECT ef.*, ev.id as version_id, ev.version_no, ev.content, ev.summary,
                  ev.attributes, ev.confidence, ev.source_document
           FROM entity_families ef
           JOIN LATERAL (
               SELECT * FROM entity_versions
               WHERE family_id = ef.id AND valid_to IS NULL
               ORDER BY version_no DESC LIMIT 1
           ) ev ON true
           WHERE ef.id = $1""",
        family_id,
    )


async def search_entities_by_name(
    conn: asyncpg.Connection,
    graph_space_id: UUID,
    query: str,
    limit: int = 20,
) -> list[dict]:
    """Search entities by name pattern."""
    rows = await conn.fetch(
        """SELECT ef.id as family_id, ef.name, ev.content, ev.summary
           FROM entity_families ef
           JOIN LATERAL (
               SELECT content, summary FROM entity_versions
               WHERE family_id = ef.id AND valid_to IS NULL
               ORDER BY version_no DESC LIMIT 1
           ) ev ON true
           WHERE ef.graph_space_id = $1
           AND (ef.name ILIKE $2 OR ef.canonical_name ILIKE $2)
           LIMIT $3""",
        graph_space_id, f"%{query}%", limit,
    )
    return [dict(r) for r in rows]


async def list_entities(
    conn: asyncpg.Connection,
    graph_space_id: UUID,
    limit: int = 50,
    offset: int = 0,
) -> list[dict]:
    """List entities with their current version."""
    rows = await conn.fetch(
        """SELECT ef.id as family_id, ef.name, ef.canonical_name, ef.created_at,
                  ev.version_no, ev.content, ev.summary, ev.confidence
           FROM entity_families ef
           JOIN LATERAL (
               SELECT version_no, content, summary, confidence FROM entity_versions
               WHERE family_id = ef.id AND valid_to IS NULL
               ORDER BY version_no DESC LIMIT 1
           ) ev ON true
           WHERE ef.graph_space_id = $1
           ORDER BY ef.created_at DESC
           LIMIT $2 OFFSET $3""",
        graph_space_id, limit, offset,
    )
    return [dict(r) for r in rows]
