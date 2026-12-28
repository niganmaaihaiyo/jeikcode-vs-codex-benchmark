"""Simple synchronous Pub/Sub EventBus for pipeline lifecycle hooks."""

from __future__ import annotations

from collections import defaultdict
from typing import Callable

from flowkit.models import EventRecord

EventListener = Callable[[EventRecord], None]


class EventBus:
    """Publishes EventRecord instances to registered listeners."""

    def __init__(self) -> None:
        self._listeners: dict[str, list[EventListener]] = defaultdict(list)
        self.history: list[EventRecord] = []

    def subscribe(self, event_type: str, listener: EventListener) -> None:
        """Register a listener for a specific event_type or '*' for all events."""
        self._listeners[event_type].append(listener)

    def unsubscribe(self, event_type: str, listener: EventListener) -> None:
        listeners = self._listeners.get(event_type, [])
        if listener in listeners:
            listeners.remove(listener)

    def emit(self, event: EventRecord) -> None:
        self.history.append(event)
        for listener in list(self._listeners.get(event.event_type, [])):
            listener(event)
        for listener in list(self._listeners.get("*", [])):
            listener(event)

    def events_of_type(self, event_type: str) -> list[EventRecord]:
        return [e for e in self.history if e.event_type == event_type]

    def clear_history(self) -> None:
        self.history.clear()
