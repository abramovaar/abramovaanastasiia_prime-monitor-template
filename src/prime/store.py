
"""Локальное хранилище внешних данных."""

import sqlite3
from datetime import date
from pathlib import Path


DEFAULT_DB_PATH = Path("data/fx_rates.sqlite")


def connect(db_path: Path = DEFAULT_DB_PATH) -> sqlite3.Connection:
    """Открыть SQLite-базу и создать таблицы, если их ещё нет."""

    db_path.parent.mkdir(parents=True, exist_ok=True)

    connection = sqlite3.connect(db_path)

    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS fx_rates (
            requested_day TEXT NOT NULL,
            currency TEXT NOT NULL,
            rate_date TEXT NOT NULL,
            rate REAL NOT NULL,
            PRIMARY KEY (requested_day, currency)
        )
        """
    )

    return connection


def get_rate(
    connection: sqlite3.Connection,
    day: date,
    currency: str,
) -> dict | None:
    """Вернуть сохранённый курс или None, если его ещё нет."""

    row = connection.execute(
        """
        SELECT
            requested_day,
            rate_date,
            currency,
            rate
        FROM fx_rates
        WHERE requested_day = ?
          AND currency = ?
        """,
        (
            day.isoformat(),
            currency,
        ),
    ).fetchone()

    if row is None:
        return None

    return {
        "requested_day": date.fromisoformat(row[0]),
        "rate_date": date.fromisoformat(row[1]),
        "currency": row[2],
        "rate": row[3],
    }


def save_rate(
    connection: sqlite3.Connection,
    rate: dict,
) -> None:
    """Сохранить курс без создания дублей."""

    connection.execute(
        """
        INSERT INTO fx_rates (
            requested_day,
            currency,
            rate_date,
            rate
        )
        VALUES (?, ?, ?, ?)
        ON CONFLICT (requested_day, currency)
        DO UPDATE SET
            rate_date = excluded.rate_date,
            rate = excluded.rate
        """,
        (
            rate["requested_day"].isoformat(),
            rate["currency"],
            rate["rate_date"].isoformat(),
            rate["rate"],
        ),
    )

    connection.commit()

    