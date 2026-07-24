from __future__ import annotations

import logging
from typing import Any, Dict, Optional

from app.observability.langfuse_client import get_client, is_enabled

logger = logging.getLogger(__name__)


class TraceContext:
    """Workflow-agnostic Langfuse trace and span manager.

    Holds one active trace and its child spans.
    Reusable by any workflow — no workflow-specific logic.
    """

    def __init__(self) -> None:
        self.workflow_id: str = ""
        self.session_id: str = ""
        self._trace: Any = None
        self._active_spans: Dict[str, Any] = {}

    # ------------------------------------------------------------------
    # Trace lifecycle
    # ------------------------------------------------------------------

    def start_trace(
        self,
        name: str,
        workflow_id: str,
        session_id: str = "",
        metadata: Optional[Dict[str, Any]] = None,
    ) -> None:
        if not is_enabled():
            return
        self.workflow_id = workflow_id
        self.session_id = session_id
        try:
            client = get_client()
            if client is None:
                return
            self._trace = client.trace(
                name=name,
                metadata={
                    "workflow_id": workflow_id,
                    "session_id": session_id,
                    **(metadata or {}),
                },
            )
        except Exception:
            logger.warning("Langfuse start_trace failed.", exc_info=True)

    def update_trace(self, metadata: Optional[Dict[str, Any]] = None) -> None:
        if self._trace is None:
            return
        try:
            self._trace.update(metadata={**(metadata or {})})
        except Exception:
            logger.warning("Langfuse update_trace failed.", exc_info=True)

    def finish_trace(self, metadata: Optional[Dict[str, Any]] = None) -> None:
        if self._trace is None:
            return
        try:
            self._trace.update(metadata={**(metadata or {})})
        except Exception:
            logger.warning("Langfuse finish_trace failed.", exc_info=True)
        finally:
            self._clear()

    # ------------------------------------------------------------------
    # Span lifecycle
    # ------------------------------------------------------------------

    def start_span(
        self,
        name: str,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> None:
        if self._trace is None:
            return
        try:
            span = self._trace.span(
                name=name,
                metadata={
                    "workflow_id": self.workflow_id,
                    "session_id": self.session_id,
                    "node_name": name,
                    **(metadata or {}),
                },
            )
            self._active_spans[name] = span
        except Exception:
            logger.warning("Langfuse start_span failed for '%s'.", name, exc_info=True)

    def finish_span(
        self,
        name: str,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> None:
        span = self._active_spans.pop(name, None)
        if span is None:
            return
        try:
            span.end(metadata={
                "status": "success",
                **(metadata or {}),
            })
        except Exception:
            logger.warning("Langfuse finish_span failed for '%s'.", name, exc_info=True)

    def error_span(
        self,
        name: str,
        error: str,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> None:
        span = self._active_spans.pop(name, None)
        if span is None:
            return
        try:
            span.end(
                level="ERROR",
                metadata={
                    "status": "error",
                    "error": error,
                    **(metadata or {}),
                },
            )
        except Exception:
            logger.warning("Langfuse error_span failed for '%s'.", name, exc_info=True)

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    def clear(self) -> None:
        self._clear()

    def _clear(self) -> None:
        self.workflow_id = ""
        self.session_id = ""
        self._trace = None
        self._active_spans.clear()


_trace_ctx = TraceContext()


def get_trace_context() -> TraceContext:
    return _trace_ctx
