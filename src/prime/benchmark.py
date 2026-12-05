
"""Сравнение скорости PostgreSQL и ClickHouse для ДЗ-4."""

import argparse
import os
import statistics
import sys
import time
from datetime import date, datetime, time as dt_time, timedelta, timezone

from dotenv import find_dotenv, load_dotenv


POSTGRES_SQL = """
SELECT
    (paid_at AT TIME ZONE 'UTC')::date AS day,
    COUNT(*) AS attempts,
    COUNT(*) FILTER (WHERE status = 'success') AS successful,
    CAST(
        COALESCE(
            SUM(amount) FILTER (WHERE status = 'success'),
            0
        ) * 100
        AS BIGINT
    ) AS revenue_kopecks
FROM prime.payments
WHERE paid_at >= :start_ts
  AND paid_at < :end_ts
GROUP BY 1
ORDER BY 1
"""


CLICKHOUSE_SQL = """
SELECT
    toDate(paid_at, 'UTC') AS day,
    count() AS attempts,
    countIf(status = 'success') AS successful,
    toInt64(sumIf(amount, status = 'success') * 100) AS revenue_kopecks
FROM prime.payments
WHERE paid_at >= {start_ts:DateTime('UTC')}
  AND paid_at < {end_ts:DateTime('UTC')}
GROUP BY day
ORDER BY day
"""


def peak_mib() -> float:
    """Пик резидентной памяти текущего процесса, МиБ."""
    if sys.platform == "win32":
        import psutil

        return psutil.Process().memory_info().peak_wset / 2**20

    import resource

    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return peak / (2**20 if sys.platform == "darwin" else 2**10)


def boundaries(first_day: date, days: int = 7):
    """UTC-границы периода."""
    start_ts = datetime.combine(
        first_day,
        dt_time.min,
        tzinfo=timezone.utc,
    )

    end_ts = start_ts + timedelta(days=days)

    return start_ts, end_ts


def benchmark_postgres(first_day: date, repeats: int, days: int = 7) -> None:
    """Замер PostgreSQL в отдельном Python-процессе."""
    from sqlalchemy import create_engine, text

    load_dotenv(find_dotenv(usecwd=True))

    dsn = os.environ.get("PRIME_DSN")
    if not dsn:
        raise RuntimeError("В .env нет PRIME_DSN")

    start_ts, end_ts = boundaries(first_day, days)

    engine = create_engine(dsn)

    with engine.connect() as connection:
        # Прогрев — в результаты времени не входит.
        connection.execute(
            text(POSTGRES_SQL),
            {
                "start_ts": start_ts,
                "end_ts": end_ts,
            },
        ).fetchall()

        times = []

        for _ in range(repeats):
            started = time.perf_counter()

            rows = connection.execute(
                text(POSTGRES_SQL),
                {
                    "start_ts": start_ts,
                    "end_ts": end_ts,
                },
            ).fetchall()

            elapsed_ms = (time.perf_counter() - started) * 1000
            times.append(elapsed_ms)

    engine.dispose()

    print("База: PostgreSQL")
    print("Период:", first_day, "—", first_day + timedelta(days=days - 1))
    print("Строк получено:", len(rows))
    print("Повторы, мс:", [round(x, 2) for x in times])
    print("Медиана, мс:", round(statistics.median(times), 2))
    print("Пик памяти клиента, МиБ:", round(peak_mib(), 2))


def benchmark_clickhouse(first_day: date, repeats: int, days: int = 7) -> None:
    """Замер ClickHouse в отдельном Python-процессе."""
    import clickhouse_connect

    load_dotenv(find_dotenv(usecwd=True))

    host = os.environ.get("CH_HOST")
    port = os.environ.get("CH_PORT")
    database = os.environ.get("CH_DATABASE")
    user = os.environ.get("CH_USER")
    password = os.environ.get("CH_PASSWORD")

    if not all([host, port, database, user, password]):
        raise RuntimeError("В .env не хватает настроек CH_*")

    start_ts, end_ts = boundaries(first_day, days)

    client = clickhouse_connect.get_client(
        host=host,
        port=int(port),
        username=user,
        password=password,
        database=database,
        secure=True,
    )

    params = {
        "start_ts": start_ts,
        "end_ts": end_ts,
    }

    # Прогрев — в результаты времени не входит.
    client.query(
        CLICKHOUSE_SQL,
        parameters=params,
    ).result_rows

    times = []

    for _ in range(repeats):
        started = time.perf_counter()

        result = client.query(
            CLICKHOUSE_SQL,
            parameters=params,
        )
        rows = result.result_rows

        elapsed_ms = (time.perf_counter() - started) * 1000
        times.append(elapsed_ms)

    client.close()

    print("База: ClickHouse")
    print("Период:", first_day, "—", first_day + timedelta(days=days - 1))
    print("Строк получено:", len(rows))
    print("Повторы, мс:", [round(x, 2) for x in times])
    print("Медиана, мс:", round(statistics.median(times), 2))
    print("Пик памяти клиента, МиБ:", round(peak_mib(), 2))


def main() -> None:
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "database",
        choices=["postgres", "clickhouse"],
    )

    parser.add_argument(
        "--first-day",
        type=date.fromisoformat,
        required=True,
    )

    parser.add_argument(
        "--repeats",
        type=int,
        default=3,
    )

    parser.add_argument(
        "--days",
        type=int,
        default=7,
    )

    args = parser.parse_args()

    if args.database == "postgres":
        benchmark_postgres(args.first_day, args.repeats, args.days)
    else:
        benchmark_clickhouse(args.first_day, args.repeats, args.days)


if __name__ == "__main__":
    main()