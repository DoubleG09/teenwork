import os
from db.connection import get_connection

SCHEMA_FILE = os.path.join("db", "schema.sql")


def init_db():
    with open(SCHEMA_FILE, "r", encoding="utf-8") as f:
        text = f.read()
    # выполняем команды по одной
    commands = text.split(";")
    with get_connection() as conn:
        for command in commands:
            if command.strip() != "":
                conn.execute(command)
    print("Таблицы созданы")


if __name__ == "__main__":
    init_db()