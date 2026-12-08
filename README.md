# Лабораторная работа №2

Микросервисное приложение PetCare: 8 сервисов, API-шлюз и SQLite.

Все команды выполняются из корня репозитория.

## Запуск

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe scripts\seed_demo.py --reset
.\.venv\Scripts\python.exe scripts\run_all.py
```

Остановка:

```powershell
.\.venv\Scripts\python.exe scripts\stop_all.py
```

## Адреса

| Сервис | Адрес | Страницы |
| --- | --- | --- |
| Шлюз | http://127.0.0.1:8080 | `/`, `/live.html`, `/docs` |
| identity | http://127.0.0.1:8001 | `/docs` |
| catalog | http://127.0.0.1:8002 | `/docs` |
| orders | http://127.0.0.1:8003 | `/docs` |
| payments | http://127.0.0.1:8004 | `/docs` |
| reviews | http://127.0.0.1:8005 | `/docs` |
| support | http://127.0.0.1:8006 | `/docs` |
| notifications | http://127.0.0.1:8007 | `/docs` |
| audit | http://127.0.0.1:8008 | `/docs` |

Базы данных — локальные SQLite-файлы в `data/`.
