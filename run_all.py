import os
import subprocess
import sys

# что запускаем: подпись и команда (запуск из корня проекта, тем же Python)
CHECKS = [
    ("Консоль, аналитика, JSON и CSV (check.py)", ["check.py"]),
    ("База данных (db.test_db)", ["-m", "db.test_db"]),
    ("Сайт и API (check_api.py)", ["check_api.py"]),
]


def run_one(title, arguments):
    print("=== " + title + " ===")
    env = dict(os.environ)
    # чтобы русский текст не ломался при передаче вывода
    env["PYTHONIOENCODING"] = "utf-8"
    result = subprocess.run([sys.executable] + arguments, capture_output=True,
                            text=True, encoding="utf-8", errors="replace", env=env)

    passed = 0
    errors = 0
    for line in result.stdout.splitlines():
        if line.startswith("OK"):
            passed = passed + 1
        elif line.startswith("ОШИБКА"):
            errors = errors + 1
            print("  ", line)

    crashed = result.returncode != 0 and errors == 0
    if crashed:
        # скрипт упал сам (например, не задан пароль базы): показываем конец сообщения
        print("   Скрипт завершился с ошибкой:")
        lines = (result.stdout + result.stderr).strip().splitlines()
        for line in lines[-6:]:
            print("     ", line)

    print("   прошло:", passed, "| не прошло:", errors)
    return passed, errors, crashed


def main():
    total_passed = 0
    total_errors = 0
    crashed_count = 0

    for title, arguments in CHECKS:
        passed, errors, crashed = run_one(title, arguments)
        total_passed = total_passed + passed
        total_errors = total_errors + errors
        if crashed:
            crashed_count = crashed_count + 1
        print()

    print("ИТОГО: прошло", total_passed, "| не прошло", total_errors)
    if total_errors == 0 and crashed_count == 0:
        print("Всё в порядке")
    else:
        print("Есть проблемы, смотрите строки ОШИБКА выше")
        sys.exit(1)


if __name__ == "__main__":
    main()