from __future__ import annotations

import logging
import time
from typing import Any, Callable, Dict, Optional

from app.observability.trace_context import get_trace_context

logger = logging.getLogger(__name__)


def observe_llm_call(
    *,
    operation: str,
    model: str,
    callable: Callable[[], Any],
    prompt: Optional[Any] = None,
    metadata: Optional[Dict[str, Any]] = None,
) -> Any:
    """Execute an LLM callable with Langfuse generation observation.

    Parameters
    ----------
    operation : str
        Human-readable operation name (e.g. ``"generate_sql"``).
    model : str
        Model identifier string.
    callable : Callable[[], Any]
        Zero-argument callable that performs the actual LLM invocation.
    prompt : optional
        The prompt / messages sent to the LLM (string or list of dicts).
    metadata : optional
        Arbitrary extra metadata attached to the Langfuse generation.

    Returns
    -------
    Any
        Exactly what *callable* returns — never transformed.

    Raises
    ------
    Exception
        Re-raises any exception raised by *callable* after recording the
        failure in Langfuse.
    """
    ctx = get_trace_context()
    trace = ctx._trace  # access the currently active trace

    t0 = time.time()
    generation = None

    if trace is not None:
        try:
            generation = trace.generation(
                name=operation,
                model=model,
                input=prompt,
                metadata={
                    "workflow_id": ctx.workflow_id,
                    "session_id": ctx.session_id,
                    "operation": operation,
                    "model": model,
                    **(metadata or {}),
                },
            )
        except Exception:
            logger.warning("Langfuse generation start failed for '%s'.", operation, exc_info=True)

    try:
        result = callable()
        duration_ms = (time.time() - t0) * 1000

        if generation is not None:
            try:
                generation.end(
                    output=result if isinstance(result, str) else str(result),
                    metadata={
                        "duration_ms": duration_ms,
                        "success": True,
                        **(metadata or {}),
                    },
                )
            except Exception:
                logger.warning("Langfuse generation end failed for '%s'.", operation, exc_info=True)

        logger.info(
            "LLM Call | Operation: %s | Model: %s | Duration: %.0f ms | Success: True",
            operation, model, duration_ms,
        )

        return result

    except Exception as e:
        duration_ms = (time.time() - t0) * 1000

        if generation is not None:
            try:
                generation.end(
                    level="ERROR",
                    metadata={
                        "duration_ms": duration_ms,
                        "success": False,
                        "error": str(e),
                        **(metadata or {}),
                    },
                )
            except Exception:
                logger.warning("Langfuse generation error end failed for '%s'.", operation, exc_info=True)

        logger.info(
            "LLM Call | Operation: %s | Model: %s | Duration: %.0f ms | Success: False | Error: %s",
            operation, model, duration_ms, str(e),
        )

        raise
