import json
import socket
import subprocess
import sys
import time
from pathlib import Path

import pytest

# allow running tests from any working directory
sys.path.insert(0, str(Path(__file__).parent.parent))

import app.config as config_module
from app.tools import (
    create_task,
    get_stats,
    get_task,
    list_tasks,
    update_task_status,
)

TEST_PORT = 8001
TEST_BASE_URL = f"http://127.0.0.1:{TEST_PORT}"


def _wait_for_port(host: str, port: int, timeout: float = 10.0) -> None:
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            with socket.create_connection((host, port), timeout=0.5):
                return
        except OSError:
            time.sleep(0.2)
    raise RuntimeError(f"Server {host}:{port} not ready after {timeout}s")


@pytest.fixture(scope="module")
def live_api():
    proc = subprocess.Popen(
        [
            sys.executable, "-m", "uvicorn",
            "mock_api.server:app",
            "--host", "127.0.0.1",
            "--port", str(TEST_PORT),
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        cwd=str(Path(__file__).parent.parent),
    )
    _wait_for_port("127.0.0.1", TEST_PORT)

    original_url = config_module.Settings.api_base_url
    config_module.Settings.api_base_url = TEST_BASE_URL
    yield
    config_module.Settings.api_base_url = original_url
    proc.terminate()
    proc.wait(timeout=5)


def _parse(raw: str) -> dict:
    return json.loads(raw)


# --- create_task ---

def test_create_task_returns_ok(live_api):
    result = _parse(create_task.invoke({"title": "buy milk", "description": "at corner shop"}))
    assert result["ok"] is True
    data = result["data"]
    assert data["title"] == "buy milk"
    assert data["description"] == "at corner shop"
    assert data["status"] == "new"
    assert isinstance(data["id"], int)


def test_create_task_minimal(live_api):
    result = _parse(create_task.invoke({"title": "minimal"}))
    assert result["ok"] is True
    assert result["data"]["title"] == "minimal"


# --- get_task ---

def test_get_task_existing(live_api):
    created = _parse(create_task.invoke({"title": "fetch me"}))
    task_id = created["data"]["id"]

    result = _parse(get_task.invoke({"task_id": task_id}))
    assert result["ok"] is True
    assert result["data"]["id"] == task_id


def test_get_task_not_found(live_api):
    result = _parse(get_task.invoke({"task_id": 999999}))
    assert result["ok"] is False
    assert "999999" in result["error"]


# --- list_tasks ---

def test_list_tasks_no_filter(live_api):
    result = _parse(list_tasks.invoke({"status": ""}))
    assert result["ok"] is True
    assert isinstance(result["data"], list)


def test_list_tasks_filter_by_status(live_api):
    result = _parse(list_tasks.invoke({"status": "new"}))
    assert result["ok"] is True
    assert all(t["status"] == "new" for t in result["data"])


# --- update_task_status ---

def test_update_task_status_valid(live_api):
    created = _parse(create_task.invoke({"title": "to update"}))
    task_id = created["data"]["id"]

    result = _parse(update_task_status.invoke({"task_id": task_id, "status": "done"}))
    assert result["ok"] is True
    assert result["data"]["status"] == "done"


def test_update_task_status_invalid(live_api):
    result = _parse(update_task_status.invoke({"task_id": 1, "status": "flying"}))
    assert result["ok"] is False
    assert "invalid status" in result["error"]


# --- get_stats ---

def test_get_stats_shape(live_api):
    result = _parse(get_stats.invoke({}))
    assert result["ok"] is True
    data = result["data"]
    assert "total" in data
    assert "by_status" in data
    assert set(data["by_status"].keys()) == {"new", "in_progress", "done"}


def test_get_stats_counts_match(live_api):
    result = _parse(get_stats.invoke({}))
    data = result["data"]
    assert data["total"] == sum(data["by_status"].values())
