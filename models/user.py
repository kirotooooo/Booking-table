from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime


@dataclass(slots=True)
class User:

    id: int = None

    telegram_id: str | None = None
    phone: str | None = None

    full_name: str | None = None

    role: str = "user"
    is_active: bool = True

    created_at: datetime | None = None
    updated_at: datetime | None = None

