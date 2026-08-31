"""Optional Opik observability for the v3 agent.

Auto-enabled when `OPIK_API_KEY` (Comet cloud) or `OPIK_URL` (self-hosted) is
set. Every helper degrades to a safe no-op when tracing is off, so the gate
behaves identically with or without observation.

Span tagging scheme:
  - intent classifier / permission gate -> type="guardrail", tags=["security"]
  - main agent LLM / LangGraph run      -> tags=["main-llm"]
"""

from __future__ import annotations

import os
from contextlib import nullcontext
from typing import Any, ContextManager, Iterator


def is_enabled() -> bool:
    return bool(os.environ.get("OPIK_API_KEY") or os.environ.get("OPIK_URL"))


def main_llm_tracer():
    """OpikTracer tagged ``main-llm`` for the LangGraph run, or ``None``."""
    if not is_enabled():
        return None
    from opik.integrations.langchain import OpikTracer

    return OpikTracer(tags=["main-llm"])


def guardrail(name: str, **fields: Any) -> ContextManager:
    """Open a guardrail-typed Opik span tagged ``security``.

    Can be used as ``with guardrail("intent_classifier", input=...) as span:``.
    Produces no-op context when tracing is off or the SDK is unavailable.
    """
    if not is_enabled():
        return nullcontext()
    try:
        import opik

        return opik.start_as_current_span(
            name,
            type="guardrail",
            tags=["security"],
            **fields,
        )
    except Exception:
        return nullcontext()


def update_current_span(**fields: Any) -> None:
    """Attach output/metadata to the guardrail span while inside it."""
    if not is_enabled():
        return
    try:
        import opik

        opik.update_current_span(**fields)
    except Exception:
        pass


def flush() -> None:
    """Best-effort flush of pending spans (SDK no-op when disabled)."""
    if not is_enabled():
        return
    try:
        import opik

        opik.flush_tracker()
    except Exception:
        pass