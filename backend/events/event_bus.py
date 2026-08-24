import logging
from collections import defaultdict
from typing import Callable

from backend.events.base_event import BaseEvent

logger = logging.getLogger(__name__)

Handler = Callable[[BaseEvent], None]


class EventBus:
    def __init__(self) -> None:
        self._handlers: dict[str, list[Handler]] = defaultdict(list)

    def subscribe(self, event_type: str, handler: Handler) -> None:
        self._handlers[event_type].append(handler)

    def publish(self, event: BaseEvent) -> None:
        for handler in self._handlers.get(event.event_type, []):
            try:
                handler(event)
            except Exception:
                logger.exception(
                    "Handler %s falló para evento %s",
                    handler.__name__,
                    event.event_type,
                )


bus = EventBus()
