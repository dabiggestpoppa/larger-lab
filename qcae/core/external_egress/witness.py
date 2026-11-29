"""One chronological execution witness (A-002 §6/§7 qualification).

A-002 requires that the authority, the budget owner, the admission boundary,
the transport and settlement agree on *one* order of events for an execution.
Component-local event lists cannot prove that: two lists with matching
indices say nothing about causality between them.

This module provides a single recorder every component appends to. Each
record carries a witness-assigned sequence number taken under one lock, so the
combined order is a real total order across components, not a reconstruction.

This is an additive P3 qualification surface. It observes; it does not
authorize, spend or persist anything, and it is not a durable audit log.
"""

from __future__ import annotations

import threading
from dataclasses import dataclass, field
from types import MappingProxyType
from typing import Mapping, Optional

__all__ = [
    "ExecutionEvent",
    "ExecutionWitness",
    "InMemoryExecutionWitness",
    "record",
]


@dataclass(frozen=True)
class ExecutionEvent:
    """One observed execution event with its position in the run's order."""

    sequence: int
    component: str
    operation: str
    fields: Mapping[str, object] = field(default_factory=lambda: MappingProxyType({}))

    def get(self, name: str, default: object = None) -> object:
        return self.fields.get(name, default)


class ExecutionWitness:
    """Append-only recorder shared by every component of one run."""

    def record(self, component: str, operation: str, **fields: object) -> int:
        raise NotImplementedError

    def events(self) -> tuple:
        raise NotImplementedError

    def clear(self) -> None:
        raise NotImplementedError


class InMemoryExecutionWitness(ExecutionWitness):
    """Thread-safe in-memory witness (offline qualification only, not durable)."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._events: list = []

    def record(self, component: str, operation: str, **fields: object) -> int:
        with self._lock:
            sequence = len(self._events)
            self._events.append(
                ExecutionEvent(
                    sequence=sequence,
                    component=component,
                    operation=operation,
                    fields=MappingProxyType(dict(fields)),
                )
            )
            return sequence

    def events(self) -> tuple:
        with self._lock:
            return tuple(self._events)

    def operations(self) -> tuple:
        return tuple(event.operation for event in self.events())

    def clear(self) -> None:
        with self._lock:
            self._events.clear()


def record(
    witness: Optional[ExecutionWitness],
    component: str,
    operation: str,
    **fields: object,
) -> None:
    """Record one event when a witness is configured; otherwise do nothing."""
    if witness is None:
        return
    witness.record(component, operation, **fields)
