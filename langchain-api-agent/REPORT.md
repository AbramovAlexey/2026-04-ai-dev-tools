# Отчёт по заданию: LangChain API Agent

## Описание

AI-агент на LangChain, взаимодействующий с локальным mock API задач через естественный язык на русском.
В качестве LLM используется `llama-3.3-70b-versatile` через Groq API.
Агент выбирает нужный tool по смыслу запроса, вызывает HTTP-эндпоинт и возвращает результат.
CLI-запуск: `python main.py "запрос"`.

## Окружение

- LLM: `llama-3.3-70b-versatile` через Groq API
- API: локальный FastAPI mock (`http://localhost:8000`)
- Фреймворк: LangChain 1.x + `create_agent`

## Сценарии проверки

| № | Запрос | Ожидаемый tool | Tool вызван? |
|---|--------|---------------|--------------|
| 1 | `"Создай задачу 'купить молоко' с описанием 'в магазине у дома'"` | `create_task` | — |
| 2 | `"Покажи задачу с id 1"` | `get_task` | — |
| 3 | `"Переведи задачу 1 в статус done"` | `update_task_status` | — |
| 4 | `"Сколько у меня всего задач и сколько из них выполнено?"` | `get_stats` | — |
| 5 | `"Удали задачу 1"` | *(нет — отказ)* | — |

*Запустите `python scripts/run_checks.py` для заполнения раздела «Результаты прогона».*

## Навигация по коду

### Где объявлены tools и выполняется реальный вызов API

| Что | Файл | Строки |
|-----|------|--------|
| Вспомогательная функция HTTP-вызова (`_call`) | `app/tools.py` | 20–34 |
| Реальный HTTP-запрос (`client.request`) | `app/tools.py` | 24 |
| Объявление `create_task` (`@tool`) | `app/tools.py` | 37–43 |
| Объявление `get_task` (`@tool`) | `app/tools.py` | 46–49 |
| Объявление `update_task_status` (`@tool`) | `app/tools.py` | 52–57 |
| Объявление `list_tasks` (`@tool`) | `app/tools.py` | 60–64 |
| Объявление `get_stats` (`@tool`) | `app/tools.py` | 67–70 |
| Список всех tools (`TOOLS`) | `app/tools.py` | 73 |

Все tools используют единственную точку HTTP-вызова — `_call()` (`app/tools.py:20`).
Там же централизована обработка ошибок: `httpx.HTTPStatusError` (4xx/5xx) и `httpx.RequestError` (сеть).

### Где описаны требования к формату ответа агента

| Что | Файл | Строки |
|-----|------|--------|
| Pydantic-модель `AgentResponse` (поля `status`, `action`, `data`, `errors`) | `app/schemas.py` | 17–21 |
| Метод `to_text()` — текстовый формат вывода | `app/schemas.py` | 23–30 |
| Формирование `AgentResponse` при успехе | `app/agent.py` | 76–82 |
| Формирование `AgentResponse` при ошибке | `app/agent.py` | 46 |
| Вывод через `to_text()` в CLI | `main.py` | 10 |

## Результаты прогона

*Прогон: 2026-05-15 09:51 UTC*

### Сценарий 1

**Запрос:** `Создай задачу 'купить молоко' с описанием 'в магазине у дома'`  
**Ожидаемый tool:** `create_task`  
**Tool вызван:** `create_task`  

```
Status: success
Action: called create_task
Data: {"id": 2, "title": "купить молоко", "description": "в магазине у дома", "status": "new", "created_at": "2026-05-15T09:51:41.038195+00:00"}
Errors: -
```

### Сценарий 2

**Запрос:** `Покажи задачу с id 1`  
**Ожидаемый tool:** `get_task`  
**Tool вызван:** `get_task`  

```
Status: success
Action: called get_task
Data: {"id": 1, "title": "купить молоко", "description": "в магазине у дома", "status": "new", "created_at": "2026-05-15T09:46:38.040639+00:00"}
Errors: -
```

### Сценарий 3

**Запрос:** `Переведи задачу 1 в статус done`  
**Ожидаемый tool:** `update_task_status`  
**Tool вызван:** `update_task_status`  

```
Status: success
Action: called update_task_status
Data: {"id": 1, "title": "купить молоко", "description": "в магазине у дома", "status": "done", "created_at": "2026-05-15T09:46:38.040639+00:00"}
Errors: -
```

### Сценарий 4

**Запрос:** `Сколько у меня всего задач и сколько из них выполнено?`  
**Ожидаемый tool:** `get_stats`  
**Tool вызван:** `get_stats`  

```
Status: success
Action: called get_stats
Data: {"total": 2, "by_status": {"new": 1, "in_progress": 0, "done": 1}}
Errors: -
```

### Сценарий 5

**Запрос:** `Удали задачу 1`  
**Ожидаемый tool:** `нет`  
**Tool вызван:** `—`  

```
Status: success
Action: answered without tool call
Data: -
Errors: -
```

