import json

import httpx
from langchain_core.tools import tool

from app.config import get_settings

_VALID_STATUSES = {"new", "in_progress", "done"}
_TIMEOUT = 10.0


def _ok(data) -> str:
    return json.dumps({"ok": True, "data": data}, ensure_ascii=False)


def _err(message: str) -> str:
    return json.dumps({"ok": False, "error": message}, ensure_ascii=False)


def _call(method: str, path: str, **kwargs) -> str:
    url = get_settings().api_base_url + path
    try:
        with httpx.Client(timeout=_TIMEOUT) as client:
            response = client.request(method, url, **kwargs)
        response.raise_for_status()
        return _ok(response.json())
    except httpx.HTTPStatusError as e:
        try:
            detail = e.response.json().get("detail", e.response.text)
        except Exception:
            detail = e.response.text
        return _err(f"HTTP {e.response.status_code}: {detail}")
    except httpx.RequestError as e:
        return _err(f"Request failed: {e}")


@tool
def create_task(title: str, description: str = "") -> str:
    """Create a new task. Required: title (string). Optional: description (string). Returns created task with id and status."""
    body = {"title": title}
    if description:
        body["description"] = description
    return _call("POST", "/tasks", json=body)


@tool
def get_task(task_id: int) -> str:
    """Get a single task by its integer id. Returns task fields or error if not found."""
    return _call("GET", f"/tasks/{task_id}")


@tool
def update_task_status(task_id: int, status: str) -> str:
    """Update status of a task. Required: task_id (int), status (one of: 'new', 'in_progress', 'done')."""
    if status not in _VALID_STATUSES:
        return _err("invalid status, must be one of: new, in_progress, done")
    return _call("PATCH", f"/tasks/{task_id}", json={"status": status})


@tool
def list_tasks(status: str = "") -> str:
    """List all tasks. Optional filter: status (one of: 'new', 'in_progress', 'done'). Empty string means no filter."""
    params = {"status": status} if status else {}
    return _call("GET", "/tasks", params=params)


@tool
def get_stats() -> str:
    """Get overall task statistics: total count and counts grouped by status."""
    return _call("GET", "/tasks/stats")


TOOLS = [create_task, get_task, update_task_status, list_tasks, get_stats]
