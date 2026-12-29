"""A workflow is the protocol as the user sees it: an ordered list of named, plain-language steps.

The `Runner` walks the steps. Before each step it asks the gate (which may hold it for Pause, Step
or Run-to-here); inside a step, every motion segment asks the gate again. It reports what happens
as events, which the timeline records and the server forwards to the page.
"""

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Awaitable, Callable, Optional

from src.twin.gate import Gate, RunState, StopRun


class StepStatus(str, Enum):
    WAITING = "waiting"
    RUNNING = "running"
    DONE = "done"
    WARNING = "warning"     # finished, but something was flagged (e.g. a collision warning)
    FAILED = "failed"
    STOPPED = "stopped"     # the user pressed Stop: nothing went wrong
    NOT_RUN = "not_run"


@dataclass
class Step:
    id: str
    label: str
    kind: str
    params: dict
    action: Callable[["RunContext"], Awaitable[None]]
    status: StepStatus = StepStatus.WAITING
    problems: list[str] = field(default_factory=list)
    say: str = ""           # the label in the words of a person, if the label is a line of code
    round: str = ""         # "column 7 of 12", if the step runs again and again


@dataclass
class Workflow:
    name: str
    steps: list[Step]


@dataclass
class RunContext:
    workcell: Any
    gate: Gate
    clock: Any
    timeline: Any
    step_index: int = -1
    arm: Any = None
    on_event: Optional[Callable[[dict], None]] = None
    # Asked before every arm segment with (axis, target); returns (moving part, obstacle) or None.
    check_segment: Optional[Callable[[str, float], Optional[tuple[str, str]]]] = None
    current_step: Optional["Step"] = None

    def emit(self, kind: str, **fields) -> None:
        if self.timeline is not None:
            self.timeline.record(kind, **fields)
        if self.on_event is not None:
            self.on_event({"type": kind, **fields})

    def flag(self, text: str, objects: list[str], **where) -> None:
        """A problem the user must see: noted on the current step (which will end as WARNING),
        sent to "What stopped the run", and the run pauses itself. Play continues."""
        if self.current_step is not None:
            self.current_step.problems.append(text)
            self.current_step.status = StepStatus.WARNING   # shown at once; stays when it ends
        self.emit("problem", step_index=self.step_index, text=text, objects=objects, **where)
        self.gate.pause()


class Runner:
    def __init__(self, workflow: Workflow, ctx: RunContext) -> None:
        self.workflow = workflow
        self.ctx = ctx

    async def run(self) -> RunState:
        steps, ctx, gate = self.workflow.steps, self.ctx, self.ctx.gate
        index = 0
        try:
            for index, step in enumerate(steps):
                ctx.step_index, ctx.current_step = index, step
                await gate.at_step_start(index)
                step.status = StepStatus.RUNNING
                ctx.emit("step_started", index=index, label=step.label)
                try:
                    await step.action(ctx)
                except StopRun:
                    step.status = StepStatus.FAILED
                    step.problems.append("stopped during this step")
                    ctx.emit("step_finished", index=index, status=step.status.value)
                    raise
                except Exception as error:  # a step that breaks ends the run, visibly
                    text = f"{type(error).__name__}: {error}"
                    step.status = StepStatus.FAILED
                    step.problems.append(text)
                    ctx.emit("problem", step_index=index, text=text, objects=[])
                    ctx.emit("step_finished", index=index, status=step.status.value)
                    self._not_run(index + 1)
                    gate.stop()
                    ctx.emit("run_stopped", index=index)
                    return RunState.STOPPED
                step.status = StepStatus.WARNING if step.problems else StepStatus.DONE
                ctx.emit("step_finished", index=index, status=step.status.value)
                gate.step_finished()
        except StopRun:
            self._not_run(index)
            ctx.emit("run_stopped", index=index)
            return RunState.STOPPED
        gate.finish()
        ctx.emit("run_done")
        return RunState.DONE

    def _not_run(self, start: int) -> None:
        for step in self.workflow.steps[start:]:
            if step.status is StepStatus.WAITING:
                step.status = StepStatus.NOT_RUN
