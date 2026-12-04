"""Подключение к учебной базе ПРАЙМ.

Строка подключения живёт в файле .env, а не в коде. Причина простая:
ноутбук вы покажете преподавателю, выложите на GitHub, отправите
однокурснику — и пароль поедет вместе с ним. Файл .env закрыт
в .gitignore и не уедет никуда.
"""

import os

from dotenv import find_dotenv, load_dotenv
from sqlalchemy import Engine, create_engine
import clickhouse_connect

def get_engine() -> Engine:
    """Вернуть движок SQLAlchemy к базе ПРАЙМ.

    Файл .env ищется вверх по дереву от текущей папки, поэтому функция
    работает и из корня проекта, и из notebooks/.
    """
    load_dotenv(find_dotenv(usecwd=True))

    dsn = os.environ.get("PRIME_DSN")
    if not dsn:
        raise RuntimeError(
            "Не найдена переменная PRIME_DSN. "
            "Скопируйте .env.example в .env и впишите строку, "
            "которую выдал бот курса по команде /db."
        )

    return create_engine(dsn)

def get_clickhouse_client():
    """Вернуть клиент для подключения к ClickHouse."""

    # читаем настройки из .env
    load_dotenv(find_dotenv(usecwd=True))

    # забираем параметры подключения
    host = os.environ.get("CH_HOST")
    port = os.environ.get("CH_PORT")
    database = os.environ.get("CH_DATABASE")
    user = os.environ.get("CH_USER")
    password = os.environ.get("CH_PASSWORD")

    # проверяем, что основные настройки есть
    if not all([host, port, database, user, password]):
        raise RuntimeError(
            "Не найдены настройки ClickHouse в .env. "
            "Получите их у бота курса командой /db."
        )

    # создаём клиент ClickHouse
    return clickhouse_connect.get_client(
        host=host,
        port=int(port),
        username=user,
        password=password,
        database=database,
        secure=True,
    )