def search_by_title(vacancies, query):
    query = query.strip().lower()
    result = []
    for v in vacancies:
        if query in v["title"].lower():
            result.append(v)
    return result


def sort_vacancies(vacancies, key="pay_per_hour", reverse=True):
    return sorted(vacancies, key=lambda v: v[key], reverse=reverse)