DROP TABLE IF EXISTS applications;
DROP TABLE IF EXISTS vacancies;
DROP TABLE IF EXISTS users;

-- пользователи с ролями
CREATE TABLE users (
    id SERIAL PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    age INTEGER,
    role VARCHAR(20) NOT NULL CHECK (role IN ('teen', 'employer', 'moderator')),
    CONSTRAINT teen_age_check CHECK (age IS NULL OR age BETWEEN 14 AND 17),
    UNIQUE (name, role)
);

-- вакансии (связь с работодателем)
CREATE TABLE vacancies (
    id SERIAL PRIMARY KEY,
    title VARCHAR(200) NOT NULL,
    min_age INTEGER NOT NULL CHECK (min_age IN (14, 16)),
    pay_per_hour INTEGER NOT NULL CHECK (pay_per_hour > 0),
    hours INTEGER NOT NULL CHECK (hours > 0),
    city VARCHAR(100) NOT NULL DEFAULT 'Астана',
    status VARCHAR(20) NOT NULL DEFAULT 'pending'
        CHECK (status IN ('pending', 'approved', 'rejected')),
    employer_id INTEGER REFERENCES users(id)
);

-- отклики (связь вакансия + подросток)
CREATE TABLE applications (
    id SERIAL PRIMARY KEY,
    vacancy_id INTEGER NOT NULL REFERENCES vacancies(id) ON DELETE CASCADE,
    teen_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    status VARCHAR(20) NOT NULL DEFAULT 'new'
        CHECK (status IN ('new', 'accepted', 'rejected')),
    UNIQUE (vacancy_id, teen_id)
);

INSERT INTO users (name, role) VALUES ('Модератор', 'moderator');
INSERT INTO users (name, role) VALUES ('Работодатель', 'employer');