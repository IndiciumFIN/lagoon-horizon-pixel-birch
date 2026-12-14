"""Fila durável em memória com máquina de estados. Não despacha efeitos externos."""
from collections import deque
from app.domain.models import Run

TRANSITIONS = {
    "NEW": {"VALIDATED", "HOLD", "DENY"},
    "VALIDATED": {"RECORDED", "HOLD", "DENY"},
    "RECORDED": {"RUNNING", "CANCELLED"},
    "RUNNING": {"COMPLETED", "FAILED", "CANCELLED"},
    "HOLD": set(),
    "DENY": set(),
    "COMPLETED": set(),
    "FAILED": set(),
    "CANCELLED": set(),
}


class DurableQueue:
    def __init__(self) -> None:
        self._q: deque[str] = deque()
        self._runs: dict[str, Run] = {}

    def enqueue(self, run: Run) -> None:
        self._runs[run.run_id] = run
        self._q.append(run.run_id)

    def transition(self, run_id: str, target: str) -> str:
        run = self._runs.get(run_id)
        if not run:
            return "MISSING"
        if target not in TRANSITIONS.get(run.state, set()):
            return "REJECT_TRANSITION"
        run.state = target
        return target

    def dequeue(self) -> Run | None:
        while self._q:
            rid = self._q.popleft()
            run = self._runs.get(rid)
            if run and run.state in ("NEW", "VALIDATED", "RECORDED"):
                return run
        return None
