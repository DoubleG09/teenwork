import sys
from db.connection import get_connection


def migrate(file_name):
    with open(file_name, "r", encoding="utf-8") as f:
        text = f.read()
    with get_connection() as conn:
        for command in text.split(";"):
            if command.strip() != "":
                conn.execute(command)
    print("Миграция выполнена:", file_name)


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Использование: python -m db.migrate db\\файл.sql")
    else:
        migrate(sys.argv[1])