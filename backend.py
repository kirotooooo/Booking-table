from pg_driver import PostgresDriver
from models.user import User
from models.tables import Table
from models.booking import Booking
from datetime import datetime
from typing import List, Optional, Dict


def init_db():
    with PostgresDriver() as db:
        db.create_table_from_model(User)
        db.create_table_from_model(Table)
        db.create_table_from_model(Booking)


init_db()

def create_user(telegram_id: str, phone: str = None, full_name: str = None, role: str = "client") -> Optional[Dict]:
    data = {
        "telegram_id": telegram_id,
        "phone": phone,
        "full_name": full_name,
        "role": role,
        "is_active": True
    }
    with PostgresDriver() as db:
        result = db.create("user", data, returning=["id", "telegram_id", "full_name", "created_at"])
        if result:
            print(f"✅ Пользователь создан: {result[1]} (id={result[0]})")
            return {"id": result[0], "telegram_id": result[1], "full_name": result[2], "created_at": result[3]}
    return None


def get_all_users() -> List[Dict]:
    with PostgresDriver() as db:
        rows = db.fetchall('SELECT * FROM "user"')
        if not rows:
            return []
        columns = ["id", "telegram_id", "phone", "full_name", "role", "is_active", "created_at", "updated_at"]
        return [dict(zip(columns, row)) for row in rows]


def get_user_by_id(user_id: int) -> Optional[Dict]:
    with PostgresDriver() as db:
        row = db.fetchone('SELECT * FROM "user" WHERE id = %s', (user_id,))
        if not row:
            return None
        columns = ["id", "telegram_id", "phone", "full_name", "role", "is_active", "created_at", "updated_at"]
        return dict(zip(columns, row))


def update_user(user_id: int, **kwargs) -> bool:
    if not kwargs:
        return False
    with PostgresDriver() as db:
        set_clause = ", ".join(f'"{k}" = %s' for k in kwargs)
        db.execute(f'UPDATE "user" SET {set_clause} WHERE id = %s', list(kwargs.values()) + [user_id])
        return True


def delete_user(user_id: int) -> bool:
    with PostgresDriver() as db:
        db.execute('DELETE FROM "user" WHERE id = %s', (user_id,))
        return True

def get_user_bookings(telegram_id: str) -> List[Dict]:
    """Возвращает список будущих бронирований пользователя."""
    with PostgresDriver() as db:
        query = """
            SELECT b.id, b.starts_at, t.number as table_number
            FROM booking b
            JOIN "user" u ON b.user_id = u.id
            JOIN "table" t ON b.table_id = t.id
            WHERE u.telegram_id = %s AND b.starts_at > NOW()
            ORDER BY b.starts_at ASC
        """
        rows = db.fetchall(query, (telegram_id,))
        if not rows:
            return []
        columns = ["id", "starts_at", "table_number"]
        return [dict(zip(columns, row)) for row in rows]


def delete_booking(booking_id: int) -> bool:
    """Удаляет запись о бронировании из БД."""
    with PostgresDriver() as db:
        try:
            db.execute('DELETE FROM booking WHERE id = %s', (booking_id,))
            return True
        except Exception as e:
            print(f"❌ Ошибка при удалении брони {booking_id}: {e}")
            return False


def create_table(number: int, name: str = None, capacity: int = 4, area: str = None,
                 description: str = None, is_active: bool = True) -> Optional[Dict]:
    data = {"number": number, "name": name, "capacity": capacity, "area": area,
            "description": description, "is_active": is_active}
    with PostgresDriver() as db:
        result = db.create("table", data, returning=["id", "number", "name", "capacity", "created_at"])
        if result:
            print(f"✅ Столик №{number} создан (id={result[0]})")
            return {"id": result[0], "number": result[1], "name": result[2],
                    "capacity": result[3], "created_at": result[4]}
    return None


def get_all_tables() -> List[Dict]:
    with PostgresDriver() as db:
        rows = db.fetchall('SELECT * FROM "table" ORDER BY number')
        if not rows:
            return []
        columns = ["id", "number", "name", "capacity", "area", "description", "is_active", "created_at", "updated_at"]
        return [dict(zip(columns, row)) for row in rows]


def get_table_by_id(table_id: int) -> Optional[Dict]:
    with PostgresDriver() as db:
        row = db.fetchone('SELECT * FROM "table" WHERE id = %s', (table_id,))
        if not row:
            return None
        columns = ["id", "number", "name", "capacity", "area", "description", "is_active", "created_at", "updated_at"]
        return dict(zip(columns, row))


def update_table(table_id: int, **kwargs) -> bool:
    if not kwargs:
        return False
    with PostgresDriver() as db:
        set_clause = ", ".join(f'"{k}" = %s' for k in kwargs)
        db.execute(f'UPDATE "table" SET {set_clause} WHERE id = %s', list(kwargs.values()) + [table_id])
        return True


def delete_table(table_id: int) -> bool:
    with PostgresDriver() as db:
        db.execute('DELETE FROM "table" WHERE id = %s', (table_id,))
        return True

def check_table_availability(table_id: int, starts_at: datetime, ends_at: datetime) -> bool:
    with PostgresDriver() as db:
        query = """
            SELECT COUNT(*) 
            FROM booking 
            WHERE table_id = %s 
              AND status != 'cancelled'
              AND ((starts_at < %s AND ends_at > %s) 
                OR (starts_at < %s AND ends_at > %s))
        """
        result = db.fetchone(query, (table_id, ends_at, starts_at, starts_at, ends_at))
        return (result[0] if result else 0) == 0


def create_booking(user_id: int, table_id: int, starts_at: datetime, ends_at: datetime,
                   guests_count: int = 2, status: str = "active", comment: str = None) -> Optional[Dict]:
    if not check_table_availability(table_id, starts_at, ends_at):
        print(f"❌ Столик {table_id} уже занят на это время!")
        return None

    data = {"user_id": user_id, "table_id": table_id, "starts_at": starts_at,
            "ends_at": ends_at, "guests_count": guests_count, "status": status, "comment": comment}
    
    with PostgresDriver() as db:
        result = db.create("booking", data, returning=["id", "user_id", "table_id", "starts_at", "status"])
        if result:
            print(f"✅ Бронирование создано (id={result[0]})")
            return {"id": result[0], "user_id": result[1], "table_id": result[2],
                    "starts_at": result[3], "status": result[4]}
    return None


def get_all_bookings() -> List[Dict]:
    with PostgresDriver() as db:
        # Явно перечисляем все нужные поля из b (booking)
        query = """
            SELECT 
                b.id, 
                b.user_id, 
                b.table_id, 
                b.starts_at, 
                b.ends_at, 
                b.guests_count,
                b.status, 
                b.comment, 
                u.full_name as user_name
            FROM booking b
            LEFT JOIN "user" u ON b.user_id = u.id
            LEFT JOIN "table" t ON b.table_id = t.id
            ORDER BY b.starts_at DESC
        """
        rows = db.fetchall(query)
        if not rows:
            return []

        columns = [
            "id", "user_id", "table_id", "starts_at", "ends_at",
            "guests_count", "status", "comment", "user_name", "table_number"
        ]
        return [dict(zip(columns, row)) for row in rows]


def get_booking_by_id(booking_id: int) -> Optional[Dict]:
    with PostgresDriver() as db:
        row = db.fetchone('SELECT * FROM booking WHERE id = %s', (booking_id,))
        if not row:
            return None
        columns = ["id", "user_id", "table_id", "starts_at", "ends_at", "guests_count",
                   "status", "comment", "created_at"]
        return dict(zip(columns, row))


def is_table_number_exists(number: int) -> bool:
    """Проверяет, существует ли уже столик с таким номером."""
    with PostgresDriver() as db:
        row = db.fetchone('SELECT id FROM "table" WHERE number = %s', (number,))
        return row is not None


def update_booking(booking_id: int, **kwargs) -> bool:
    if not kwargs:
        return False
    with PostgresDriver() as db:
        set_clause = ", ".join(f'"{k}" = %s' for k in kwargs)
        db.execute(f'UPDATE booking SET {set_clause} WHERE id = %s', list(kwargs.values()) + [booking_id])
        return True


def delete_booking(booking_id: int) -> bool:
    with PostgresDriver() as db:
        db.execute('DELETE FROM booking WHERE id = %s', (booking_id,))
        return True