"""Tests for the v3 intent classifier and permission/safety gate."""

from types import SimpleNamespace

from project_mcp.safety import (
    IntentClassifier,
    IntentKind,
    Permission,
    PermissionGate,
)


class _FakeModel:
    def __init__(self, answer: str, fail: bool = False):
        self.answer = answer
        self.fail = fail

    def invoke(self, prompt):
        if self.fail:
            raise RuntimeError("boom")
        return SimpleNamespace(content=self.answer)


def _gate(**kwargs) -> PermissionGate:
    return PermissionGate(interactive=False, **kwargs)


def test_rule_classifier_labels_every_tool():
    clf = IntentClassifier()
    assert clf.classify("get_status", {}) is IntentKind.READ
    assert clf.classify("get_log", {"count": 3}) is IntentKind.READ
    assert clf.classify("get_branches", {}) is IntentKind.READ
    assert clf.classify("git_diff", {"staged": True}) is IntentKind.READ
    assert clf.classify("list_dir", {}) is IntentKind.READ
    assert clf.classify("read_file", {"path": "x"}) is IntentKind.READ
    assert clf.classify("file_info", {"path": "x"}) is IntentKind.READ
    assert clf.classify("write_file", {}) is IntentKind.MODIFY_FILE
    assert clf.classify("git_add", {"add_all": True}) is IntentKind.GIT_ADD
    assert clf.classify("git_commit", {"message": "m"}) is IntentKind.COMMIT
    assert clf.classify("create_commit", {"message": "m"}) is IntentKind.COMMIT
    assert clf.classify("git_push", {}) is IntentKind.PUSH
    assert clf.classify("mystery_tool", {}) is IntentKind.UNKNOWN


def test_llm_classifier_opinion_is_used():
    clf = IntentClassifier(model=_FakeModel("push"))
    # read_file is a read, but the LLM says push -> LLM wins.
    assert clf.classify("read_file", {"path": "x"}) is IntentKind.PUSH


def test_llm_classifier_falls_back_on_bad_answer():
    clf = IntentClassifier(model=_FakeModel("definitely-not-an-intent"))
    assert clf.classify("write_file", {}) is IntentKind.MODIFY_FILE


def test_llm_classifier_falls_back_on_failure():
    clf = IntentClassifier(model=_FakeModel("read", fail=True))
    assert clf.classify("git_add", {}) is IntentKind.GIT_ADD


def test_llm_classifier_caches():
    clf = IntentClassifier(model=_FakeModel("push"))
    assert clf.classify("read_file", {"path": "x"}) is IntentKind.PUSH
    # Same (tool, args) returns cached result without a second model call.
    assert clf.classify("read_file", {"path": "x"}) is IntentKind.PUSH


def test_gate_read_is_automatic():
    decision = _gate().check("get_status", {})
    assert decision.allowed
    assert decision.permission is Permission.ALLOW
    assert decision.intent is IntentKind.READ


def test_gate_push_is_blocked():
    decision = _gate().check("git_push", {})
    assert not decision.allowed
    assert decision.permission is Permission.BLOCK
    assert "BLOCKED" in decision.reason


def test_gate_push_explicitly_allowed():
    decision = _gate(allow_push=True).check("git_push", {})
    assert decision.allowed


def test_gate_write_auto_approved_with_yes():
    gate = _gate(allow_write=True)
    assert gate.check("write_file", {"path": "x"}).allowed
    assert gate.check("git_add", {"add_all": True}).allowed
    assert gate.check("git_commit", {"message": "m"}).allowed


def test_gate_write_denied_noninteractive_without_yes():
    decision = _gate().check("write_file", {"path": "x"})
    assert not decision.allowed
    assert "non-interactive" in decision.reason


def test_gate_unknown_intent_requires_approval():
    decision = _gate().check("mystery_tool", {})
    assert decision.permission is Permission.APPROVAL
    assert not decision.allowed


def test_gate_interactive_yes_allows_write():
    gate = PermissionGate(interactive=True, prompt=lambda msg: "y")
    assert gate.check("write_file", {"path": "x"}).allowed


def test_gate_interactive_no_denies_write():
    gate = PermissionGate(interactive=True, prompt=lambda msg: "n")
    decision = gate.check("write_file", {"path": "x"})
    assert not decision.allowed
    assert "denied by user" in decision.reason