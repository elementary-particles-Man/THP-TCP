"""Deterministic model/backend registry used by the harness."""

from .types import HarnessError, ModelSpec


class ModelRegistry:
    def __init__(self) -> None:
        self._models: dict[str, ModelSpec] = {}

    def register(self, spec: ModelSpec) -> None:
        if not spec.model_id or not spec.backend:
            raise HarnessError("model_id and backend are required")
        if spec.model_id in self._models:
            raise HarnessError(f"duplicate model: {spec.model_id}")
        self._models[spec.model_id] = spec

    def resolve(self, model_id: str) -> ModelSpec:
        try:
            return self._models[model_id]
        except KeyError as exc:
            raise HarnessError(f"unknown model: {model_id}") from exc

    def snapshot(self) -> dict[str, ModelSpec]:
        return dict(self._models)

