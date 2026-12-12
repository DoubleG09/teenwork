from pydantic import ValidationError

from console.models import VACANCIES, APPLICATIONS, ROLES, Teen, available_for
from console.search import search_by_title, sort_vacancies
from analytics.stats import (with_income, filter_by_min_pay, average_pay,
                             average_income, best_paid, count_by_status,
                             applications_per_vacancy)
from exchange.io_json import save_data, load_data
from exchange.io_csv import export_vacancies, export_summary, import_vacancies


def ask_int(text):
    # просим число, пока не введут правильно
    while True:
        try:
            return int(input(text))
        except ValueError:
            print("Нужно ввести число")


def print_vacancies(items):
    if len(items) == 0:
        print("Ничего не найдено")
        return
    for v in items:
        print("[" + str(v["id"]) + "]", v["title"], "|", v["pay_per_hour"],
              "тг/ч |", str(v["min_age"]) + "+", "|", v["city"])


def teen_menu():
    age = ask_int("Ваш возраст: ")
    name = input("Ваше имя: ").strip()
    try:
        teen = Teen(teen_name=name, age=age)
    except ValidationError:
        print("Сервис для подростков 14-17 лет, имя не должно быть пустым")
        return

    while True:
        print("\n1. Мои вакансии")
        print("2. Поиск по названию")
        print("3. Сортировка по оплате")
        print("4. Откликнуться")
        print("0. Назад")
        choice = input("> ")
        items = available_for(teen.age, VACANCIES)

        if choice == "1":
            print_vacancies(items)
        elif choice == "2":
            print_vacancies(search_by_title(items, input("Название: ")))
        elif choice == "3":
            print_vacancies(sort_vacancies(items))
        elif choice == "4":
            vid = ask_int("ID вакансии: ")
            found = False
            for v in items:
                if v["id"] == vid:
                    found = True
            if not found:
                print("Эта вакансия вам недоступна")
                continue
            already = False
            for a in APPLICATIONS:
                if a["vacancy_id"] == vid and a["teen_name"] == teen.teen_name:
                    already = True
            if already:
                print("Вы уже откликались на эту вакансию")
            else:
                APPLICATIONS.append({"vacancy_id": vid, "teen_name": teen.teen_name,
                                     "status": "new"})
                print("Отклик отправлен")
        elif choice == "0":
            break


def employer_menu():
    title = input("Название вакансии: ").strip()
    if title == "":
        print("Название не может быть пустым")
        return
    min_age = ask_int("Минимальный возраст (14 или 16): ")
    if min_age != 14 and min_age != 16:
        print("Можно только 14 или 16")
        return
    pay = ask_int("Оплата в час: ")
    hours = ask_int("Часов за смену: ")
    if pay <= 0 or hours <= 0:
        print("Оплата и часы должны быть больше нуля")
        return

    new_id = 1
    for v in VACANCIES:
        if v["id"] >= new_id:
            new_id = v["id"] + 1

    VACANCIES.append({"id": new_id, "title": title, "min_age": min_age,
                      "pay_per_hour": pay, "hours": hours, "city": "Астана",
                      "status": "pending"})
    print("Вакансия отправлена на модерацию")


def moderator_menu():
    pending = []
    for v in VACANCIES:
        if v["status"] == "pending":
            pending.append(v)
    if len(pending) == 0:
        print("Нет вакансий на проверку")
        return
    for v in pending:
        print_vacancies([v])
        answer = input("Одобрить? (y/n): ").lower()
        if answer == "y":
            v["status"] = "approved"
        else:
            v["status"] = "rejected"


def analytics_menu():
    approved = []
    for v in VACANCIES:
        if v["status"] == "approved":
            approved.append(v)

    print("\n--- Аналитика ---")
    print("Вакансий по статусам:", count_by_status(VACANCIES))
    if len(approved) == 0:
        print("Нет одобренных вакансий")
        return
    print("Средняя оплата в час:", average_pay(approved))
    print("Средний доход за смену:", average_income(approved))
    top = best_paid(approved)
    print("Самая выгодная:", top["title"], "-", top["pay_per_hour"], "тг/ч")

    limit = ask_int("Показать вакансии с оплатой от (тг/час): ")
    for v in with_income(filter_by_min_pay(approved, limit)):
        print(" ", v["title"], "-", v["pay_per_hour"], "тг/ч, за смену", v["income"])
    print("Отклики по вакансиям:", applications_per_vacancy(APPLICATIONS))


def files_menu():
    print("\n1. Экспорт вакансий в CSV")
    print("2. Экспорт отчёта в CSV")
    print("3. Импорт вакансий из CSV")
    print("0. Назад")
    choice = input("> ")

    if choice == "1":
        print("Сохранено:", export_vacancies(VACANCIES))
    elif choice == "2":
        print("Сохранено:", export_summary(VACANCIES))
    elif choice == "3":
        path = input("Путь к файлу: ").strip().strip('"')
        try:
            items, skipped = import_vacancies(path)
        except OSError:
            print("Файл не найден")
            return
        known_ids = []
        for v in VACANCIES:
            known_ids.append(v["id"])
        added = 0
        for v in items:
            if v["id"] not in known_ids:
                VACANCIES.append(v)
                added += 1
        print("Добавлено:", added, "| некорректных строк:", skipped)


def main():
    data = load_data()
    if data is not None:
        # [:] меняет содержимое списка, а не создаёт новый
        VACANCIES[:] = data[0]
        APPLICATIONS[:] = data[1]

    while True:
        print("\n=== TeenWork ===")
        for i in range(len(ROLES)):
            print(str(i + 1) + ".", ROLES[i])
        print("4. analytics")
        print("5. files (CSV)")
        print("0. Выход")
        choice = input("Выбор: ")

        if choice == "1":
            teen_menu()
        elif choice == "2":
            employer_menu()
        elif choice == "3":
            moderator_menu()
        elif choice == "4":
            analytics_menu()
        elif choice == "5":
            files_menu()
        elif choice == "0":
            break

        save_data(VACANCIES, APPLICATIONS)


if __name__ == "__main__":
    main()