"""Ingest job handler — full pipeline: CHUNK → EXTRACT → ALIGN → PLAN → APPLY → PROJECT."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from uuid import uuid4

import asyncpg
import structlog

from packages.core.pipeline.chunker import chunk_content, PIPELINE_VERSION
from packages.core.pipeline.extractor import extract_entities_and_relations
from packages.core.pipeline.aligner import align_entity, AlignmentResult
from packages.core.pipeline.patch_planner import PatchPlan, PatchItemAction
from packages.core.pipeline.provenance import ProvenanceTracker
from packages.core.scheduler.job_queue import update_job_status, update_step
from packages.core.scheduler.job_runner import INGEST_STEPS
from packages.llm.client import LLMClient

logger = structlog.get_logger()


async def run(pool: asyncpg.Pool, job: dict, cfg: dict):
    """Run full ingest pipeline for an episode."""
    job_id = job["id"]
    episode_id = job.get("episode_id")
    graph_space_id = job["graph_space_id"]

    logger.info("ingest_job.start", job_id=str(job_id), episode_id=str(episode_id))
    await update_job_status(pool, job_id, "running")

    # Fetch episode content
    content = ""
    if episode_id:
        async with pool.acquire() as conn:
            row = await conn.fetchrow("SELECT content FROM episodes WHERE id = $1", episode_id)
            if row:
                content = row["content"]

    if not content:
        await update_job_status(pool, job_id, "failed", error_message="Empty episode content")
        return

    llm = LLMClient(cfg)
    provenance = ProvenanceTracker(pool, graph_space_id, job_id)
    plan = PatchPlan(graph_space_id, episode_id)

    try:
        # ── Step 1: CHUNK ─────────────────────────────────
        await update_step(pool, job_id, "CHUNK", "running")
        chunks = chunk_content(content)
        logger.info("ingest_job.chunked", chunks=len(chunks))
        await update_step(pool, job_id, "CHUNK", "completed", progress=1.0)

        # ── Step 2: EXTRACT ───────────────────────────────
        await update_step(pool, job_id, "EXTRACT", "running")
        all_entities = []
        all_relations = []

        for i, chunk in enumerate(chunks):
            progress = (i + 1) / len(chunks)
            await update_step(pool, job_id, "EXTRACT", "running", progress=progress * 0.8)

            result = await extract_entities_and_relations(llm, chunk.text)
            all_entities.extend(result.get("entities", []))
            all_relations.extend(result.get("relations", []))

            # Record provenance
            await provenance.record(
                model=llm.model, provider="api",
                request_summary=f"Extract entities/relations from chunk {i}",
                response_text=str(result),
            )

        # Deduplicate entities by name
        seen_names = {}
        for e in all_entities:
            name = e.get("name", "")
            if name not in seen_names:
                seen_names[name] = e

        unique_entities = list(seen_names.values())
        logger.info("ingest_job.extracted", entities=len(unique_entities), relations=len(all_relations))
        await update_step(pool, job_id, "EXTRACT", "completed", progress=1.0)

        # ── Step 3: ALIGN ─────────────────────────────────
        await update_step(pool, job_id, "ALIGN", "running")

        # Fetch existing entities for alignment
        existing_entities = await _fetch_existing_entities(pool, graph_space_id)

        for i, entity in enumerate(unique_entities):
            progress = (i + 1) / max(len(unique_entities), 1)
            await update_step(pool, job_id, "ALIGN", "running", progress=progress * 0.9)

            # Filter candidates by name similarity
            candidates = _filter_candidates(entity.get("name", ""), existing_entities)

            alignment = await align_entity(
                llm, entity.get("name", ""), entity.get("content", ""), candidates,
            )

            if alignment.action == "create_new":
                plan.add_create_entity(
                    name=entity.get("name", ""),
                    content=entity.get("content", ""),
                    source=str(episode_id),
                )
            elif alignment.action == "merge":
                plan.add_update_entity(
                    family_id=alignment.matched_family_id,
                    new_content=entity.get("content", ""),
                    reason=alignment.reason,
                )
            elif alignment.action == "create_relation" and alignment.relation_content:
                plan.add_create_relation(
                    entity1_family_id=alignment.matched_family_id,
                    entity2_family_id=alignment.matched_family_id,
                    content=alignment.relation_content,
                )

        await update_step(pool, job_id, "ALIGN", "completed", progress=1.0)

        # ── Step 4: PLAN ──────────────────────────────────
        await update_step(pool, job_id, "PLAN", "running")

        if plan.is_empty:
            logger.info("ingest_job.no_changes")
            # Skip remaining steps
            for step_name, _ in [("APPLY", 1.0), ("PROJECT", 1.0)]:
                await update_step(pool, job_id, step_name, "skipped")
            await update_job_status(pool, job_id, "completed")
            return

        # Save patch to DB
        patch = plan.to_patch(job_id)
        await _save_patch(pool, patch)

        logger.info("ingest_job.patch_planned", patch_id=str(patch.id), **plan.summary())
        await update_step(pool, job_id, "PLAN", "completed", progress=1.0)

        # ── Step 5: APPLY ─────────────────────────────────
        await update_step(pool, job_id, "APPLY", "running")
        await _apply_patch_items(pool, patch)
        await update_step(pool, job_id, "APPLY", "completed", progress=1.0)

        # ── Step 6: PROJECT ───────────────────────────────
        await update_step(pool, job_id, "PROJECT", "running")
        # Phase 4: Project to Neo4j + pgvector
        await update_step(pool, job_id, "PROJECT", "completed", progress=1.0)

        await update_job_status(pool, job_id, "completed")
        logger.info("ingest_job.done", job_id=str(job_id))

    except Exception as e:
        logger.error("ingest_job.failed", job_id=str(job_id), error=str(e))
        await update_job_status(pool, job_id, "failed", error_message=str(e))


async def _fetch_existing_entities(pool: asyncpg.Pool, graph_space_id) -> list[dict]:
    """Fetch current entity versions for alignment."""
    async with pool.acquire() as conn:
        rows = await conn.fetch(
            """SELECT ef.id as family_id, ef.name, ev.content
               FROM entity_families ef
               JOIN entity_versions ev ON ev.family_id = ef.id
               WHERE ef.graph_space_id = $1
               AND ev.valid_to IS NULL
               ORDER BY ev.created_at DESC""",
            graph_space_id,
        )
        return [dict(r) for r in rows]


def _filter_candidates(name: str, existing: list[dict], top_k: int = 10) -> list[dict]:
    """Simple name-based candidate filtering."""
    name_lower = name.lower()
    scored = []
    for e in existing:
        score = 0.0
        e_name = e["name"].lower()
        if e_name == name_lower:
            score = 1.0
        elif name_lower in e_name or e_name in name_lower:
            score = 0.6
        elif any(c in e_name for c in name_lower.split() if len(c) > 1):
            score = 0.3
        if score > 0:
            scored.append((e, score))

    scored.sort(key=lambda x: x[1], reverse=True)
    return [s[0] for s in scored[:top_k]]


async def _save_patch(pool: asyncpg.Pool, patch) -> None:
    """Save a patch and its items to DB."""
    async with pool.acquire() as conn:
        async with conn.transaction():
            await conn.execute(
                """INSERT INTO patches (id, graph_space_id, episode_id, job_id, status)
                   VALUES ($1, $2, $3, $4, $5)""",
                patch.id, patch.graph_space_id, patch.episode_id, patch.job_id, "pending",
            )
            for item in patch.items:
                await conn.execute(
                    """INSERT INTO patch_items
                       (id, patch_id, seq_no, action, target_family_id,
                        payload, diff_summary, reasoning)
                       VALUES ($1, $2, $3, $4, $5, $6, $7, $8)""",
                    item.id, item.patch_id, item.seq_no, item.action.value,
                    item.target_family_id,
                    json.dumps(item.payload, default=str),
                    item.diff_summary, item.reasoning,
                )


async def _apply_patch_items(pool: asyncpg.Pool, patch) -> None:
    """Apply patch items atomically."""
    async with pool.acquire() as conn:
        async with conn.transaction():
            for item in patch.items:
                action = item.action.value
                payload = item.payload if isinstance(item.payload, dict) else json.loads(item.payload)

                if action == "create_entity":
                    family_id = uuid4()
                    version_id = uuid4()
                    now = datetime.now(timezone.utc)

                    await conn.execute(
                        """INSERT INTO entity_families (id, graph_space_id, name)
                           VALUES ($1, $2, $3)""",
                        family_id, patch.graph_space_id, payload.get("name", ""),
                    )
                    await conn.execute(
                        """INSERT INTO entity_versions
                           (id, family_id, version_no, content, source_document, event_time)
                           VALUES ($1, $2, 1, $3, $4, $5)""",
                        version_id, family_id, payload.get("content", ""),
                        payload.get("source", ""), now,
                    )

                elif action == "update_entity":
                    target_id = item.target_family_id
                    if target_id:
                        # Get current max version
                        max_v = await conn.fetchval(
                            "SELECT COALESCE(MAX(version_no), 0) FROM entity_versions WHERE family_id = $1",
                            target_id,
                        )
                        version_id = uuid4()
                        await conn.execute(
                            """INSERT INTO entity_versions
                               (id, family_id, version_no, content, source_document, event_time)
                               VALUES ($1, $2, $3, $4, $5, $6)""",
                            version_id, target_id, max_v + 1,
                            payload.get("content", ""),
                            payload.get("source", ""),
                            datetime.now(timezone.utc),
                        )

            # Mark patch as applied
            await conn.execute(
                "UPDATE patches SET status = 'applied', applied_at = $2 WHERE id = $1",
                patch.id, datetime.now(timezone.utc),
            )
