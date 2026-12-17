from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, EmailStr, model_validator

from console.models import Teen

CATEGORIES = {
    "promo": "Промо и раздача",
    "courier": "Курьер",
    "cafe": "Кафе и сервис",
    "retail": "Торговля",
    "online": "Онлайн",
    "other": "Другое",
}


# ---------- вакансии ----------

class VacancyCreate(BaseModel):
    # то, что присылает работодатель
    title: str = Field(min_length=1, max_length=200)
    min_age: Literal[14, 16]
    pay_per_hour: int = Field(gt=0)
    hours: int = Field(gt=0)
    city: str = Field(default="Астана", min_length=1, max_length=100)
    description: str = Field(default="", max_length=2000)
    category: Literal["promo", "courier", "cafe", "retail", "online", "other"] = "other"
    schedule: str = Field(default="", max_length=100)


class VacancyOut(BaseModel):
    id: int
    title: str
    min_age: int
    pay_per_hour: int
    hours: int
    city: str
    status: str


class VacancyFull(VacancyOut):
    # вакансия для карточки и страницы вакансии (наследует поля VacancyOut)
    description: str
    category: str
    schedule: str
    created_at: datetime
    company: str | None = None


class VacancyFilter(BaseModel):
    # параметры адреса /vacancies?age=16&city=Астана&category=cafe
    age: int = Field(ge=14, le=17)
    search: str = ""
    city: str = ""
    category: Literal["", "promo", "courier", "cafe", "retail", "online", "other"] = ""
    min_pay: int = Field(default=0, ge=0)
    sort: Literal["new", "pay", "income"] = "new"


# ---------- отклики ----------

class ApplicationCreate(Teen):
    # наследует teen_name и age (с проверкой возраста) от Teen
    vacancy_id: int


class ApplicationOut(BaseModel):
    id: int
    vacancy_id: int
    teen_name: str | None = None
    status: str


class ApplicationStatusUpdate(BaseModel):
    # работодатель может только принять или отклонить
    status: Literal["accepted", "rejected"]


# ---------- модерация ----------

class ModerationDecision(BaseModel):
    approve: bool


# ---------- аккаунты ----------

class RegisterRequest(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    email: EmailStr
    password: str = Field(min_length=8, max_length=100)
    role: Literal["teen", "employer"]
    age: int | None = None
    company_name: str | None = None

    @model_validator(mode="after")
    def check_role_fields(self):
        # подросток обязан указать возраст 14-17, работодатель компанию
        if self.role == "teen":
            if self.age is None or self.age < 14 or self.age > 17:
                raise ValueError("Подросток должен быть в возрасте 14-17 лет")
        if self.role == "employer":
            if not self.company_name:
                raise ValueError("Укажите название компании")
        return self


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class UserOut(BaseModel):
    id: int
    name: str
    age: int | None = None
    role: str
    email: str | None = None
    email_verified: bool
    company_name: str | None = None


class ApplicationRequest(BaseModel):
    # подросток присылает только номер вакансии, остальное сервер знает из аккаунта
    vacancy_id: int


class ApplicationDetail(ApplicationOut):
    vacancy_title: str | None = None


class VerifyRequest(BaseModel):
    code: str = Field(pattern=r"^\d{6}$")