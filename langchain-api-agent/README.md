# LangChain API Agent

Минимальный AI-агент на LangChain, который взаимодействует с локальным mock API задач через инструменты (tools). В качестве LLM используется `llama-3.3-70b-versatile` через Groq API.

## Требования

- Python 3.10+
- Аккаунт на [Groq](https://console.groq.com) и API-ключ (бесплатно, без карты)

## Установка

```bash
cd langchain-api-agent

# Создать виртуальное окружение
python3 -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate

# Установить зависимости
pip install -r requirements.txt

# Настроить переменные окружения
cp .env.example .env
# Открыть .env и вставить свой GROQ_API_KEY
```

Получить API-ключ: [console.groq.com/keys](https://console.groq.com/keys) → Create API Key.

## Запуск mock API

В первом терминале (с активным venv):

```bash
python -m mock_api.server
```

После старта документация доступна на `http://localhost:8000/docs`.

## Запуск агента

Во втором терминале (с активным venv):

```bash
python main.py "создай задачу 'купить молоко'"
python main.py "покажи все задачи"
python main.py "обнови статус задачи 1 на in_progress"
python main.py "покажи статистику"
```

Агент завершается с кодом `0` при успехе и `1` при ошибке.

## Проверочный прогон (5 сценариев)

```bash
python scripts/run_checks.py
```

Результаты автоматически записываются в `REPORT.md`.

## Тесты

```bash
pytest tests/
```

## Эндпоинты mock API

| Метод | Путь | Описание |
|-------|------|----------|
| `POST` | `/tasks` | Создать задачу |
| `GET` | `/tasks` | Список задач (фильтр: `?status=new\|in_progress\|done`) |
| `GET` | `/tasks/stats` | Статистика по статусам |
| `GET` | `/tasks/{id}` | Получить задачу по id |
| `PATCH` | `/tasks/{id}` | Обновить статус задачи |
