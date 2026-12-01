# PetCare: кодовая база микросервисного приложения

Учебный проект по дисциплине «Сетевые технологии», лабораторная работа №3.
Предметная область: сервис онлайн-заказа услуг по уходу за домашними животными PetCare.
Кодовая база продолжает архитектуру из лабораторной работы №1 и приложение
из лабораторной работы №2.

## Состав

| Сервис | Порт | Схема PostgreSQL | Назначение |
| --- | --- | --- | --- |
| `identity` | 8001 | `identity` | пользователи, питомцы, верификация, модерация |
| `catalog` | 8002 | `catalog` | категории, услуги, предложения исполнителей |
| `orders` | 8003 | `orders` | заказы, история статусов, черновики |
| `payments` | 8004 | `payments` | платежи, возвраты, вывод средств, баланс |
| `reviews` | 8005 | `reviews` | отзывы и агрегированный рейтинг |
| `support` | 8006 | `support` | обращения, вложения, переписка, решения |
| `notifications` | 8007 | `notifications` | сквозной сервис уведомлений |
| `audit` | 8008 | `audit` | сквозной журнал действий |
| `gateway` | 8080 | нет собственной схемы | API-шлюз и статический интерфейс |

Все сервисы подключаются к базе `petcare` на сервере PostgreSQL 16.9
(`127.0.0.1:5433`). Логическая изоляция сохранена: у каждого сервиса своя схема,
а `search_path` выставляется при подключении. Межсервисные вызовы идут по HTTP
через `shared/clients.py`; внешние ключи между схемами не используются.

## Установка

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

## Подготовка PostgreSQL

Нужен запущенный сервер PostgreSQL 16 с базой `petcare` и пользователем `postgres`.
Параметры подключения задаются переменными окружения:

| Переменная | Значение по умолчанию |
| --- | --- |
| `PETCARE_DB_BACKEND` | `postgres` |
| `PETCARE_PG_HOST` | `127.0.0.1` |
| `PETCARE_PG_PORT` | `5433` |
| `PETCARE_PG_DATABASE` | `petcare` |
| `PETCARE_PG_USER` | `postgres` |
| `PETCARE_PG_PASSWORD` | `petcare` |
| `PETCARE_DATABASE_URL` | собирается из параметров выше |

Схемы создаёт `shared/database.py` оператором `CREATE SCHEMA IF NOT EXISTS`
при первом подключении сервиса. Отдельный SQL-скрипт для этого не нужен.

## Загрузка и перенос данных

Источником демонстрационных данных остаётся набор SQLite из лабораторной работы №2:

```powershell
.\.venv\Scripts\python.exe scripts\seed_demo.py --reset
```

Скрипт создаёт 8 файлов SQLite, 23 таблицы и 81 строку: 7 пользователей, 3 питомца,
4 категории, 8 услуг, 5 предложений исполнителей, 4 заказа, 13 событий истории,
4 платежа, 2 отзыва, 3 обращения, 5 уведомлений и 7 событий журнала.
Пароль всех учётных записей: `petcare123`.

Перенос в PostgreSQL:

```powershell
.\.venv\Scripts\python.exe scripts\migrate_to_postgres.py --reset
```

Скрипт удаляет схемы, создаёт таблицы, копирует строки по именам столбцов,
преобразует логические значения и сдвигает последовательности `SERIAL`.
Сводка сохраняется в `data/postgres_migration.json`.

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
- SQL-консоль: http://127.0.0.1:8080/db
- Swagger шлюза: http://127.0.0.1:8080/docs
- Swagger сервисов: `http://127.0.0.1:8001/docs` ... `http://127.0.0.1:8008/docs`

## SQL-консоль

Страница `/db` показывает параметры соединения, дерево схем и таблиц, выполняет
SELECT-запросы через API шлюза (`gateway/db_console.py`) и выводит результат
таблицей. Консоль работает только с `SELECT` и `WITH`, выполняет один запрос,
возвращает не более 200 строк и прерывает выполнение через 5000 мс.
Соединение открывается в режиме `default_transaction_read_only=on`.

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

Проверка подключения и состава схем:

```powershell
.\.venv\Scripts\python.exe scripts\verify_postgres.py
```

Скрипт запрашивает `/api/health`, метаданные консоли и два SQL-запроса,
сохраняет результат в `figures/postgres_check.json` и печатает число строк
и время выполнения.

Сквозной тест:

```powershell
.\.venv\Scripts\python.exe scripts\smoke_test.py
```

Скрипт проходит 16 вариантов использования, проверки входа и выхода, а также
негативные сценарии. Результаты сохраняются в `figures/smoke_results.json`
и `figures/smoke_output.txt`. Тест рассчитан на чистый набор данных: перед
повторным запуском выполните `scripts/seed_demo.py --reset`,
`scripts/migrate_to_postgres.py --reset` и перезапустите сервисы.

Скриншоты для отчёта:

```powershell
$env:NODE_PATH = "$PWD\.tools\node_modules"
node scripts\db_console_screenshots.js
.\.venv\Scripts\python.exe scripts\make_connection_figure.py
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
gateway/                API-шлюз, SQL-консоль, агрегация и статический интерфейс
frontend/               вход, кабинет live.html, SQL-консоль db.html
scripts/                seed, migrate, run_all, verify, smoke_test, рисунки
data/                   исходные базы SQLite и сводка переноса
figures/                рисунки и результаты проверок
```

## Ограничения демонстрационной версии

- используется один кластер PostgreSQL и восемь схем в базе `petcare`;
  отдельные экземпляры сервера на каждый сервис не развёрнуты;
- таблицы создаёт `SQLModel.metadata.create_all`, миграции Alembic не подключены;
- пароли хранятся в виде PBKDF2-хеша, серверные сессии выдаются и отзываются;
- подтверждение почты использует фиксированный код `1234`;
- регистрация новых пользователей доступна через API и Swagger, отдельной формы пока нет;
- платёжный шлюз и служба проверки документов имитируются;
- вывод средств исполняется сразу, срок 1-3 дня указан в описании;
- SQLite-базы сохраняются как источник демонстрационных данных для повторного переноса.
