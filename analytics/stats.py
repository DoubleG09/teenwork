from functools import reduce


def shift_income(vacancy):
    # доход за смену = оплата в час * часы
    return vacancy["pay_per_hour"] * vacancy["hours"]


def incomes_list(vacancies):
    return list(map(shift_income, vacancies))


def add_income(vacancy):
    new_vacancy = vacancy.copy()
    new_vacancy["income"] = shift_income(vacancy)
    return new_vacancy


def with_income(vacancies):
    # у каждой вакансии появляется поле income
    return list(map(add_income, vacancies))


def filter_by_min_pay(vacancies, min_pay):
    return list(filter(lambda v: v["pay_per_hour"] >= min_pay, vacancies))


def filter_by_age(vacancies, age):
    return list(filter(lambda v: v["min_age"] <= age, vacancies))


def filter_by_status(vacancies, status):
    return list(filter(lambda v: v["status"] == status, vacancies))


def total_income(vacancies):
    return reduce(lambda total, v: total + shift_income(v), vacancies, 0)


def average_pay(vacancies):
    if len(vacancies) == 0:
        return 0
    total = reduce(lambda s, v: s + v["pay_per_hour"], vacancies, 0)
    return round(total / len(vacancies), 2)


def average_income(vacancies):
    if len(vacancies) == 0:
        return 0
    return round(total_income(vacancies) / len(vacancies), 2)


def best_paid(vacancies):
    if len(vacancies) == 0:
        return None
    return reduce(lambda a, b: a if a["pay_per_hour"] >= b["pay_per_hour"] else b,
                  vacancies)


def count_step(counter, key):
    counter[key] = counter.get(key, 0) + 1
    return counter


def count_by_status(vacancies):
    # например {"approved": 2, "pending": 1}
    statuses = map(lambda v: v["status"], vacancies)
    return reduce(count_step, statuses, {})


def applications_per_vacancy(applications):
    # сколько откликов на каждую вакансию
    ids = map(lambda a: a["vacancy_id"], applications)
    return reduce(count_step, ids, {})


if __name__ == "__main__":
    test = [
        {"id": 1, "title": "Листовки", "min_age": 14, "pay_per_hour": 1500,
         "hours": 4, "status": "approved"},
        {"id": 2, "title": "Кафе", "min_age": 16, "pay_per_hour": 2000,
         "hours": 6, "status": "approved"},
        {"id": 3, "title": "Курьер", "min_age": 16, "pay_per_hour": 2500,
         "hours": 5, "status": "pending"},
    ]
    print(incomes_list(test))
    print(total_income(test))
    print(average_pay(test))
    print(best_paid(test)["title"])
    print(count_by_status(test))