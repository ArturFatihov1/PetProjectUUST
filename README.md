# Практическая работа №3

Todo API на FastAPI.

Все команды выполняются из корня репозитория.

## Запуск

```powershell
python -m venv venv
.\venv\Scripts\python.exe -m pip install fastapi uvicorn
.\venv\Scripts\python.exe -m uvicorn api:app --host 0.0.0.0 --port 8000 --reload
```

## Адреса

| Сервис | Адрес | Страницы |
| --- | --- | --- |
| Todo API | http://127.0.0.1:8000 | `/todo`, `/docs` |
