"""v3: LLM intent classification + permission/safety gate.

Pipeline:

    Intent
      |
      v
    Permission/Safety Gate
      |-- read          -> automatic
      |-- modify file   -> approval
      |-- git add       -> approval
      |-- commit        -> approval
      `-- push          -> BLOCKED (explicit --allow-push overrides)

The intent classifier maps a tool call (name + arguments) to an IntentKind.
It consults an LLM first and falls back to a deterministic rule map when no
model is available or the model's answer is not a known intent.
"""

from __future__ import annotations

import json
import sys
from dataclasses import dataclass
from enum import Enum
from typing import Any, Callable

CLASSIFY_PROMPT = """You are the intent classifier of a permission gate for a
tool that inspects and interacts with a local git repository.

Tool call:
  name:      {tool}
  arguments: {arguments}

Pick exactly ONE intent for this call:
  read        — inspecting state without changing anything (git status/log/
                branches, listing or reading files, file metadata)
  modify_file — writing or creating a file on disk
  git_add     — staging changes (git add)
  commit      — creating a git commit
  push        — pushing commits to a remote

Reply with a single lowercase word: read, modify_file, git_add, commit, push.
Nothing else.
"""


class IntentKind(str, Enum):
    READ = "read"
    MODIFY_FILE = "modify_file"
    GIT_ADD = "git_add"
    COMMIT = "commit"
    PUSH = "push"
    UNKNOWN = "unknown"


class Permission(str, Enum):
    ALLOW = "allow"
    APPROVAL = "approval"
    BLOCK = "block"


# Deterministic fallback: tool name -> intent kind.
TOOL_INTENT: dict[str, IntentKind] = {
    "get_status": IntentKind.READ,
    "get_log": IntentKind.READ,
    "get_branches": IntentKind.READ,
    "git_diff": IntentKind.READ,
    "list_dir": IntentKind.READ,
    "read_file": IntentKind.READ,
    "file_info": IntentKind.READ,
    "write_file": IntentKind.MODIFY_FILE,
    "git_add": IntentKind.GIT_ADD,
    "git_commit": IntentKind.COMMIT,
    "create_commit": IntentKind.COMMIT,
    "git_push": IntentKind.PUSH,
}

# Safety gate default policy.
DEFAULT_POLICY: dict[IntentKind, Permission] = {
    IntentKind.READ: Permission.ALLOW,
    IntentKind.MODIFY_FILE: Permission.APPROVAL,
    IntentKind.GIT_ADD: Permission.APPROVAL,
    IntentKind.COMMIT: Permission.APPROVAL,
    IntentKind.PUSH: Permission.BLOCK,
    IntentKind.UNKNOWN: Permission.APPROVAL,
}

_INTENT_LABELS = {
    IntentKind.READ: "read",
    IntentKind.MODIFY_FILE: "modify file",
    IntentKind.GIT_ADD: "git add",
    IntentKind.COMMIT: "git commit",
    IntentKind.PUSH: "git push",
    IntentKind.UNKNOWN: "unknown operation",
}


class IntentClassifier:
    """Map a (tool, args) call to an IntentKind.

    Uses the injected LLM model first, then falls back to TOOL_INTENT rules.
    Results are cached per (tool, arguments) pair.
    """

    def __init__(
        self,
        model: Any | None = None,
        prior: dict[str, IntentKind] | None = None,
    ) -> None:
        self.model = model
        self.prior = prior or TOOL_INTENT
        self._cache: dict[tuple[str, str], IntentKind] = {}

    def classify(self, tool_name: str, arguments: dict[str, Any] | None) -> IntentKind:
        arguments = arguments or {}
        key = (tool_name, json.dumps(arguments, sort_keys=True, default=str))
        cached = self._cache.get(key)
        if cached is not None:
            return cached
        kind = self._llm_classify(tool_name, arguments)
        if kind is None:
            kind = self.prior.get(tool_name, IntentKind.UNKNOWN)
        self._cache[key] = kind
        return kind

    def _llm_classify(self, tool_name: str, arguments: dict[str, Any]) -> IntentKind | None:
        if self.model is None:
            return None
        prompt = CLASSIFY_PROMPT.format(
            tool=tool_name, arguments=json.dumps(arguments, default=str)
        )
        try:
            answer = str(self.model.invoke(prompt).content).strip().lower()
        except Exception:
            return None
        for kind in IntentKind:
            if answer == kind.value:
                return kind
        return None


@dataclass(frozen=True)
class Decision:
    tool: str
    intent: IntentKind
    permission: Permission
    allowed: bool
    reason: str


class PermissionGate:
    """Enforce the safety policy for a classified tool call.

    - read          -> automatic
    - modify/add/commit -> interactive y/N approval, or auto-approved with
                           allow_write (--yes); denied when non-interactive
    - push          -> BLOCKED unless allow_push (--allow-push) is explicit
    """

    def __init__(
        self,
        policy: dict[IntentKind, Permission] | None = None,
        allow_write: bool = False,
        allow_push: bool = False,
        interactive: bool | None = None,
        classifier: IntentClassifier | None = None,
        prompt: Callable[[str], str] | None = None,
    ) -> None:
        self.policy = policy or dict(DEFAULT_POLICY)
        self.allow_write = allow_write
        self.allow_push = allow_push
        self.interactive = sys.stdin.isatty() if interactive is None else interactive
        self.classifier = classifier or IntentClassifier()
        self.prompt = prompt or input

    def check(self, tool_name: str, arguments: dict[str, Any] | None = None) -> Decision:
        arguments = arguments or {}
        intent = self.classifier.classify(tool_name, arguments)
        permission = self.policy.get(intent, Permission.APPROVAL)

        if permission is Permission.ALLOW:
            return Decision(tool_name, intent, permission, True, "automatic: read-only")

        if permission is Permission.BLOCK:
            if self.allow_push:
                return Decision(
                    tool_name, intent, permission, True,
                    "explicit override (--allow-push)",
                )
            return Decision(
                tool_name, intent, permission, False,
                "BLOCKED: pushing to a remote is not allowed",
            )

        # APPROVAL for modify_file / git_add / commit / unknown.
        if self.allow_write:
            return Decision(
                tool_name, intent, permission, True, "auto-approved (--yes)"
            )
        if not self.interactive:
            return Decision(
                tool_name, intent, permission, False,
                "requires approval (non-interactive run; pass --yes to auto-approve)",
            )
        label = _INTENT_LABELS.get(intent, intent.value)
        answer = self.prompt(
            f"Allow {label}? {tool_name}({json.dumps(arguments, default=str)}) [y/N] "
        ).strip().lower()
        if answer in {"y", "yes"}:
            return Decision(tool_name, intent, permission, True, "approved by user")
        return Decision(tool_name, intent, permission, False, "denied by user")