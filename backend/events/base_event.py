from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any


def _now_utc() -> datetime:
    return datetime.now(timezone.utc)


@dataclass
class BaseEvent:
    tenant_id: str
    user_id: int | None
    event_type: str
    payload: dict[str, Any]
    occurred_at: datetime = field(default_factory=_now_utc)
