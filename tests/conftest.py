"""Test configuration and fixtures."""

from __future__ import annotations

import asyncio
from uuid import uuid4

import pytest


@pytest.fixture(scope="session")
def event_loop():
    loop = asyncio.new_event_loop()
    yield loop
    loop.close()


@pytest.fixture
def sample_graph_space_id():
    return uuid4()
