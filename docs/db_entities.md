# Сущности базы данных

## users (пользователи)
id, name, age, role (teen / employer / moderator), email, password_hash, email_verified, company_name

## vacancies (вакансии)
id, title, description, category, schedule, min_age (14 или 16), pay_per_hour, hours, city, status (pending / approved / rejected), employer_id (ссылка на users)

## applications (отклики)
id, vacancy_id (ссылка на vacancies), teen_id (ссылка на users), status (new / accepted / rejected)

## Связи
- Работодатель создаёт много вакансий (users 1 : N vacancies)
- На вакансию приходит много откликов (vacancies 1 : N applications)
- Подросток отправляет много откликов (users 1 : N applications)