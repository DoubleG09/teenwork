const VACANCY_STATUS = {pending: "На проверке", approved: "Опубликована", rejected: "Отклонена"};
const APP_STATUS = {new: "На рассмотрении", accepted: "Принят", rejected: "Отклонён"};
const FIELD_NAMES = {age: "возраст", teen_name: "имя", name: "имя", email: "почта", password: "пароль",
  title: "название", min_age: "минимальный возраст", pay_per_hour: "оплата", hours: "часы",
  city: "город", description: "описание", schedule: "график", company_name: "компания"};

// иконка и цвет для каждой категории
const CATEGORY_STYLE = {
  promo:   {icon: "📣", color: "#ec4899"},
  courier: {icon: "🚴", color: "#f59e0b"},
  cafe:    {icon: "☕", color: "#b45309"},
  retail:  {icon: "🛍️", color: "#0ea5e9"},
  online:  {icon: "💻", color: "#8b5cf6"},
  other:   {icon: "✨", color: "#14b8a6"}
};

const state = {user: null, cities: [], categories: {}, age: 16,
               filters: {search: "", city: "", category: "", min_pay: 0, sort: "new"}};
const app = document.getElementById("app");

// ---------- вспомогательные функции ----------

function el(tag, text, cls) {
  const node = document.createElement(tag);
  if (text !== undefined && text !== null) node.textContent = text;
  if (cls) node.className = cls;
  return node;
}

function clear(node) { node.innerHTML = ""; }

function button(text, onclick, cls) {
  const b = el("button", text, "btn " + (cls || ""));
  b.onclick = onclick;
  return b;
}

function field(label, control) {
  const wrap = el("label", null, "field");
  wrap.appendChild(el("span", label));
  wrap.appendChild(control);
  return wrap;
}

function select(options, value, onchange) {
  const s = document.createElement("select");
  for (const pair of options) {
    const o = document.createElement("option");
    o.value = pair[0];
    o.textContent = pair[1];
    if (String(pair[0]) === String(value)) o.selected = true;
    s.appendChild(o);
  }
  s.onchange = function () { onchange(s.value); };
  return s;
}

function badge(text, status) { return el("span", text, "badge " + status); }

function panel(title) {
  const p = el("section", null, "panel");
  p.appendChild(el("h2", title));
  return p;
}

function toast(text, isError) {
  const box = document.getElementById("toast");
  box.textContent = text;
  box.className = isError ? "error" : "";
  clearTimeout(toast.timer);
  toast.timer = setTimeout(function () { box.className = "hidden"; }, 5000);
}

function errorText(data) {
  if (!data || !data.detail) return "Неизвестная ошибка";
  if (typeof data.detail === "string") return data.detail;
  const parts = [];
  for (const e of data.detail) {
    if (e.type === "value_error") {
      parts.push(e.msg.replace("Value error, ", ""));
    } else {
      const f = e.loc[e.loc.length - 1];
      parts.push("проверьте поле «" + (FIELD_NAMES[f] || f) + "»");
    }
  }
  return parts.join("; ");
}

async function api(url, method, body) {
  const options = {method: method || "GET", headers: {}};
  if (body !== undefined) {
    options.headers["Content-Type"] = "application/json";
    options.body = JSON.stringify(body);
  }
  let resp;
  try {
    resp = await fetch(url, options);
  } catch (e) {
    return {ok: false, status: 0, data: {detail: "Сервер недоступен. Проверьте, что он запущен."}};
  }
  let data = {};
  try { data = await resp.json(); } catch (e) { data = {detail: "Ошибка сервера"}; }
  return {ok: resp.ok, status: resp.status, data: data};
}

function currentAge() {
  if (state.user !== null && state.user.role === "teen") return state.user.age;
  return state.age;
}

function categoryStyle(key) { return CATEGORY_STYLE[key] || CATEGORY_STYLE.other; }

// ---------- категории: кнопки-фильтры и выбор в форме ----------

function renderChips() {
  const box = document.getElementById("chips");
  if (box === null) return;
  clear(box);
  const all = el("button", "Все категории", "chip" + (state.filters.category === "" ? " active" : ""));
  all.onclick = function () { state.filters.category = ""; renderChips(); loadVacancies(); };
  box.appendChild(all);
  for (const key in state.categories) {
    const st = categoryStyle(key);
    const chip = el("button", st.icon + " " + state.categories[key],
                    "chip" + (state.filters.category === key ? " active" : ""));
    chip.style.setProperty("--c", st.color);
    chip.onclick = function () { state.filters.category = key; renderChips(); loadVacancies(); };
    box.appendChild(chip);
  }
}

function categoryPicker(initial) {
  // выбор категории в форме вакансии; выбранное значение лежит в box.value
  const box = el("div", null, "chips picker");
  box.value = initial;
  function draw() {
    clear(box);
    for (const key in state.categories) {
      const st = categoryStyle(key);
      const chip = el("button", st.icon + " " + state.categories[key],
                      "chip" + (box.value === key ? " active" : ""));
      chip.type = "button";
      chip.style.setProperty("--c", st.color);
      chip.onclick = function () { box.value = key; draw(); };
      box.appendChild(chip);
    }
  }
  draw();
  return box;
}

// ---------- шапка ----------

function renderNav() {
  const nav = document.getElementById("nav");
  clear(nav);
  if (state.user === null) {
    nav.appendChild(button("Войти", function () { openAuth("login"); }, ""));
    nav.appendChild(button("Регистрация", function () { openAuth("register"); }, "primary"));
    return;
  }
  const link = el("a", "Личный кабинет", "navlink");
  link.href = "#/cabinet";
  nav.appendChild(link);
  nav.appendChild(el("span", state.user.name, "who"));
  nav.appendChild(button("Выйти", logout, ""));
}

async function logout() {
  await api("/auth/logout", "POST");
  state.user = null;
  renderNav();
  location.hash = "#/";
  route();
  toast("Вы вышли из аккаунта");
}

// ---------- главная: поиск и фильтры ----------

function showHome() {
  clear(app);
  const hero = el("section", null, "hero");
  const inner = el("div", null, "hero-inner");
  inner.appendChild(el("h1", "Первая подработка — это просто"));
  inner.appendChild(el("p", "Проверенные вакансии для подростков 14–17 лет"));

  const bar = el("div", null, "searchbar");
  const search = document.createElement("input");
  search.placeholder = "Профессия или слово: курьер, кафе, листовки…";
  search.value = state.filters.search;
  search.onkeydown = function (e) {
    if (e.key === "Enter") { state.filters.search = search.value; loadVacancies(); }
  };
  const cityOptions = [["", "Все города"]];
  for (const c of state.cities) cityOptions.push([c, c]);
  const city = select(cityOptions, state.filters.city, function (v) {
    state.filters.city = v;
    loadVacancies();
  });
  bar.appendChild(search);
  bar.appendChild(city);
  bar.appendChild(button("Найти", function () {
    state.filters.search = search.value;
    loadVacancies();
  }, "primary"));
  inner.appendChild(bar);

  const chips = el("div", null, "chips");
  chips.id = "chips";
  inner.appendChild(chips);
  hero.appendChild(inner);
  app.appendChild(hero);
  renderChips();

  const layout = el("div", null, "layout");
  const side = el("aside", null, "filters");
  side.appendChild(el("h3", "Фильтры"));
  side.appendChild(field("Оплата", select(
    [[0, "Любая"], [1500, "от 1500 тг/час"], [2000, "от 2000 тг/час"], [2500, "от 2500 тг/час"]],
    state.filters.min_pay, function (v) { state.filters.min_pay = Number(v); loadVacancies(); })));
  side.appendChild(field("Сортировка", select(
    [["new", "Сначала новые"], ["pay", "Сначала дорогие"], ["income", "По доходу за смену"]],
    state.filters.sort, function (v) { state.filters.sort = v; loadVacancies(); })));
  if (state.user === null || state.user.role !== "teen") {
    side.appendChild(field("Мой возраст", select(
      [[14, "14 лет"], [15, "15 лет"], [16, "16 лет"], [17, "17 лет"]],
      state.age, function (v) { state.age = Number(v); loadVacancies(); })));
  }
  side.appendChild(button("Сбросить фильтры", function () {
    state.filters = {search: "", city: "", category: "", min_pay: 0, sort: "new"};
    showHome();
  }, ""));
  layout.appendChild(side);

  const results = el("div", null, "results");
  results.id = "results";
  layout.appendChild(results);
  app.appendChild(layout);
  loadVacancies();
}

function vacancyCard(v) {
  const st = categoryStyle(v.category);
  const card = el("article", null, "card");
  card.style.setProperty("--c", st.color);
  card.onclick = function () { location.hash = "#/vacancy/" + v.id; };

  const top = el("div", null, "card-top");
  top.appendChild(el("div", st.icon, "card-icon"));
  const head = el("div");
  head.appendChild(el("h3", v.title));
  head.appendChild(el("div", v.company || "Частный работодатель", "company"));
  top.appendChild(head);
  card.appendChild(top);

  card.appendChild(el("div", v.pay_per_hour + " тг/час", "pay"));
  card.appendChild(el("div", "≈ " + (v.pay_per_hour * v.hours) + " тг за смену (" + v.hours + " ч)", "muted"));
  const tags = el("div", null, "tags");
  tags.appendChild(el("span", v.city, "tag"));
  tags.appendChild(el("span", state.categories[v.category] || v.category, "tag"));
  tags.appendChild(el("span", v.min_age + "+", "tag age"));
  card.appendChild(tags);
  return card;
}

async function loadVacancies() {
  const f = state.filters;
  const query = new URLSearchParams({age: currentAge(), search: f.search, city: f.city,
    category: f.category, min_pay: f.min_pay, sort: f.sort});
  const result = await api("/vacancies?" + query.toString());
  const box = document.getElementById("results");
  if (box === null) return;
  clear(box);
  if (!result.ok) { box.appendChild(el("p", errorText(result.data), "empty")); return; }
  box.appendChild(el("p", "Найдено вакансий: " + result.data.length, "muted"));
  if (result.data.length === 0) {
    box.appendChild(el("p", "Ничего не найдено. Попробуйте изменить фильтры.", "empty"));
    return;
  }
  const cards = el("div", null, "cards");
  for (const v of result.data) cards.appendChild(vacancyCard(v));
  box.appendChild(cards);
}

// ---------- страница вакансии ----------

async function showVacancy(id) {
  clear(app);
  const page = el("div", null, "page");
  app.appendChild(page);
  const back = el("a", "← Все вакансии", "back");
  back.href = "#/";
  page.appendChild(back);

  const result = await api("/vacancies/" + id);
  if (!result.ok) { page.appendChild(el("p", "Вакансия не найдена", "empty")); return; }
  const v = result.data;
  const st = categoryStyle(v.category);
  const box = el("div", null, "panel vacancy-page");
  box.style.setProperty("--c", st.color);
  box.appendChild(el("h1", st.icon + " " + v.title));
  box.appendChild(el("div", (v.company || "Частный работодатель") + " · " + v.city, "company"));
  const tags = el("div", null, "tags");
  tags.appendChild(el("span", state.categories[v.category] || v.category, "tag"));
  tags.appendChild(el("span", v.min_age + "+", "tag age"));
  box.appendChild(tags);

  const info = el("div", null, "info");
  const items = [[v.pay_per_hour + " тг/час", "оплата"], [(v.pay_per_hour * v.hours) + " тг", "за смену"],
                 [v.hours + " ч", "длительность смены"]];
  for (const item of items) {
    const d = el("div");
    d.appendChild(el("b", item[0]));
    d.appendChild(el("span", item[1], "muted"));
    info.appendChild(d);
  }
  box.appendChild(info);
  if (v.schedule) box.appendChild(el("p", "График: " + v.schedule));
  box.appendChild(el("h3", "О вакансии"));
  box.appendChild(el("p", v.description || "Описание не указано"));

  const apply = el("div", null, "apply");
  if (state.user === null) {
    apply.appendChild(el("p", "Чтобы откликнуться, войдите или зарегистрируйтесь как подросток."));
    apply.appendChild(button("Войти", function () { openAuth("login"); }, "primary"));
  } else if (state.user.role === "teen") {
    if (state.user.age < v.min_age) {
      apply.appendChild(el("p", "Эта вакансия для подростков от " + v.min_age + " лет", "muted"));
    } else {
      const b = button("Откликнуться", function () { sendApplication(v.id, b); }, "primary");
      apply.appendChild(b);
    }
  } else {
    apply.appendChild(el("p", "Откликаться могут только подростки", "muted"));
  }
  box.appendChild(apply);
  page.appendChild(box);
}

async function sendApplication(vacancyId, btn) {
  btn.disabled = true;
  const result = await api("/applications", "POST", {vacancy_id: vacancyId});
  if (result.ok) {
    toast("Отклик отправлен! Статус виден в личном кабинете.");
    btn.textContent = "Отклик отправлен";
  } else {
    toast(errorText(result.data), true);
    btn.disabled = false;
  }
}

// ---------- вход, регистрация, код из письма ----------

function closeModal() { document.getElementById("modal").classList.add("hidden"); }

function openAuth(mode, role) {
  role = role || "teen";
  document.getElementById("modal").classList.remove("hidden");
  const box = document.getElementById("modalBody");
  clear(box);
  const tabs = el("div", null, "tabs");
  tabs.appendChild(button("Вход", function () { openAuth("login"); }, mode === "login" ? "tab active" : "tab"));
  tabs.appendChild(button("Регистрация", function () { openAuth("register", role); }, mode === "register" ? "tab active" : "tab"));
  box.appendChild(tabs);

  const form = el("div");
  box.appendChild(form);
  const fields = {};
  function add(key, label, type, placeholder) {
    const input = document.createElement("input");
    input.type = type;
    input.placeholder = placeholder || "";
    fields[key] = input;
    form.appendChild(field(label, input));
  }

  if (mode === "register") {
    form.appendChild(field("Кто вы", select(
      [["teen", "Я подросток, ищу работу"], ["employer", "Я работодатель"]], role,
      function (v) { openAuth("register", v); })));
    add("name", role === "employer" ? "Контактное лицо" : "Ваше имя", "text");
    if (role === "employer") add("company", "Название компании", "text");
    else add("age", "Возраст (14–17)", "number");
  }
  add("email", "Почта", "email", "name@gmail.com");
  add("password", "Пароль", "password", "не короче 8 символов");

  const submit = button(mode === "login" ? "Войти" : "Создать аккаунт", async function () {
    let result;
    if (mode === "login") {
      result = await api("/auth/login", "POST",
        {email: fields.email.value.trim(), password: fields.password.value});
    } else {
      const body = {name: fields.name.value.trim(), email: fields.email.value.trim(),
                    password: fields.password.value, role: role};
      if (role === "employer") body.company_name = fields.company.value.trim();
      else body.age = Number(fields.age.value);
      result = await api("/auth/register", "POST", body);
    }
    if (!result.ok) { toast(errorText(result.data), true); return; }
    state.user = result.data;
    renderNav();
    if (mode === "register") {
      openVerify();
      route();
      return;
    }
    closeModal();
    toast("Добро пожаловать, " + state.user.name + "!");
    route();
  }, "primary wide");
  form.appendChild(submit);
}

function openVerify() {
  document.getElementById("modal").classList.remove("hidden");
  const box = document.getElementById("modalBody");
  clear(box);
  box.appendChild(el("h2", "Подтвердите почту"));
  box.appendChild(el("p", "Мы отправили 6-значный код на " + state.user.email +
                          ". Введите его ниже. Код действует 10 минут.", "muted"));
  const input = document.createElement("input");
  input.placeholder = "123456";
  input.maxLength = 6;
  input.inputMode = "numeric";
  input.autocomplete = "one-time-code";
  input.style.cssText = "font-size:28px;letter-spacing:8px;text-align:center;width:100%;margin-bottom:8px";
  box.appendChild(input);

  box.appendChild(button("Подтвердить", async function () {
    const code = input.value.trim();
    if (!/^\d{6}$/.test(code)) { toast("Введите 6 цифр из письма", true); return; }
    const r = await api("/auth/verify", "POST", {code: code});
    if (!r.ok) { toast(errorText(r.data), true); return; }
    state.user = r.data;
    closeModal();
    toast("Почта подтверждена!");
    route();
  }, "primary wide"));

  box.appendChild(button("Отправить код ещё раз", async function () {
    const r = await api("/auth/resend", "POST");
    toast(r.ok ? "Новый код отправлен" : errorText(r.data), !r.ok);
  }, "wide"));
  box.appendChild(button("Подтвердить позже", closeModal, "wide"));
  input.focus();
}

// ---------- личный кабинет ----------

async function showCabinet() {
  if (state.user === null) { openAuth("login"); location.hash = "#/"; return; }
  clear(app);
  const page = el("div", null, "page");
  app.appendChild(page);
  page.appendChild(el("h1", "Личный кабинет"));
  if (state.user.role === "teen") await cabinetTeen(page);
  else if (state.user.role === "employer") await cabinetEmployer(page);
  else await cabinetModerator(page);
}

async function cabinetTeen(page) {
  const p = panel("Мои отклики");
  const result = await api("/my/applications");
  if (!result.ok || result.data.length === 0) {
    p.appendChild(el("p", "Откликов пока нет. Найдите вакансию на главной странице.", "empty"));
  } else {
    const list = el("ul", null, "list");
    for (const a of result.data) {
      const li = el("li");
      const link = el("a", a.vacancy_title || ("Вакансия №" + a.vacancy_id));
      link.href = "#/vacancy/" + a.vacancy_id;
      li.appendChild(link);
      li.appendChild(badge(APP_STATUS[a.status] || a.status, a.status));
      list.appendChild(li);
    }
    p.appendChild(list);
  }
  page.appendChild(p);
}

async function cabinetEmployer(page) {
  const u = state.user;
  if (!u.email_verified) {
    const n = el("div", null, "notice");
    n.appendChild(el("p", "Почта " + u.email + " не подтверждена. Публиковать вакансии можно после подтверждения: введите код из письма."));
    n.appendChild(button("Ввести код", openVerify, "primary"));
    n.appendChild(document.createTextNode(" "));
    n.appendChild(button("Отправить код ещё раз", async function () {
      const r = await api("/auth/resend", "POST");
      toast(r.ok ? "Новый код отправлен" : errorText(r.data), !r.ok);
    }, ""));
    page.appendChild(n);
  } else {
    const p = panel("Новая вакансия");
    const f = {};
    const grid = el("div", null, "grid2");
    function add(key, label, control) { f[key] = control; grid.appendChild(field(label, control)); }
    add("title", "Название", document.createElement("input"));
    add("min_age", "Минимальный возраст", select([[14, "14+"], [16, "16+"]], 16, function () {}));
    const pay = document.createElement("input"); pay.type = "number"; pay.value = 1500;
    add("pay", "Оплата, тг/час", pay);
    const hours = document.createElement("input"); hours.type = "number"; hours.value = 4;
    add("hours", "Часов за смену", hours);
    const city = document.createElement("input"); city.value = "Астана";
    add("city", "Город", city);
    add("schedule", "График", document.createElement("input"));

    f.category = categoryPicker("other");
    const catBox = el("div", null, "field wide-field");
    catBox.appendChild(el("span", "Категория"));
    catBox.appendChild(f.category);
    grid.appendChild(catBox);
    p.appendChild(grid);

    f.description = document.createElement("textarea");
    p.appendChild(field("Описание", f.description));
    p.appendChild(button("Опубликовать на проверку", async function () {
      const r = await api("/vacancies", "POST", {
        title: f.title.value.trim(), category: f.category.value,
        min_age: Number(f.min_age.value), pay_per_hour: Number(f.pay.value),
        hours: Number(f.hours.value), city: f.city.value.trim(),
        schedule: f.schedule.value.trim(), description: f.description.value.trim()});
      if (!r.ok) { toast(errorText(r.data), true); return; }
      toast("Вакансия отправлена на модерацию");
      showCabinet();
    }, "primary"));
    page.appendChild(p);
  }

  const vacancies = await api("/employer/vacancies");
  const apps = await api("/employer/applications");

  const vp = panel("Мои вакансии");
  if (!vacancies.ok || vacancies.data.length === 0) vp.appendChild(el("p", "Вакансий пока нет", "empty"));
  else {
    const list = el("ul", null, "list");
    for (const v of vacancies.data) {
      const li = el("li");
      li.appendChild(el("span", categoryStyle(v.category).icon + " " + v.title + " · " + v.pay_per_hour + " тг/час"));
      li.appendChild(badge(VACANCY_STATUS[v.status] || v.status, v.status));
      list.appendChild(li);
    }
    vp.appendChild(list);
  }
  page.appendChild(vp);

  const ap = panel("Отклики подростков");
  if (!apps.ok || apps.data.length === 0) ap.appendChild(el("p", "Откликов пока нет", "empty"));
  else {
    const list = el("ul", null, "list");
    for (const a of apps.data) {
      const li = el("li");
      li.appendChild(el("span", a.teen_name + " → " + a.vacancy_title));
      const right = el("span");
      right.appendChild(badge(APP_STATUS[a.status] || a.status, a.status));
      if (a.status === "new") {
        right.appendChild(document.createTextNode(" "));
        right.appendChild(button("Принять", function () { setApplication(a.id, "accepted"); }, "good"));
        right.appendChild(document.createTextNode(" "));
        right.appendChild(button("Отклонить", function () { setApplication(a.id, "rejected"); }, "bad"));
      }
      li.appendChild(right);
      list.appendChild(li);
    }
    ap.appendChild(list);
  }
  page.appendChild(ap);
}

async function setApplication(id, status) {
  const r = await api("/applications/" + id, "PATCH", {status: status});
  if (!r.ok) { toast(errorText(r.data), true); return; }
  toast("Статус отклика изменён");
  showCabinet();
}

async function cabinetModerator(page) {
  const p = panel("Вакансии на проверке");
  const result = await api("/moderation/pending");
  if (!result.ok || result.data.length === 0) p.appendChild(el("p", "Нет вакансий на проверку", "empty"));
  else {
    const cards = el("div", null, "cards");
    for (const v of result.data) {
      const st = categoryStyle(v.category);
      const card = el("article", null, "card");
      card.style.setProperty("--c", st.color);
      card.style.cursor = "default";
      card.appendChild(el("h3", st.icon + " " + v.title));
      card.appendChild(el("div", v.company || "—", "company"));
      card.appendChild(el("p", v.description || "Описание не указано"));
      card.appendChild(el("div", v.pay_per_hour + " тг/час · " + v.hours + " ч · " + v.min_age + "+", "muted"));
      const actions = el("div", null, "actions");
      actions.appendChild(button("Одобрить", function () { decide(v.id, true); }, "good"));
      actions.appendChild(button("Отклонить", function () { decide(v.id, false); }, "bad"));
      card.appendChild(actions);
      cards.appendChild(card);
    }
    p.appendChild(cards);
  }
  page.appendChild(p);

  const allPanel = panel("Все вакансии");
  const all = await api("/moderation/all");
  if (!all.ok || all.data.length === 0) {
    allPanel.appendChild(el("p", "Вакансий пока нет", "empty"));
  } else {
    const list = el("ul", null, "list");
    for (const v of all.data) {
      const li = el("li");
      li.appendChild(el("span", categoryStyle(v.category).icon + " " + v.title + " · " + (v.company || "без компании")));
      const right = el("span");
      right.appendChild(badge(VACANCY_STATUS[v.status] || v.status, v.status));
      right.appendChild(document.createTextNode(" "));
      right.appendChild(button("Удалить", function () { removeVacancy(v.id, v.title); }, "bad"));
      li.appendChild(right);
      list.appendChild(li);
    }
    allPanel.appendChild(list);
  }
  page.appendChild(allPanel);

  const sp = panel("Аналитика");
  const stat = await api("/analytics");
  if (stat.ok) {
    const d = stat.data;
    const grid = el("div", null, "stats");
    function statCard(title, value) {
      const s = el("div", title, "stat");
      s.appendChild(el("b", value));
      grid.appendChild(s);
    }
    statCard("Средняя оплата в час", d.average_pay + " тг");
    statCard("Средний доход за смену", d.average_income + " тг");
    statCard("Самая выгодная вакансия", d.best_vacancy || "—");
    for (const status in d.by_status) statCard("Вакансий: " + (VACANCY_STATUS[status] || status), d.by_status[status]);
    sp.appendChild(grid);
  }
  for (const pair of [["/export/vacancies", "Вакансии (CSV)"], ["/export/report", "Отчёт (CSV)"], ["/export/json", "Резервная копия (JSON)"]]) {
    const a = el("a", pair[1], "btn");
    a.href = pair[0];
    sp.appendChild(a);
    sp.appendChild(document.createTextNode(" "));
  }
  page.appendChild(sp);
}

async function removeVacancy(id, title) {
  if (!confirm("Удалить вакансию «" + title + "»? Отклики на неё тоже удалятся.")) return;
  const r = await api("/moderation/" + id, "DELETE");
  if (!r.ok) { toast(errorText(r.data), true); return; }
  toast("Вакансия удалена");
  showCabinet();
}

async function decide(id, approve) {
  const r = await api("/moderation/" + id, "POST", {approve: approve});
  if (!r.ok) { toast(errorText(r.data), true); return; }
  toast(approve ? "Вакансия опубликована" : "Вакансия отклонена");
  showCabinet();
}

// ---------- маршруты и старт ----------

function route() {
  const hash = location.hash || "#/";
  const m = hash.match(/^#\/vacancy\/(\d+)$/);
  if (m) showVacancy(Number(m[1]));
  else if (hash === "#/cabinet") showCabinet();
  else showHome();
  window.scrollTo(0, 0);
}

async function init() {
  const me = await api("/auth/me");
  if (me.ok) state.user = me.data;
  const meta = await api("/meta/filters");
  if (meta.ok) { state.cities = meta.data.cities; state.categories = meta.data.categories; }
  renderNav();
  route();
}

window.addEventListener("hashchange", route);
init();