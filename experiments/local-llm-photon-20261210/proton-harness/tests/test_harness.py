import tempfile
import unittest
from pathlib import Path

from proton_harness import (
    AuditLog,
    HarnessMode,
    HarnessPolicy,
    HarnessRequest,
    HarnessState,
    ModelRegistry,
    ModelSpec,
    ProtonHarness,
    ProgressStatus,
    ToolDecision,
    WorkspaceGuard,
    WorkspaceViolation,
)


class HarnessTests(unittest.TestCase):
    def make(self, root: Path):
        registry = ModelRegistry()
        registry.register(ModelSpec("temper", "photon-vulkan", frozenset({"chat"}), 1024))
        policy = HarnessPolicy(
            mode=HarnessMode.REASONING,
            allowed_tools=frozenset({"read_file", "write_file"}),
            approval_tools=frozenset({"write_file"}),
        )
        audit = AuditLog(root / "audit.jsonl")
        return ProtonHarness(registry, WorkspaceGuard(root / "workspace"), policy, audit), audit

    def test_fused_harness_lifecycle_and_approval(self):
        with tempfile.TemporaryDirectory() as temp:
            harness, audit = self.make(Path(temp))
            session = harness.start(HarnessRequest("r1", "inspect local model", HarnessMode.REASONING, "temper", frozenset({"read_file", "write_file"})))
            self.assertEqual(session.state, HarnessState.SCOPED)
            harness.prepare()
            harness.begin_inference()
            self.assertEqual(harness.request_tool("read_file").decision, ToolDecision.ALLOW)
            harness.tool_complete()
            self.assertEqual(harness.request_tool("write_file").decision, ToolDecision.NEEDS_APPROVAL)
            harness.approve_pending_tool()
            harness.tool_complete()
            self.assertEqual(
                harness.record_progress("inspect-model", evidence_digest="model-info-v1").status,
                ProgressStatus.PROGRESS,
            )
            self.assertEqual(
                harness.record_progress("inspect-model", evidence_digest="model-info-v1").status,
                ProgressStatus.NO_PROGRESS,
            )
            harness.replan("switch to a new verification step")
            harness.record_progress("verify-backend", changed_paths=("reports/backend.json",))
            harness.record_progress("verify-complete", complete=True)
            harness.finish(success=True)
            self.assertEqual(harness.session.state, HarnessState.DONE)
            self.assertTrue(audit.verify())

    def test_workspace_is_fail_closed(self):
        with tempfile.TemporaryDirectory() as temp:
            guard = WorkspaceGuard(Path(temp) / "workspace")
            guard.resolve("safe.txt")
            with self.assertRaises(WorkspaceViolation):
                guard.resolve("../escape.txt")
            with self.assertRaises(WorkspaceViolation):
                guard.resolve("safe.txt", write=True)

    def test_network_is_denied_by_default(self):
        with tempfile.TemporaryDirectory() as temp:
            harness, _ = self.make(Path(temp))
            harness.start(HarnessRequest("r2", "network", HarnessMode.REASONING, "temper"))
            harness.prepare()
            harness.begin_inference()
            result = harness.request_tool("web_fetch")
            self.assertEqual(result.decision, ToolDecision.DENY)


if __name__ == "__main__":
    unittest.main()

