"""pgvector vector repository."""

from __future__ import annotations

from typing import Optional
from uuid import UUID

import asyncpg
import structlog

logger = structlog.get_logger()


class VectorRepo:
    """Vector storage and search using pgvector."""

    def __init__(self, pool: asyncpg.Pool):
        self.pool = pool

    async def upsert_embedding(
        self,
        family_id: UUID,
        embedding: list[float],
        entity_type: str = "entity",
    ) -> None:
        """Update the embedding for the current entity version."""
        async with self.pool.acquire() as conn:
            # Convert to bytes for pgvector binary format
            import struct
            import numpy as np

            vec_bytes = np.array(embedding, dtype=np.float32).tobytes()

            await conn.execute(
                """UPDATE entity_versions SET embedding = $2
                   WHERE family_id = $1
                   AND valid_to IS NULL""",
                family_id, vec_bytes,
            )

    async def search_similar(
        self,
        query_embedding: list[float],
        graph_space_id: UUID,
        top_k: int = 20,
        threshold: float = 0.5,
    ) -> list[dict]:
        """Search for similar entities using cosine distance."""
        import numpy as np

        vec_bytes = np.array(query_embedding, dtype=np.float32).tobytes()

        async with self.pool.acquire() as conn:
            rows = await conn.fetch(
                """SELECT ef.id as family_id, ef.name, ev.content, ev.summary,
                          1 - (ev.embedding <=> $1) as similarity
                   FROM entity_versions ev
                   JOIN entity_families ef ON ef.id = ev.family_id
                   WHERE ef.graph_space_id = $2
                   AND ev.valid_to IS NULL
                   AND ev.embedding IS NOT NULL
                   AND 1 - (ev.embedding <=> $1) > $3
                   ORDER BY ev.embedding <=> $1
                   LIMIT $4""",
                vec_bytes, graph_space_id, threshold, top_k,
            )
            return [dict(r) for r in rows]

    async def batch_upsert_embeddings(
        self,
        items: list[tuple[UUID, list[float]]],
    ) -> int:
        """Batch update embeddings for multiple entities."""
        import numpy as np

        count = 0
        async with self.pool.acquire() as conn:
            async with conn.transaction():
                for family_id, embedding in items:
                    vec_bytes = np.array(embedding, dtype=np.float32).tobytes()
                    await conn.execute(
                        """UPDATE entity_versions SET embedding = $2
                           WHERE family_id = $1 AND valid_to IS NULL""",
                        family_id, vec_bytes,
                    )
                    count += 1
        return count
