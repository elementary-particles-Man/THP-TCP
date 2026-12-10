"""Fail-closed workspace boundary for model tools."""

from pathlib import Path

from .types import WorkspaceViolation


class WorkspaceGuard:
    def __init__(self, root: str | Path, *, read_only: bool = True) -> None:
        self.root = Path(root).expanduser().resolve()
        self.read_only = read_only

    def resolve(self, relative: str | Path, *, write: bool = False) -> Path:
        if write and self.read_only:
            raise WorkspaceViolation("workspace is read-only")
        candidate = Path(relative)
        if candidate.is_absolute():
            resolved = candidate.resolve()
        else:
            resolved = (self.root / candidate).resolve()
        if resolved != self.root and self.root not in resolved.parents:
            raise WorkspaceViolation(f"path escapes workspace: {relative}")
        return resolved

    def check(self, relative: str | Path, *, write: bool = False) -> bool:
        self.resolve(relative, write=write)
        return True

