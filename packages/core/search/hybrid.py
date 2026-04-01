"""Hybrid search — BM25 + vector + RRF (Reciprocal Rank Fusion)."""

from __future__ import annotations

from typing import Any, Optional
from uuid import UUID

import structlog

logger = structlog.get_logger()


class HybridSearcher:
    """Hybrid search combining BM25 keyword + vector similarity + RRF."""

    def __init__(self, vector_repo, graph_repo=None):
        self.vector_repo = vector_repo
        self.graph_repo = graph_repo

    async def search(
        self,
        query: str,
        graph_space_id: UUID,
        query_embedding: list[float] | None = None,
        top_k: int = 20,
        alpha: float = 0.5,
        use_mmr: bool = False,
        lambda_param: float = 0.5,
    ) -> list[dict]:
        """Search with BM25 + vector + RRF fusion.

        Args:
            query: Text query
            graph_space_id: Target graph space
            query_embedding: Pre-computed query embedding
            top_k: Number of results
            alpha: Weight for vector vs BM25 (0=BM25 only, 1=vector only)
            use_mmr: Use MMR for diversity
            lambda_param: MMR lambda (0=max diversity, 1=max relevance)

        Returns:
            List of {family_id, name, content, score}
        """
        bm25_results = []
        vector_results = []

        # BM25 from Neo4j (if available)
        if self.graph_repo:
            bm25_results = await self.graph_repo.search_bm25(query, graph_space_id, top_k)

        # Vector similarity from pgvector
        if query_embedding:
            vector_results = await self.vector_repo.search_similar(
                query_embedding, graph_space_id, top_k,
            )

        # If only one source, return it
        if not bm25_results and not vector_results:
            return []
        if not bm25_results:
            return vector_results[:top_k]
        if not vector_results:
            return bm25_results[:top_k]

        # RRF fusion
        return self._rrf_fusion(bm25_results, vector_results, top_k, alpha)

    @staticmethod
    def _rrf_fusion(
        bm25_results: list[dict],
        vector_results: list[dict],
        top_k: int,
        alpha: float = 0.5,
        k: int = 60,
    ) -> list[dict]:
        """Reciprocal Rank Fusion of two result sets.

        RRF score = alpha * (1 / (k + bm25_rank)) + (1-alpha) * (1 / (k + vec_rank))
        """
        scores: dict[str, dict] = {}

        # Score BM25 results
        for rank, r in enumerate(bm25_results):
            fid = str(r.get("family_id", ""))
            if fid not in scores:
                scores[fid] = {**r, "bm25_score": 0, "vector_score": 0}
            scores[fid]["bm25_score"] = (1 - alpha) / (k + rank + 1)

        # Score vector results
        for rank, r in enumerate(vector_results):
            fid = str(r.get("family_id", ""))
            if fid not in scores:
                scores[fid] = {**r, "bm25_score": 0, "vector_score": 0}
            scores[fid]["vector_score"] = alpha / (k + rank + 1)

        # Combine and sort
        results = []
        for fid, data in scores.items():
            combined_score = data["bm25_score"] + data["vector_score"]
            results.append({
                "family_id": data.get("family_id"),
                "name": data.get("name", ""),
                "content": data.get("content", ""),
                "score": combined_score,
                "bm25_score": data["bm25_score"],
                "vector_score": data["vector_score"],
            })

        results.sort(key=lambda x: x["score"], reverse=True)
        return results[:top_k]
