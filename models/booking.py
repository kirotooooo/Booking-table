from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime


@dataclass(slots=True)
class Booking:
    user_id: int
    table_id: int

    starts_at: datetime
    ends_at: datetime

    guests_count: int

    id: int | None = None
    status: str = "active"
    comment: str | None = None

    created_at: datetime | None = None
    updated_at: datetime | None = None

