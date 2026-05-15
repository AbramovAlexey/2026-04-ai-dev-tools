import json

from langchain.agents import create_agent
from langchain_core.messages import AIMessage, ToolMessage
from langchain_groq import ChatGroq

from app.config import get_settings
from app.schemas import AgentResponse
from app.tools import TOOLS

_TOOLS_BY_NAME = {t.name: t for t in TOOLS}

SYSTEM_PROMPT = """
Ты — API-оператор для управления задачами (tasks). Твоя единственная работа — понимать запрос пользователя и вызывать подходящий tool.

СТРОГИЕ ПРАВИЛА:
1. Для ЛЮБОЙ операции с задачами вызывай tool. Не выдумывай id, title, статусы, статистику.
2. Не отвечай на вопрос напрямую, если для ответа нужны данные — сначала вызови tool.
3. Если в запросе не хватает обязательных данных (например, нет id или title) — задай ОДИН короткий уточняющий вопрос, не вызывая tool.
4. Если запрошенная операция не покрывается tools (удаление, изменение title и т.п.) — коротко скажи, что такой операции нет. Не вызывай tool.
5. После tool-вызова: кратко перескажи результат на русском, без лишних подробностей.
6. Никогда не упоминай URL, HTTP-методы, JSON и внутреннюю реализацию.

Доступные операции (используй точные имена tools):
- create_task — создать задачу (нужен title)
- get_task — получить задачу по id
- update_task_status — обновить статус (значения: new, in_progress, done)
- list_tasks — список задач (опционально с фильтром по статусу)
- get_stats — общая статистика по задачам
"""


def build_agent():
    settings = get_settings()
    llm = ChatGroq(
        model=settings.llm_model,
        api_key=settings.groq_api_key,
        temperature=0,
    )
    return create_agent(llm, tools=TOOLS, system_prompt=SYSTEM_PROMPT)


def run_agent(query: str) -> AgentResponse:
    agent = build_agent()
    try:
        result = agent.invoke({"messages": [{"role": "user", "content": query}]})
    except Exception as e:
        return AgentResponse(status="error", action="agent_error", data=None, errors=str(e))

    messages = result.get("messages", [])

    # collect tool calls and their outputs from the message history
    tool_calls: list[dict] = []
    tool_outputs: dict[str, str] = {}

    for msg in messages:
        if isinstance(msg, AIMessage) and msg.tool_calls:
            tool_calls.extend(msg.tool_calls)
        elif isinstance(msg, ToolMessage):
            tool_outputs[msg.tool_call_id] = msg.content

    # Fallback: some models emit tool calls as raw JSON in content
    # instead of populating the structured tool_calls field.
    if not tool_calls:
        for msg in messages:
            if not isinstance(msg, AIMessage) or not msg.content:
                continue
            try:
                parsed_content = json.loads(msg.content)
            except (json.JSONDecodeError, TypeError):
                continue
            if isinstance(parsed_content, dict) and "name" in parsed_content and "arguments" in parsed_content:
                tool_name = parsed_content["name"]
                tool = _TOOLS_BY_NAME.get(tool_name)
                if tool is None:
                    break
                try:
                    raw_output = tool.invoke(parsed_content["arguments"])
                    parsed = json.loads(raw_output)
                    data = parsed.get("data") if isinstance(parsed, dict) else parsed
                except Exception as e:
                    return AgentResponse(status="error", action=f"called {tool_name}", data=None, errors=str(e))
                return AgentResponse(status="success", action=f"called {tool_name}", data=data, errors=None)

        return AgentResponse(
            status="success",
            action="answered without tool call",
            data=None,
            errors=None,
        )

    last_call = tool_calls[-1]
    tool_name = last_call.get("name", "unknown_tool")
    raw_output = tool_outputs.get(last_call.get("id", ""), "")

    try:
        parsed = json.loads(raw_output)
        data = parsed.get("data") if isinstance(parsed, dict) else parsed
    except (json.JSONDecodeError, TypeError):
        data = {"raw": raw_output}

    return AgentResponse(
        status="success",
        action=f"called {tool_name}",
        data=data,
        errors=None,
    )
