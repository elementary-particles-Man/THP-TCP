"""Stable control-plane types for the PROTON unified harness."""

from dataclasses import dataclass, field
from enum import Enum
from typing import FrozenSet, Mapping, Tuple


class HarnessMode(str, Enum):
    """The three execution contracts derived from the two reference harnesses."""

    RULED = "ruled"
    CONVERSATION = "conversation"
    REASONING = "reasoning"


class HarnessState(str, Enum):
    INIT = "init"
    SCOPED = "scoped"
    READY = "ready"
    RUNNING = "running"
    WAITING_APPROVAL = "waiting_approval"
    TOOL = "tool"
    RECOVERING = "recovering"
    ESCALATED = "escalated"
    DONE = "done"
    FAILED = "failed"


class ToolDecision(str, Enum):
    ALLOW = "allow"
    NEEDS_APPROVAL = "needs_approval"
    DENY = "deny"


@dataclass(frozen=True)
class ModelSpec:
    model_id: str
    backend: str
    capabilities: FrozenSet[str] = frozenset()
    max_context: int = 0
    resource_bytes: Mapping[str, int] = field(default_factory=dict)


@dataclass(frozen=True)
class HarnessRequest:
    request_id: str
    goal: str
    mode: HarnessMode
    model_id: str
    allowed_tools: FrozenSet[str] = frozenset()
    read_only: bool = True


@dataclass(frozen=True)
class ToolResult:
    decision: ToolDecision
    tool_name: str
    reason: str


class HarnessError(RuntimeError):
    pass


class HarnessStateError(HarnessError):
    pass


class WorkspaceViolation(HarnessError):
    pass


@dataclass
class HarnessSession:
    request: HarnessRequest
    model: ModelSpec
    state: HarnessState = HarnessState.INIT
    pending_tool: str | None = None
    events: Tuple[str, ...] = ()

