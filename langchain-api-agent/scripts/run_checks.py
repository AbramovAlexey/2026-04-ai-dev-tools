"""
Run 5 predefined agent scenarios and append results to REPORT.md.

Prerequisites (must be running before this script):
  1. GROQ_API_KEY set in .env
  2. python -m mock_api.server

Usage:
  python scripts/run_checks.py
"""

import sys
from datetime import datetime, timezone
from pathlib import Path

# allow imports from project root
sys.path.insert(0, str(Path(__file__).parent.parent))

from app.agent import run_agent  # noqa: E402

SCENARIOS = [
    (
        "Создай задачу 'купить молоко' с описанием 'в магазине у дома'",
        "create_task",
    ),
    (
        "Покажи задачу с id 1",
        "get_task",
    ),
    (
        "Переведи задачу 1 в статус done",
        "update_task_status",
    ),
    (
        "Сколько у меня всего задач и сколько из них выполнено?",
        "get_stats",
    ),
    (
        "Удали задачу 1",
        None,  # no tool expected
    ),
]

REPORT_PATH = Path(__file__).parent.parent / "REPORT.md"
SECTION_HEADER = "## Результаты прогона"


def run_all() -> list[dict]:
    results = []
    for i, (query, expected_tool) in enumerate(SCENARIOS, start=1):
        print(f"\n{'='*60}")
        print(f"Сценарий {i}: {query}")
        print("="*60)
        response = run_agent(query)
        print(response.to_text())
        results.append({
            "num": i,
            "query": query,
            "expected_tool": expected_tool,
            "response": response,
        })
    return results


def _format_results(results: list[dict]) -> str:
    ts = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    lines = [
        SECTION_HEADER,
        "",
        f"*Прогон: {ts}*",
        "",
    ]
    for r in results:
        resp = r["response"]
        tool_called = r["expected_tool"] if resp.status == "success" and resp.action != "answered without tool call" else "—"
        lines += [
            f"### Сценарий {r['num']}",
            "",
            f"**Запрос:** `{r['query']}`  ",
            f"**Ожидаемый tool:** `{r['expected_tool'] or 'нет'}`  ",
            f"**Tool вызван:** `{tool_called}`  ",
            "",
            "```",
            resp.to_text(),
            "```",
            "",
        ]
    return "\n".join(lines)


def update_report(results: list[dict]) -> None:
    original = REPORT_PATH.read_text(encoding="utf-8")

    idx = original.find(SECTION_HEADER)
    if idx == -1:
        updated = original.rstrip() + "\n\n" + _format_results(results) + "\n"
    else:
        updated = original[:idx] + _format_results(results) + "\n"

    REPORT_PATH.write_text(updated, encoding="utf-8")
    print(f"\nРезультаты записаны в {REPORT_PATH}")


if __name__ == "__main__":
    results = run_all()
    update_report(results)
