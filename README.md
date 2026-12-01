# PetCare: кодовая база микросервисного приложения

Учебный проект по дисциплине «Сетевые технологии», лабораторная работа №2.
Предметная область: сервис онлайн-заказа услуг по уходу за домашними животными PetCare.
Кодовая база продолжает архитектуру из лабораторной работы №1 и визуальный прототип
из практических работ по ПЧМИ.

## Состав

| Сервис | Порт | База данных | Назначение |
| --- | --- | --- | --- |
| `identity` | 8001 | `data/identity.db` | пользователи, питомцы, верификация, модерация |
| `catalog` | 8002 | `data/catalog.db` | категории, услуги, предложения исполнителей |
| `orders` | 8003 | `data/orders.db` | заказы, история статусов, черновики |
| `payments` | 8004 | `data/payments.db` | платежи, возвраты, вывод средств, баланс |
| `reviews` | 8005 | `data/reviews.db` | отзывы и агрегированный рейтинг |
| `support` | 8006 | `data/support.db` | обращения, вложения, переписка, решения |
| `notifications` | 8007 | `data/notifications.db` | сквозной сервис уведомлений |
| `audit` | 8008 | `data/audit.db` | сквозной журнал действий |
| `gateway` | 8080 | нет собственной БД | API-шлюз и статический интерфейс |

Каждый сервис использует SQLModel и собственную базу SQLite. Межсервисные вызовы
идут по HTTP через `shared/clients.py`; внешние ключи между базами не используются.

## Установка

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

## Загрузка демонстрационных данных

```powershell
.\.venv\Scripts\python.exe scripts\seed_demo.py --reset
```

Скрипт создаёт базы и загружает 7 пользователей, 3 питомцев, 4 категории,
8 услуг, 5 предложений исполнителей, 4 заказа, 4 платежа, 2 отзыва, 3 обращения,
5 уведомлений и 7 событий журнала. Пароль всех учётных записей: `petcare123`.

## Запуск

```powershell
.\.venv\Scripts\python.exe scripts\run_all.py
```

Скрипт запускает 8 сервисов и шлюз, проверяет `/health` и пишет журналы в `logs/`.
Для запуска в фоне:

```powershell
$p = Start-Process -FilePath ".\.venv\Scripts\python.exe" `
  -ArgumentList "scripts\run_all.py" -WorkingDirectory "$PWD" `
  -WindowStyle Hidden -PassThru `
  -RedirectStandardOutput "logs\runner.out" -RedirectStandardError "logs\runner.err"
```

Остановка:

```powershell
.\.venv\Scripts\python.exe scripts\stop_all.py
```

## Адреса

- вход в личный кабинет: http://127.0.0.1:8080/
- кабинет с API: http://127.0.0.1:8080/live.html
- Swagger шлюза: http://127.0.0.1:8080/docs
- Swagger сервисов: `http://127.0.0.1:8001/docs` ... `http://127.0.0.1:8008/docs`

## Вход в систему

Страница входа принимает почту и пароль и обращается к `POST /api/auth/login`.
Сервис `identity` проверяет PBKDF2-хеш пароля, создаёт запись в таблице
`auth_sessions` и возвращает непрозрачный токен доступа. В базе хранится только
SHA-256-хеш токена; сам токен живёт в `localStorage` (галочка «Запомнить меня»)
или `sessionStorage` и передаётся в заголовке `Authorization: Bearer`.

- `GET /api/auth/me` проверяет сессию и возвращает профиль;
- `POST /api/auth/logout` отзывает сессию;
- срок действия сессии — 7 дней;
- кабинет без действующей сессии перенаправляет на страницу входа.

Учётные записи стенда: `anna@petcare.ru` (владелец), `marat@petcare.ru`
(исполнитель), `dina@petcare.ru` (администратор), `ildar@petcare.ru`
(техподдержка). Пароль: `petcare123`. Администратор и техподдержка видят
каталог и все заказы в режиме просмотра.

## Проверка

```powershell
.\.venv\Scripts\python.exe scripts\smoke_test.py
```

Скрипт проходит 16 вариантов использования, проверки входа и выхода, а также
негативные сценарии. Результаты сохраняются в `figures/smoke_results.json`
и `figures/smoke_output.txt`.
Тест рассчитан на чистый набор данных: перед повторным запуском выполните
`scripts/seed_demo.py --reset` и перезапустите сервисы.

Скриншоты для отчёта:

```powershell
node scripts\make_screenshots.js
.\.venv\Scripts\python.exe scripts\generate_sql_html.py
node scripts\make_sql_screenshot.js
```

Для скриншотов нужен `playwright-core` в `.tools/node_modules` и установленный
Microsoft Edge. Переменная `NODE_PATH` указывает на `.tools/node_modules`.

## Структура каталогов

```text
shared/                 общие модули: конфигурация, БД, клиенты, безопасность
services/identity/      К1: models.py, routes.py, database.py, main.py
services/catalog/       К2: models.py, routes.py, database.py, main.py
services/orders/        К3: models.py, routes.py, database.py, main.py
services/payments/      К4: models.py, routes.py, database.py, main.py
services/reviews/       К5: models.py, routes.py, database.py, main.py
services/support/       К6: models.py, routes.py, database.py, main.py
services/notifications/ сквозной сервис уведомлений
services/audit/         сквозной журнал действий
gateway/                API-шлюз, агрегация и статический интерфейс
frontend/               вход, кабинет live.html и статический прототип ПЧМИ
scripts/                seed, run_all, smoke_test, генерация рисунков
data/                   базы SQLite и загруженные файлы
figures/                рисунки и результаты проверок
```

## Ограничения демонстрационной версии

- пароли хранятся в виде PBKDF2-хеша, серверные сессии выдаются и отзываются;
- подтверждение почты использует фиксированный код `1234`;
- регистрация новых пользователей доступна через API и Swagger, отдельной формы пока нет;
- платёжный шлюз и служба проверки документов имитируются;
- вывод средств исполняется сразу, срок 1-3 дня указан в описании;
- SQLite выбрана для автономного запуска, PostgreSQL остаётся целевой СУБД архитектуры.
