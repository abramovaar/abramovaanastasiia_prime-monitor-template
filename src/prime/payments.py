
"""Расчёт платежей для ДЗ-4."""

from datetime import date, datetime, time, timedelta, timezone

from sqlalchemy import text

from prime.config import get_clickhouse_client, get_engine


def get_postgres_week(first_day: date) -> list[dict]:
    """Посчитать показатели платежей за 7 дней в PostgreSQL."""

    # считаем границы недели
    after_last_day = first_day + timedelta(days=7)

    # переводим даты в полночь UTC
    start_ts = datetime.combine(
        first_day,
        time.min,
        tzinfo=timezone.utc,
    )
    end_ts = datetime.combine(
        after_last_day,
        time.min,
        tzinfo=timezone.utc,
    )

    # считаем показатели сразу в базе
    query = text("""
        SELECT
            (paid_at AT TIME ZONE 'UTC')::date AS day,
            COUNT(*) AS attempts,
            COUNT(*) FILTER (
                WHERE status = 'success'
            ) AS successful,
            (
                COALESCE(
                    SUM(
                        CASE
                            WHEN status = 'success' THEN amount
                            ELSE 0
                        END
                    ),
                    0
                ) * 100
            )::bigint AS revenue_kopecks
        FROM prime.payments
        WHERE paid_at >= :start_ts
          AND paid_at < :end_ts
        GROUP BY 1
        ORDER BY 1
    """)

    # выполняем запрос
    engine = get_engine()

    with engine.connect() as connection:
        rows = connection.execute(
            query,
            {
                "start_ts": start_ts,
                "end_ts": end_ts,
            },
        ).mappings().all()

    # превращаем строки базы в словарь по датам
    rows_by_day = {
        row["day"]: dict(row)
        for row in rows
    }

    # гарантируем ровно 7 дней,
    # даже если в какой-то день платежей не было
    result = []

    for i in range(7):
        day = first_day + timedelta(days=i)

        result.append(
            rows_by_day.get(
                day,
                {
                    "day": day,
                    "attempts": 0,
                    "successful": 0,
                    "revenue_kopecks": 0,
                },
            )
        )

    return result




def get_clickhouse_week(first_day: date) -> list[dict]:
    """Посчитать показатели платежей за 7 дней в ClickHouse."""

    # считаем границы недели
    after_last_day = first_day + timedelta(days=7)

    # переводим даты в полночь UTC
    start_ts = datetime.combine(
        first_day,
        time.min,
        tzinfo=timezone.utc,
    )
    end_ts = datetime.combine(
        after_last_day,
        time.min,
        tzinfo=timezone.utc,
    )

    # считаем показатели сразу в базе
    query = """
        SELECT
            toDate(paid_at, 'UTC') AS day,
            count() AS attempts,
            countIf(status = 'success') AS successful,
            toInt64(
                sumIf(amount, status = 'success') * 100
            ) AS revenue_kopecks
        FROM prime.payments
        WHERE paid_at >= {start_ts:DateTime('UTC')}
          AND paid_at < {end_ts:DateTime('UTC')}
        GROUP BY day
        ORDER BY day
    """

    # выполняем запрос
    client = get_clickhouse_client()

    try:
        query_result = client.query(
            query,
            parameters={
                "start_ts": start_ts,
                "end_ts": end_ts,
            },
        )
    finally:
        client.close()

    # превращаем строки ClickHouse в словари
    rows = [
        dict(zip(query_result.column_names, row))
        for row in query_result.result_rows
    ]

    # превращаем строки базы в словарь по датам
    rows_by_day = {
        row["day"]: row
        for row in rows
    }

    # гарантируем ровно 7 дней,
    # даже если в какой-то день платежей не было
    result = []

    for i in range(7):
        day = first_day + timedelta(days=i)

        result.append(
            rows_by_day.get(
                day,
                {
                    "day": day,
                    "attempts": 0,
                    "successful": 0,
                    "revenue_kopecks": 0,
                },
            )
        )

    return result



def compare_databases(first_day: date) -> list[dict]:
    """Сверить показатели PostgreSQL и ClickHouse за одну неделю."""

    postgres_rows = get_postgres_week(first_day)
    clickhouse_rows = get_clickhouse_week(first_day)

    metrics = (
        "attempts",
        "successful",
        "revenue_kopecks",
    )

    for postgres_row, clickhouse_row in zip(
        postgres_rows,
        clickhouse_rows,
        strict=True,
    ):
        day = postgres_row["day"]

        # сначала проверяем, что сравниваем один и тот же день
        if day != clickhouse_row["day"]:
            raise RuntimeError(
                "Расхождение дат: "
                f"PostgreSQL={day}, "
                f"ClickHouse={clickhouse_row['day']}"
            )

        # затем сверяем три показателя
        for metric in metrics:
            if postgres_row[metric] != clickhouse_row[metric]:
                raise RuntimeError(
                    f"Расхождение за {day}: {metric}: "
                    f"PostgreSQL={postgres_row[metric]}, "
                    f"ClickHouse={clickhouse_row[metric]}"
                )

    return postgres_rows



