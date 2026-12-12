from pydantic import ValidationError

from console.models import VACANCIES, Teen, available_for
from console.search import search_by_title, sort_vacancies
from analytics.stats import (total_income, average_pay, best_paid,
                             count_by_status, filter_by_min_pay)
from exchange import io_json
from exchange.io_csv import export_vacancies, export_summary, import_vacancies


def check(name, ok):
    if ok:
        print("OK     ", name)
    else:
        print("ОШИБКА ", name)


def age_ok(age):
    # возраст проверяет pydantic-модель Teen
    try:
        Teen(teen_name="Тест", age=age)
        return True
    except ValidationError:
        return False


def name_ok(name):
    try:
        Teen(teen_name=name, age=15)
        return True
    except ValidationError:
        return False


# возраст и имя (pydantic)
check("возраст 12 не пускает", age_ok(12) == False)
check("возраст 15 пускает", age_ok(15) == True)
check("возраст 18 не пускает", age_ok(18) == False)
check("пустое имя не пускает", name_ok("") == False)
check("обычное имя пускает", name_ok("Аня") == True)

# вакансии по возрасту (в демо одобрены id 1 и 2)
check("15 лет видит только 14+", len(available_for(15, VACANCIES)) == 1)
check("16 лет видит обе", len(available_for(16, VACANCIES)) == 2)

# поиск и сортировка
check("поиск по названию", len(search_by_title(VACANCIES, "кафе")) == 1)
check("сортировка по оплате", sort_vacancies(VACANCIES)[0]["id"] == 3)

# аналитика
check("общий доход", total_income(VACANCIES) == 30500)
check("средняя оплата", average_pay(VACANCIES) == 2000)
check("лучшая вакансия", best_paid(VACANCIES)["id"] == 3)
check("статусы", count_by_status(VACANCIES) == {"approved": 2, "pending": 1})
check("фильтр по оплате", len(filter_by_min_pay(VACANCIES, 1800)) == 2)

# JSON (пишем в отдельный тестовый файл, ваши данные не трогаем)
io_json.FILE_NAME = "data/test.json"
io_json.save_data(VACANCIES, [{"vacancy_id": 1, "teen_name": "Аня", "status": "new"}])
loaded = io_json.load_data()
check("JSON сохранение и загрузка",
      loaded[0] == VACANCIES and loaded[1][0]["teen_name"] == "Аня")

# CSV
path = export_vacancies(VACANCIES)
export_summary(VACANCIES)
items, skipped = import_vacancies(path)
check("CSV импорт вернул 3 вакансии", len(items) == 3 and skipped == 0)
check("CSV числа стали int", type(items[0]["pay_per_hour"]) == int)