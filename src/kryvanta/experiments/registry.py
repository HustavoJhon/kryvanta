"""Experiment registry.

Every experiment declares, besides its code: the question it asks, the
hypothesis under test, the null model, and default parameters. Results are a
JSON-serializable dict with at least ``summary`` (headline numbers) and
``conclusion`` (a sentence that stays within what the statistics support).
"""

from __future__ import annotations

import importlib
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from kryvanta.services.workspace import Workspace

Params = dict[str, Any]
Result = dict[str, Any]
ExperimentFn = Callable[[Workspace, Params], Result]


@dataclass(frozen=True)
class ExperimentSpec:
    id: str
    title: str
    question: str
    hypothesis: str
    null_model: str
    defaults: Params
    fn: ExperimentFn = field(repr=False)
    tags: tuple[str, ...] = ()

    def describe(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "title": self.title,
            "question": self.question,
            "hypothesis": self.hypothesis,
            "null_model": self.null_model,
            "defaults": self.defaults,
            "tags": list(self.tags),
        }


REGISTRY: dict[str, ExperimentSpec] = {}


def experiment(
    id: str,
    title: str,
    question: str,
    hypothesis: str,
    null_model: str,
    defaults: Params | None = None,
    tags: tuple[str, ...] = (),
) -> Callable[[ExperimentFn], ExperimentFn]:
    def deco(fn: ExperimentFn) -> ExperimentFn:
        if id in REGISTRY:
            raise ValueError(f"Duplicate experiment id {id}")
        REGISTRY[id] = ExperimentSpec(
            id, title, question, hypothesis, null_model, defaults or {}, fn, tags
        )
        return fn

    return deco


def _load_definitions() -> None:
    importlib.import_module("kryvanta.experiments.definitions")  # registers experiments


def get(id: str) -> ExperimentSpec:
    _load_definitions()
    return REGISTRY[id]


def all_specs() -> list[ExperimentSpec]:
    _load_definitions()
    return sorted(REGISTRY.values(), key=lambda s: s.id)
