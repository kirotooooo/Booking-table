from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Any, Iterable, Mapping, Sequence

import psycopg2
from dotenv import load_dotenv
from psycopg2 import sql
from psycopg2.extensions import connection as PgConnection


def _env(name: str, default: str) -> str:
    value = os.getenv(name)
    return value if value not in (None, "") else default


@dataclass(frozen=True)
class PgConfig:
    host: str = "localhost"
    port: int = 5432
    user: str = "postgres"
    password: str = "YvdZW-8iGE"
    dbname: str = "restaurant_booking"
    sslmode: str = "prefer"
    connect_timeout: int = 5

    @staticmethod
    def from_env(load_env_file: bool = True) -> "PgConfig":
        if load_env_file:
            load_dotenv()
        return PgConfig(
            host=_env("PGHOST", "localhost"),
            port=int(_env("PGPORT", "5432")),
            user=_env("PGUSER", "postgres"),
            password=_env("PGPASSWORD", "YvdZW-8iGE"),
            dbname=_env("PGDATABASE", "restaurant_booking"),
            sslmode=_env("PGSSLMODE", "prefer"),
            connect_timeout=int(_env("PGCONNECT_TIMEOUT", "5")),
        )


class PostgresDriver:
    """
    Чистый драйвер для PostgreSQL с поддержкой контекстного менеджера.
    """
    def __init__(self, config: PgConfig | None = None, *, autocommit: bool = False):
        self._config = config or PgConfig.from_env(load_env_file=True)
        self._autocommit = autocommit
        self._connection: PgConnection | None = None

        self._ensure_database_exists()

    def __enter__(self):
        if self._connection is None or self._connection.closed:
            self._connection = self.connect()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        if self._connection is not None:
            try:
                self._connection.close()
            except Exception:
                pass
            self._connection = None
        return False

    def connect(self) -> PgConnection:
        conn = psycopg2.connect(
            host=self._config.host,
            port=self._config.port,
            user=self._config.user,
            password=self._config.password,
            dbname=self._config.dbname,
            sslmode=self._config.sslmode,
            connect_timeout=self._config.connect_timeout,
        )
        conn.autocommit = self._autocommit
        return conn

    def _ensure_database_exists(self):
        """Проверяет наличие базы данных и создает её, если она отсутствует."""
        conn = None
        try:
            conn = psycopg2.connect(
                host=self._config.host,
                port=self._config.port,
                user=self._config.user,
                password=self._config.password,
                dbname="postgres",  # Важно: подключаемся к дефолтной БД
                connect_timeout=self._config.connect_timeout
            )
            conn.autocommit = True
            with conn.cursor() as cur:
                # Проверяем, существует ли база
                cur.execute("SELECT 1 FROM pg_catalog.pg_database WHERE datname = %s", (self._config.dbname,))
                exists = cur.fetchone()

                if not exists:
                    print(f"🛠 База данных '{self._config.dbname}' не найдена. Создаю...")
                    # Имя базы данных нельзя передавать через параметры %s, используем sql.Identifier
                    cur.execute(sql.SQL("CREATE DATABASE {}").format(
                        sql.Identifier(self._config.dbname)
                    ))
                    print(f"✅ База данных '{self._config.dbname}' успешно создана.")
        except Exception as e:
            print(f"❌ Ошибка при проверке/создании базы данных: {e}")
        finally:
            if conn:
                conn.close()
    def create(self, table: str, data: dict, *, schema: str = "public", 
               returning: list[str] | None = None) -> tuple | None:
        """Создаёт одну запись и возвращает указанные поля (если нужно)"""
        if not data:
            raise ValueError("data не может быть пустым")

        columns = list(data.keys())
        values = list(data.values())

        ret_clause = ""
        if returning:
            ret_clause = f" RETURNING {', '.join(f'{col}' for col in returning)}"

        placeholders = ", ".join(["%s"] * len(columns))
        col_names = ", ".join(f'"{col}"' for col in columns)

        query = f"INSERT INTO {schema}.{table} ({col_names}) VALUES ({placeholders}){ret_clause}"

        conn = self.connect()
        try:
            with conn.cursor() as cur:
                cur.execute(query, values)
                result = cur.fetchone() if returning else None
            if not conn.autocommit:
                conn.commit()
            return result
        except Exception as e:
            if not conn.autocommit:
                conn.rollback()
            print(f"❌ Ошибка INSERT в {table}: {e}")
            raise
        finally:
            if not self._autocommit:
                conn.close()

    def execute(self, query: str | sql.SQL, params: Sequence[Any] | None = None) -> None:
        conn = self.connect()
        try:
            with conn.cursor() as cur:
                cur.execute(query, params)
            if not conn.autocommit:
                conn.commit()
        except Exception:
            if not conn.autocommit:
                conn.rollback()
            raise
        finally:
            if not self._autocommit:
                conn.close()

    def fetchone(self, query: str | sql.SQL, params: Sequence[Any] | None = None) -> tuple | None:
        conn = self.connect()
        try:
            with conn.cursor() as cur:
                cur.execute(query, params)
                return cur.fetchone()
        finally:
            conn.close()

    def fetchall(self, query: str | sql.SQL, params: Sequence[Any] | None = None) -> list[tuple]:
        conn = self.connect()
        try:
            with conn.cursor() as cur:
                cur.execute(query, params)
                return cur.fetchall()
        finally:
            conn.close()

    def create_table_from_model(self, model_class) -> bool:
        if not hasattr(model_class, '__dataclass_fields__'):
            raise TypeError(f"{model_class.__name__} не является dataclass")

        table_name = model_class.__name__.lower()

        columns = []
        for name, field in model_class.__dataclass_fields__.items():
            py_type = field.type
            if hasattr(py_type, '__origin__'):
                py_type = getattr(py_type, '__args__', [str])[0]

            pg_type = self._python_type_to_postgres(py_type)

            if name.lower() == 'id':
                columns.append('"id" SERIAL PRIMARY KEY')
                continue

            nullable = "NULL" if field.default is None else "NOT NULL"
            columns.append(f'"{name}" {pg_type} {nullable}')

        if 'created_at' not in model_class.__dataclass_fields__:
            columns.append('"created_at" TIMESTAMP DEFAULT CURRENT_TIMESTAMP')
        if 'updated_at' not in model_class.__dataclass_fields__:
            columns.append('"updated_at" TIMESTAMP DEFAULT CURRENT_TIMESTAMP')

        columns_sql = ",\n    ".join(columns)

        create_sql = f"""
        CREATE TABLE IF NOT EXISTS public.{table_name} (
            {columns_sql}
        );
        """

        try:
            self.execute(create_sql)
            print(f"✅ Таблица '{table_name}' успешно создана (или уже существовала)")
            return True
        except Exception as e:
            print(f"❌ Ошибка при создании таблицы '{table_name}': {e}")
            return False

    def _python_type_to_postgres(self, py_type) -> str:
        type_map = {
            int: "INTEGER",
            str: "VARCHAR(255)",
            bool: "BOOLEAN",
            float: "REAL",
        }

        if isinstance(py_type, str):
            lower = py_type.lower()
            if "int" in lower: return "INTEGER"
            if "datetime" in lower or "date" in lower: return "TIMESTAMP"
            if "bool" in lower: return "BOOLEAN"
            return "VARCHAR(255)"

        return type_map.get(py_type, "VARCHAR(255)")