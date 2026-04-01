"""Graph space context middleware — inject current graph_space into request state."""

from __future__ import annotations

import structlog
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

logger = structlog.get_logger()


class GraphSpaceContextMiddleware(BaseHTTPMiddleware):
    """Parse X-Graph-Space-Id header and attach to request.state."""

    async def dispatch(self, request: Request, call_next) -> Response:
        gs_id = request.headers.get("X-Graph-Space-Id")
        request.state.graph_space_id = gs_id
        return await call_next(request)
