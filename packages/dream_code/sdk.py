"""Deep-Dream2 Python SDK — programmatic access to dream-code."""

from __future__ import annotations

import json
from typing import Any, AsyncIterator, Optional
from uuid import UUID

import httpx
import structlog

logger = structlog.get_logger()


class DreamCodeClient:
    """Async SDK client for Deep-Dream2 dream-code API."""

    def __init__(
        self,
        base_url: str = "http://localhost:8000",
        graph_space_id: Optional[str] = None,
        api_key: Optional[str] = None,
    ):
        self.base_url = base_url.rstrip("/")
        self.graph_space_id = graph_space_id
        self.headers = {"Content-Type": "application/json"}
        if api_key:
            self.headers["Authorization"] = f"Bearer {api_key}"

    def _gs_headers(self, graph_space_id: Optional[str] = None) -> dict:
        gs_id = graph_space_id or self.graph_space_id
        headers = {**self.headers}
        if gs_id:
            headers["X-Graph-Space-Id"] = gs_id
        return headers

    # ── dream-code unified intent ──────────────────────────────

    async def send_intent(
        self,
        intent: str,
        graph_space_id: Optional[str] = None,
        conversation_id: Optional[str] = None,
        context: Optional[dict] = None,
    ) -> dict:
        """Send an intent and wait for the complete response.

        Returns the final aggregated result from the SSE stream.
        """
        result = {"events": [], "answer": ""}
        async for event in self.stream_intent(intent, graph_space_id, conversation_id, context):
            result["events"].append(event)
            if event.get("type") == "answer_chunk":
                result["answer"] += event.get("data", {}).get("text", "")
            if event.get("type") == "tool_call_result":
                result.setdefault("tool_results", []).append(event["data"])
        return result

    async def stream_intent(
        self,
        intent: str,
        graph_space_id: Optional[str] = None,
        conversation_id: Optional[str] = None,
        context: Optional[dict] = None,
    ) -> AsyncIterator[dict]:
        """Send an intent and yield SSE events as they arrive."""
        payload = {
            "intent": intent,
            "context": context or {},
        }
        if conversation_id:
            payload["conversation_id"] = conversation_id

        headers = self._gs_headers(graph_space_id)
        url = f"{self.base_url}/v2/dream-code"

        async with httpx.AsyncClient() as client:
            async with client.stream("POST", url, json=payload, headers=headers, timeout=120) as response:
                response.raise_for_status()
                async for line in response.aiter_lines():
                    if line.startswith("event: "):
                        event_type = line[7:].strip()
                    elif line.startswith("data: "):
                        data = json.loads(line[6:])
                        yield {"type": event_type, "data": data}
                    else:
                        continue

    # ── Graph Spaces ──────────────────────────────────────────

    async def create_graph_space(self, name: str, description: str = "") -> dict:
        async with httpx.AsyncClient() as client:
            resp = await client.post(
                f"{self.base_url}/v2/graph-spaces",
                json={"name": name, "description": description},
                headers=self.headers,
            )
            resp.raise_for_status()
            return resp.json()

    async def list_graph_spaces(self) -> list[dict]:
        async with httpx.AsyncClient() as client:
            resp = await client.get(f"{self.base_url}/v2/graph-spaces", headers=self.headers)
            resp.raise_for_status()
            return resp.json()

    # ── Health ────────────────────────────────────────────────

    async def health(self) -> dict:
        async with httpx.AsyncClient() as client:
            resp = await client.get(f"{self.base_url}/v2/health", headers=self.headers)
            resp.raise_for_status()
            return resp.json()
