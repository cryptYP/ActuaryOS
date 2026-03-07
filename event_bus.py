"""Event bus — pub/sub for optional tool integrations (Lyria, etc.)."""

from collections import defaultdict
from typing import Callable, Any


class EventBus:
    def __init__(self):
        self._subscribers: dict[str, list[Callable]] = defaultdict(list)

    def subscribe(self, event: str, handler: Callable) -> None:
        self._subscribers[event].append(handler)

    def unsubscribe(self, event: str, handler: Callable) -> None:
        self._subscribers[event] = [h for h in self._subscribers[event] if h is not handler]

    def emit(self, event: str, data: Any = None) -> None:
        for handler in self._subscribers.get(event, []):
            handler(data)


bus = EventBus()
