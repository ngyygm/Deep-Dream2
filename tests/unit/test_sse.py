"""Unit tests for SSE event encoding."""

import json
from packages.core.streaming.sse import SSEEvent, SSEEventType


def test_sse_event_encode():
    event = SSEEvent(
        event="intent_classified",
        data={"intent": "SEARCH", "confidence": 0.9},
    )
    encoded = event.encode()
    assert "event: intent_classified" in encoded
    assert '"intent": "SEARCH"' in encoded
    assert "data: " in encoded


def test_sse_event_with_id():
    event = SSEEvent(
        event="done",
        data={},
        id="12345",
    )
    encoded = event.encode()
    assert "id: 12345" in encoded


def test_sse_event_types():
    assert SSEEventType.INTENT_CLASSIFIED == "intent_classified"
    assert SSEEventType.DONE == "done"
    assert SSEEventType.ERROR == "error"
    assert SSEEventType.ANSWER_CHUNK == "answer_chunk"
