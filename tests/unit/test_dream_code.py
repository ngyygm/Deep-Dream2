"""Unit tests for dream-code engine."""

import asyncio
from unittest.mock import patch, AsyncMock, MagicMock
from uuid import uuid4

import pytest

from packages.dream_code.engine import DreamCodeEngine
from packages.dream_code.planner import Intent
from packages.core.streaming.sse import SSEEventType


def _make_cfg():
    return {
        "llm": {
            "model": "gpt-4",
            "api_key": "sk-test",
            "max_tokens": 100,
        }
    }


def test_keyword_classify_ingest():
    engine = DreamCodeEngine(_make_cfg())
    result = engine._keyword_classify("记住这个重要信息")
    assert result["intent"] == "INGEST"


def test_keyword_classify_search():
    engine = DreamCodeEngine(_make_cfg())
    result = engine._keyword_classify("关于Python你知道什么")
    assert result["intent"] == "SEARCH"


def test_keyword_classify_dream():
    engine = DreamCodeEngine(_make_cfg())
    result = engine._keyword_classify("做个梦境巩固")
    assert result["intent"] == "DREAM"


def test_keyword_classify_default():
    engine = DreamCodeEngine(_make_cfg())
    result = engine._keyword_classify("你好")
    assert result["intent"] == "SEARCH"  # default fallback


def test_build_plan_ingest():
    engine = DreamCodeEngine(_make_cfg())
    gs_id = uuid4()
    plan = engine._build_plan("INGEST", "记住这个", gs_id, {})
    assert len(plan.steps) == 1
    assert plan.steps[0].tool == "memory_ingest"


def test_build_plan_search():
    engine = DreamCodeEngine(_make_cfg())
    gs_id = uuid4()
    plan = engine._build_plan("SEARCH", "查询X", gs_id, {})
    assert len(plan.steps) == 1
    assert plan.steps[0].tool == "memory_search"


def test_build_plan_dream():
    engine = DreamCodeEngine(_make_cfg())
    gs_id = uuid4()
    plan = engine._build_plan("DREAM", "巩固记忆", gs_id, {})
    assert len(plan.steps) == 1
    assert plan.steps[0].tool == "dream_trigger"


def test_build_plan_consolidate():
    engine = DreamCodeEngine(_make_cfg())
    gs_id = uuid4()
    plan = engine._build_plan("CONSOLIDATE", "清理重复", gs_id, {})
    assert len(plan.steps) == 2
    assert plan.steps[0].tool == "memory_search"
    assert plan.steps[1].tool == "patch_review"
    assert plan.steps[1].depends_on == [0]


@pytest.mark.asyncio
async def test_handle_intent_streams_events():
    """Test that SEARCH intent streams proper SSE events (no DB needed)."""
    engine = DreamCodeEngine(_make_cfg())
    gs_id = uuid4()
    events = []
    async for event in engine.handle_intent("关于X你知道什么", gs_id):
        events.append(event)

    event_types = [e.event for e in events]
    assert SSEEventType.INTENT_CLASSIFIED in event_types
    assert SSEEventType.PLAN_GENERATED in event_types
    assert SSEEventType.TOOL_CALL_STARTED in event_types
    assert SSEEventType.TOOL_CALL_RESULT in event_types
    assert SSEEventType.DONE in event_types


@pytest.mark.asyncio
async def test_handle_ingest_with_mock():
    """Test INGEST intent with mocked DB pool."""
    mock_result = {
        "episode_id": "fake-id",
        "job_id": "fake-job-id",
        "status": "queued",
    }

    with patch("packages.storage.postgres.connection.get_pool") as mock_get_pool, \
         patch("packages.core.scheduler.job_queue.enqueue", new_callable=AsyncMock) as mock_enqueue:
        mock_conn = AsyncMock()
        mock_tx = AsyncMock()
        mock_conn.transaction = MagicMock(return_value=mock_tx)
        mock_tx.__aenter__ = AsyncMock(return_value=None)
        mock_tx.__aexit__ = AsyncMock(return_value=None)
        mock_pool = AsyncMock()
        mock_pool.acquire = MagicMock(return_value=mock_conn)
        mock_conn.__aenter__ = AsyncMock(return_value=mock_conn)
        mock_conn.__aexit__ = AsyncMock(return_value=None)
        mock_get_pool.return_value = mock_pool
        mock_enqueue.return_value = uuid4()

        engine = DreamCodeEngine(_make_cfg())
        gs_id = uuid4()
        events = []
        async for event in engine.handle_intent("记住：测试内容", gs_id):
            events.append(event)

        event_types = [e.event for e in events]
        assert SSEEventType.TOOL_CALL_RESULT in event_types
        assert SSEEventType.DONE in event_types
