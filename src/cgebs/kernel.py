"""Domain model and deterministic lifecycle policy.

Optional model assistance may critique a block, but it cannot mutate authoritative
execution state or execute commands.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


MAX_TEXT_LENGTH = 20_000
MAX_LIST_ITEMS = 100


class ValidationError(ValueError):
    """Raised when an execution block violates the public contract."""


def req(value: Any, path: str, *, max_length: int = MAX_TEXT_LENGTH) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValidationError(f"{path} must be a non-empty string")
    normalized = value.strip()
    if len(normalized) > max_length:
        raise ValidationError(f"{path} exceeds {max_length} characters")
    return normalized


def strings(value: Any, path: str) -> list[str]:
    if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
        raise ValidationError(f"{path} must be a string list")
    if len(value) > MAX_LIST_ITEMS:
        raise ValidationError(f"{path} exceeds {MAX_LIST_ITEMS} items")
    normalized = [item.strip() for item in value if item.strip()]
    # Preserve order while removing repeated constraints that add no information.
    return list(dict.fromkeys(normalized))


@dataclass(slots=True)
class ExecutionBlock:
    block_id: str
    block_name: str
    mission: str
    strategic_role: str
    priority_level: int
    objective: str
    next_action: str
    proof_required: str
    stop_condition: str
    time_box_minutes: int
    ignore: list[str] = field(default_factory=list)
    anti_patterns: list[str] = field(default_factory=list)
    max_branching: int = 1
    allowed_scope: str = ""
    soft_blockers: list[str] = field(default_factory=list)
    hard_blockers: list[str] = field(default_factory=list)
    fallback_action: str = ""
    collapse_after_minutes: int = 15
    deliverable: str = ""
    success_metric: str = ""
    minimum_viable_output: str = ""
    main_learning: str = ""
    next_run: str = ""
    resume_point: str = ""

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "ExecutionBlock":
        if not isinstance(data, dict):
            raise ValidationError("root must be an object")

        identity = data.get("identity")
        execution = data.get("execution")
        constraints = data.get("constraints")
        friction = data.get("friction")
        output = data.get("output")
        review = data.get("review", {})

        for name, section in {
            "identity": identity,
            "execution": execution,
            "constraints": constraints,
            "friction": friction,
            "output": output,
            "review": review,
        }.items():
            if not isinstance(section, dict):
                raise ValidationError(f"{name} must be an object")

        priority = identity.get("priority_level")
        minutes = execution.get("time_box_minutes")
        branching = constraints.get("max_branching", 1)
        collapse = friction.get("collapse_after_minutes", 15)

        if isinstance(priority, bool) or not isinstance(priority, int) or priority < 1:
            raise ValidationError("identity.priority_level must be an integer >= 1")
        if isinstance(minutes, bool) or not isinstance(minutes, int) or not 1 <= minutes <= 1_440:
            raise ValidationError("execution.time_box_minutes must be within 1..1440")
        if branching != 1:
            raise ValidationError("constraints.max_branching must equal 1")
        if isinstance(collapse, bool) or not isinstance(collapse, int) or not 1 <= collapse <= minutes:
            raise ValidationError(
                "friction.collapse_after_minutes must be within 1..time_box_minutes"
            )

        return cls(
            block_id=req(data.get("block_id"), "block_id", max_length=200),
            block_name=req(identity.get("block_name"), "identity.block_name"),
            mission=req(identity.get("mission"), "identity.mission"),
            strategic_role=req(
                identity.get("strategic_role"),
                "identity.strategic_role",
            ),
            priority_level=priority,
            objective=req(execution.get("objective"), "execution.objective"),
            next_action=req(execution.get("next_action"), "execution.next_action"),
            proof_required=req(
                execution.get("proof_required"),
                "execution.proof_required",
            ),
            stop_condition=req(
                execution.get("stop_condition"),
                "execution.stop_condition",
            ),
            time_box_minutes=minutes,
            ignore=strings(constraints.get("ignore", []), "constraints.ignore"),
            anti_patterns=strings(
                constraints.get("anti_patterns", []),
                "constraints.anti_patterns",
            ),
            max_branching=branching,
            allowed_scope=req(
                constraints.get("allowed_scope"),
                "constraints.allowed_scope",
            ),
            soft_blockers=strings(
                friction.get("soft_blockers", []),
                "friction.soft_blockers",
            ),
            hard_blockers=strings(
                friction.get("hard_blockers", []),
                "friction.hard_blockers",
            ),
            fallback_action=req(
                friction.get("fallback_action"),
                "friction.fallback_action",
            ),
            collapse_after_minutes=collapse,
            deliverable=req(output.get("deliverable"), "output.deliverable"),
            success_metric=req(
                output.get("success_metric"),
                "output.success_metric",
            ),
            minimum_viable_output=req(
                output.get("minimum_viable_output"),
                "output.minimum_viable_output",
            ),
            main_learning=str(review.get("main_learning", "")).strip(),
            next_run=str(review.get("next_run", "")).strip(),
            resume_point=str(review.get("resume_point", "")).strip(),
        )

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class ExecutionKernel:
    def __init__(self, store: Any):
        self.store = store

    def start(self, block: ExecutionBlock) -> None:
        self.store.start(block)

    def record_friction(self, block: ExecutionBlock, kind: str, detail: str) -> str:
        if kind not in {"soft", "hard"}:
            raise ValidationError("friction kind must be soft or hard")
        self.store.friction(
            block.block_id,
            kind,
            req(detail, "detail"),
            block.fallback_action,
        )
        return block.fallback_action

    def resume(self, block: ExecutionBlock, reason: str) -> None:
        self.store.resume(block.block_id, req(reason, "reason"))

    def complete(self, block: ExecutionBlock, proof: str) -> None:
        self.store.complete(block.block_id, req(proof, "proof"))

    def review(self, block: ExecutionBlock) -> None:
        for field_name in ("main_learning", "next_run", "resume_point"):
            req(getattr(block, field_name), f"review.{field_name}")
        self.store.review(block)
