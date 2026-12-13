"""Small, explicit harness FSM; inference is delegated to a backend later."""

from .audit import AuditLog
from .policy import HarnessPolicy
from .progress import ProgressLedger, ProgressStatus
from .registry import ModelRegistry
from .types import (
    HarnessError,
    HarnessRequest,
    HarnessSession,
    HarnessState,
    HarnessStateError,
    ToolDecision,
)
from .workspace import WorkspaceGuard


class ProtonHarness:
    def __init__(
        self,
        registry: ModelRegistry,
        workspace: WorkspaceGuard,
        policy: HarnessPolicy,
        audit: AuditLog,
    ) -> None:
        self.registry = registry
        self.workspace = workspace
        self.policy = policy
        self.audit = audit
        self.session: HarnessSession | None = None
        self.progress: ProgressLedger | None = None

    def start(self, request: HarnessRequest) -> HarnessSession:
        if self.session and self.session.state not in (HarnessState.DONE, HarnessState.FAILED):
            raise HarnessError("a session is already active")
        if request.mode is not self.policy.mode:
            raise HarnessError("request mode does not match harness policy")
        model = self.registry.resolve(request.model_id)
        self.session = HarnessSession(request=request, model=model, state=HarnessState.SCOPED)
        self.progress = ProgressLedger(request.goal)
        self.audit.append("session_start", {
            "request_id": request.request_id,
            "mode": request.mode.value,
            "model_id": request.model_id,
            "backend": model.backend,
            "goal_sha256": __import__("hashlib").sha256(request.goal.encode()).hexdigest(),
        })
        return self.session

    def prepare(self) -> None:
        self._transition(HarnessState.SCOPED, HarnessState.READY, "session_ready")

    def begin_inference(self) -> None:
        self._transition(HarnessState.READY, HarnessState.RUNNING, "inference_start")

    def request_tool(self, tool_name: str, *, approved: bool = False):
        session = self._require_session()
        if session.state not in (HarnessState.RUNNING, HarnessState.TOOL):
            raise HarnessStateError(f"tool request from {session.state.value}")
        result = self.policy.check_tool(tool_name, approved=approved)
        self.audit.append("tool_gate", {
            "request_id": session.request.request_id,
            "tool": tool_name,
            "decision": result.decision.value,
            "reason": result.reason,
        })
        if result.decision is ToolDecision.NEEDS_APPROVAL:
            session.pending_tool = tool_name
            session.state = HarnessState.WAITING_APPROVAL
        elif result.decision is ToolDecision.ALLOW:
            session.state = HarnessState.TOOL
        return result

    def approve_pending_tool(self) -> None:
        session = self._require_session()
        if session.state is not HarnessState.WAITING_APPROVAL or not session.pending_tool:
            raise HarnessStateError("no tool is waiting for approval")
        result = self.policy.check_tool(session.pending_tool, approved=True)
        if result.decision is not ToolDecision.ALLOW:
            raise HarnessStateError(result.reason)
        self.audit.append("tool_approved", {
            "request_id": session.request.request_id,
            "tool": session.pending_tool,
        })
        session.state = HarnessState.TOOL

    def tool_complete(self) -> None:
        session = self._require_session()
        if session.state is not HarnessState.TOOL:
            raise HarnessStateError("no tool is active")
        session.pending_tool = None
        session.state = HarnessState.RUNNING

    def recover(self, reason: str) -> None:
        session = self._require_session()
        if session.state not in (HarnessState.RUNNING, HarnessState.TOOL, HarnessState.FAILED):
            raise HarnessStateError(f"cannot recover from {session.state.value}")
        session.state = HarnessState.RECOVERING
        self.audit.append("recovery", {"request_id": session.request.request_id, "reason": reason})

    def record_progress(
        self,
        action: str,
        *,
        evidence_digest: str | None = None,
        changed_paths: tuple[str, ...] = (),
        complete: bool = False,
    ):
        """Record one meaningful step; repeated no-op work enters recovery."""
        session = self._require_session()
        if session.state not in (HarnessState.RUNNING, HarnessState.TOOL, HarnessState.RECOVERING):
            raise HarnessStateError(f"progress report from {session.state.value}")
        if self.progress is None:
            raise HarnessStateError("progress ledger is not initialized")
        result = self.progress.observe(
            action,
            evidence_digest=evidence_digest,
            changed_paths=changed_paths,
            complete=complete,
        )
        self.audit.append("progress", {
            "request_id": session.request.request_id,
            "action": action,
            "status": result.status.value,
            "step": result.step,
            "reason": result.reason,
        })
        if result.status is ProgressStatus.NO_PROGRESS:
            session.state = HarnessState.RECOVERING
            self.audit.append("replan_required", {
                "request_id": session.request.request_id,
                "action": action,
            })
        return result

    def replan(self, reason: str) -> None:
        session = self._require_session()
        if session.state is not HarnessState.RECOVERING:
            raise HarnessStateError(f"replan from {session.state.value}")
        session.state = HarnessState.RUNNING
        self.audit.append("replan", {"request_id": session.request.request_id, "reason": reason})

    def escalate(self, reason: str) -> None:
        session = self._require_session()
        if not self.policy.allow_escalation:
            raise HarnessStateError("escalation is disabled")
        session.state = HarnessState.ESCALATED
        self.audit.append("escalation", {"request_id": session.request.request_id, "reason": reason})

    def finish(self, *, success: bool) -> None:
        session = self._require_session()
        if session.state not in (HarnessState.RUNNING, HarnessState.RECOVERING, HarnessState.ESCALATED):
            raise HarnessStateError(f"cannot finish from {session.state.value}")
        if success and (self.progress is None or not self.progress.completed):
            raise HarnessStateError("successful finish requires explicit progress completion")
        session.state = HarnessState.DONE if success else HarnessState.FAILED
        self.audit.append("session_end", {
            "request_id": session.request.request_id,
            "success": success,
        })

    def _require_session(self) -> HarnessSession:
        if self.session is None:
            raise HarnessStateError("no active session")
        return self.session

    def _transition(self, expected: HarnessState, target: HarnessState, event: str) -> None:
        session = self._require_session()
        if session.state is not expected:
            raise HarnessStateError(f"expected {expected.value}, got {session.state.value}")
        session.state = target
        self.audit.append(event, {"request_id": session.request.request_id})

