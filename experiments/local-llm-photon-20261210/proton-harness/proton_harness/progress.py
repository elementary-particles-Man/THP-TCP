"""Goal-progress guard: do not spend turns without new evidence or change."""

from dataclasses import dataclass
from enum import Enum
from hashlib import sha256
from typing import Iterable


class ProgressStatus(str, Enum):
    PROGRESS = "progress"
    NO_PROGRESS = "no_progress"
    COMPLETE = "complete"


@dataclass(frozen=True)
class ProgressResult:
    status: ProgressStatus
    action: str
    reason: str
    step: int


class ProgressLedger:
    """Tracks objective progress using evidence/change, not model verbosity."""

    def __init__(self, goal: str) -> None:
        self.goal_hash = sha256(goal.encode()).hexdigest()
        self.step = 0
        self._seen_evidence: set[str] = set()
        self._last_signature: tuple[str, tuple[str, ...]] | None = None
        self.completed = False

    def observe(
        self,
        action: str,
        *,
        evidence_digest: str | None = None,
        changed_paths: Iterable[str] = (),
        complete: bool = False,
    ) -> ProgressResult:
        paths = tuple(sorted(set(changed_paths)))
        evidence = evidence_digest or ""
        signature = (action, paths)
        self.step += 1
        if complete:
            self.completed = True
            self._last_signature = signature
            return ProgressResult(ProgressStatus.COMPLETE, action, "goal completion was explicitly evidenced", self.step)

        new_evidence = bool(evidence) and evidence not in self._seen_evidence
        changed = bool(paths)
        repeated = signature == self._last_signature
        self._last_signature = signature
        if not new_evidence and not changed and repeated:
            return ProgressResult(
                ProgressStatus.NO_PROGRESS,
                action,
                "same action repeated without new evidence or file change; replan required",
                self.step,
            )

        if evidence:
            self._seen_evidence.add(evidence)
        return ProgressResult(ProgressStatus.PROGRESS, action, "new evidence or change recorded", self.step)

