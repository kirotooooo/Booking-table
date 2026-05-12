from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime


@dataclass(slots=True)
class Table:


    id: int | None = None

    number: int | None = None
    name: str | None = None

    capacity: int = 2
    area: str | None = None
    description: str | None = None

    is_active: bool = True
    created_at: datetime | None = None
    updated_at: datetime | None = None

