ALTER TABLE vacancies ADD COLUMN IF NOT EXISTS description TEXT NOT NULL DEFAULT '';
ALTER TABLE vacancies ADD COLUMN IF NOT EXISTS category VARCHAR(20) NOT NULL DEFAULT 'other';
ALTER TABLE vacancies ADD COLUMN IF NOT EXISTS schedule VARCHAR(100) NOT NULL DEFAULT '';
ALTER TABLE vacancies ADD COLUMN IF NOT EXISTS created_at TIMESTAMP NOT NULL DEFAULT NOW();
ALTER TABLE vacancies DROP CONSTRAINT IF EXISTS vacancies_category_check;
ALTER TABLE vacancies ADD CONSTRAINT vacancies_category_check
    CHECK (category IN ('promo', 'courier', 'cafe', 'retail', 'online', 'other'))