from pydantic import BaseModel, Field


class Teen(BaseModel):
    # подросток: имя не пустое, возраст от 14 до 17
    teen_name: str = Field(min_length=1)
    age: int = Field(ge=14, le=17)


# пока данные лежат просто в списках
VACANCIES = [
    {"id": 1, "title": "Раздача листовок", "min_age": 14, "pay_per_hour": 1500,
     "hours": 4, "city": "Астана", "status": "approved"},
    {"id": 2, "title": "Помощник в кафе", "min_age": 16, "pay_per_hour": 2000,
     "hours": 6, "city": "Астана", "status": "approved"},
    {"id": 3, "title": "Курьер на велосипеде", "min_age": 16, "pay_per_hour": 2500,
     "hours": 5, "city": "Астана", "status": "pending"},
]

APPLICATIONS = []

ROLES = ["teen", "employer", "moderator"]


def available_for(age, vacancies):
    # одобренные вакансии, которые подходят по возрасту
    result = []
    for v in vacancies:
        if v["status"] == "approved" and age >= v["min_age"]:
            result.append(v)
    return result