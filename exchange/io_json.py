import json
import os

FOLDER = "data"
FILE_NAME = os.path.join(FOLDER, "teenwork.json")


def save_data(vacancies, applications):
    if not os.path.exists(FOLDER):
        os.makedirs(FOLDER)
    data = {"vacancies": vacancies, "applications": applications}
    with open(FILE_NAME, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def load_data():
    # если файла нет или он сломан, возвращаем None
    if not os.path.exists(FILE_NAME):
        return None
    try:
        with open(FILE_NAME, "r", encoding="utf-8") as f:
            data = json.load(f)
    except (json.JSONDecodeError, OSError):
        print("Не получилось прочитать файл с данными")
        return None
    return data.get("vacancies", []), data.get("applications", [])