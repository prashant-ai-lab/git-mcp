"""Tests for the optional Opik observability wrappers (no network)."""

import sys

from project_mcp import observability


def _env_off(monkeypatch):
    monkeypatch.delenv("OPIK_API_KEY", raising=False)
    monkeypatch.delenv("OPIK_URL", raising=False)


def test_is_enabled(monkeypatch):
    _env_off(monkeypatch)
    assert not observability.is_enabled()
    monkeypatch.setenv("OPIK_API_KEY", "fake")
    assert observability.is_enabled()


def test_is_enabled_via_url(monkeypatch):
    _env_off(monkeypatch)
    monkeypatch.setenv("OPIK_URL", "http://localhost:5173/api")
    assert observability.is_enabled()


def test_main_llm_tracer_disabled(monkeypatch):
    _env_off(monkeypatch)
    assert observability.main_llm_tracer() is None


def test_guardrail_disabled_is_nullcontext(monkeypatch):
    _env_off(monkeypatch)
    with observability.guardrail("permission_gate", input={"tool": "read_file"}) as span:
        assert span is None


def test_update_current_span_disabled_is_noop(monkeypatch):
    _env_off(monkeypatch)
    observability.update_current_span(output={"allowed": True})


def test_guardrail_enabled_delegates_to_opik(monkeypatch):
    class FakeSpan:
        def __enter__(self):
            return "span"

        def __exit__(self, *exc):
            return False

    calls = {}

    class FakeOpik:
        @staticmethod
        def start_as_current_span(*args, **kwargs):
            calls["args"] = args
            calls["kwargs"] = kwargs
            return FakeSpan()

    monkeypatch.setenv("OPIK_API_KEY", "fake")
    monkeypatch.setitem(sys.modules, "opik", FakeOpik)
    with observability.guardrail("permission_gate", input={"tool": "x"}) as span:
        assert span == "span"

    assert calls["args"][0] == "permission_gate"
    assert calls["kwargs"]["type"] == "guardrail"
    assert calls["kwargs"]["tags"] == ["security"]
    assert calls["kwargs"]["input"] == {"tool": "x"}


def test_flush_disabled_is_noop(monkeypatch):
    _env_off(monkeypatch)
    observability.flush()