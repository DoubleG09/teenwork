import os

import psycopg
from psycopg.rows import dict_row


def get_connection():
    # пароль берём из переменной окружения, в файле его нет
    password = os.environ.get("TEENWORK_DB_PASSWORD", "")
    if password == "":
        raise RuntimeError("Не задана переменная TEENWORK_DB_PASSWORD. "
                           "Выполните в PowerShell: . .\\env.ps1")
    settings = {
        "host": "localhost",
        "port": 5432,
        "dbname": "teenwork",
        "user": "postgres",
        "password": password,
    }
    # dict_row: строки из базы приходят словарями, как наши вакансии
    return psycopg.connect(**settings, row_factory=dict_row)