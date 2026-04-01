"""Neo4j graph projection repository — read-model projection."""

from __future__ import annotations

from typing import Any, Optional
from uuid import UUID

import structlog

logger = structlog.get_logger()


class GraphRepo:
    """Project current entity/relation versions to Neo4j for graph queries."""

    def __init__(self, driver):
        self.driver = driver

    async def upsert_entity_node(
        self,
        family_id: UUID,
        name: str,
        content: str,
        summary: str = "",
        graph_space_id: UUID | None = None,
    ) -> None:
        """UPSERT entity node (current version projection)."""
        query = """
        MERGE (e:Entity {family_id: $family_id})
        SET e.name = $name,
            e.content = $content,
            e.summary = $summary,
            e.graph_space_id = $graph_space_id,
            e.updated_at = datetime()
        """
        async with self.driver.session() as session:
            await session.run(query, {
                "family_id": str(family_id),
                "name": name,
                "content": content,
                "summary": summary,
                "graph_space_id": str(graph_space_id) if graph_space_id else None,
            })

    async def upsert_relation_edge(
        self,
        family_id: UUID,
        entity1_family_id: UUID,
        entity2_family_id: UUID,
        content: str,
        summary: str = "",
        graph_space_id: UUID | None = None,
    ) -> None:
        """UPSERT relation edge (undirected)."""
        query = """
        MATCH (e1:Entity {family_id: $e1_id})
        MATCH (e2:Entity {family_id: $e2_id})
        MERGE (e1)-[r:RELATES_TO {family_id: $family_id}]-(e2)
        SET r.content = $content,
            r.summary = $summary,
            r.graph_space_id = $graph_space_id,
            r.updated_at = datetime()
        """
        async with self.driver.session() as session:
            await session.run(query, {
                "family_id": str(family_id),
                "e1_id": str(entity1_family_id),
                "e2_id": str(entity2_family_id),
                "content": content,
                "summary": summary,
                "graph_space_id": str(graph_space_id) if graph_space_id else None,
            })

    async def get_subgraph(
        self,
        center_family_id: UUID,
        max_depth: int = 2,
        max_nodes: int = 50,
    ) -> dict:
        """BFS subgraph from center entity."""
        query = """
        MATCH path = (center:Entity {family_id: $center_id})-[:RELATES_TO*1..$max_depth]-(other:Entity)
        WITH DISTINCT other, relationships(path) as rels
        LIMIT $max_nodes
        RETURN other.family_id as family_id, other.name as name, other.content as content,
               [r in rels | {family_id: r.family_id, content: r.content}] as relations
        """
        async with self.driver.session() as session:
            result = await session.run(query, {
                "center_id": str(center_family_id),
                "max_depth": max_depth,
                "max_nodes": max_nodes,
            })
            nodes = []
            edges = []
            async for record in result:
                nodes.append({
                    "family_id": record["family_id"],
                    "name": record["name"],
                    "content": record["content"],
                })
                for rel in record["relations"]:
                    edges.append({
                        "family_id": rel["family_id"],
                        "content": rel["content"],
                    })
            return {"nodes": nodes, "edges": edges}

    async def search_bm25(
        self,
        query: str,
        graph_space_id: UUID,
        top_k: int = 20,
    ) -> list[dict]:
        """Fulltext search on entity name + content."""
        cypher = """
        CALL db.index.fulltext.queryNodes('entity_search', $query)
        YIELD node, score
        WHERE node.graph_space_id = $gs_id
        RETURN node.family_id as family_id, node.name as name,
               node.content as content, score
        LIMIT $top_k
        """
        try:
            async with self.driver.session() as session:
                result = await session.run(cypher, {
                    "query": query,
                    "gs_id": str(graph_space_id),
                    "top_k": top_k,
                })
                return [dict(r) async for r in result]
        except Exception as e:
            logger.warning("neo4j.bm25_search_failed", error=str(e))
            return []
