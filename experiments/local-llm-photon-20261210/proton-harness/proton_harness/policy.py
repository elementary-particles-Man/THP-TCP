"""Tool and network policy for the unified PROTON harness."""

from dataclasses import dataclass, field
from typing import FrozenSet

from .types import HarnessMode, ToolDecision, ToolResult


@dataclass(frozen=True)
class HarnessPolicy:
    mode: HarnessMode
    allowed_tools: FrozenSet[str] = frozenset()
    approval_tools: FrozenSet[str] = frozenset()
    external_network: bool = False
    allow_escalation: bool = True
    max_tool_result_bytes: int = 1 << 20
    network_tools: FrozenSet[str] = field(default_factory=frozenset)

    def check_tool(self, tool_name: str, *, approved: bool = False) -> ToolResult:
        if tool_name not in self.allowed_tools:
            return ToolResult(ToolDecision.DENY, tool_name, "tool is not registered in this session")
        if tool_name in self.network_tools and not self.external_network:
            return ToolResult(ToolDecision.DENY, tool_name, "external network is disabled")
        if tool_name in self.approval_tools and not approved:
            return ToolResult(ToolDecision.NEEDS_APPROVAL, tool_name, "explicit approval is required")
        return ToolResult(ToolDecision.ALLOW, tool_name, "policy allows tool")

