from datetime import datetime, timezone
from typing import Optional

from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel

app = FastAPI(title="Task Mock API")


# --- Pydantic models ---

class TaskStatus:
    NEW = "new"
    IN_PROGRESS = "in_progress"
    DONE = "done"
    ALL = {NEW, IN_PROGRESS, DONE}


class TaskCreate(BaseModel):
    title: str
    description: Optional[str] = None


class TaskStatusUpdate(BaseModel):
    status: str

    def model_post_init(self, __context):
        if self.status not in TaskStatus.ALL:
            raise ValueError(f"status must be one of: {', '.join(sorted(TaskStatus.ALL))}")


class Task(BaseModel):
    id: int
    title: str
    description: Optional[str]
    status: str
    created_at: str


class TaskStats(BaseModel):
    total: int
    by_status: dict[str, int]


# --- In-memory storage ---

_tasks: dict[int, Task] = {}
_next_id: int = 1


def _new_id() -> int:
    global _next_id
    task_id = _next_id
    _next_id += 1
    return task_id


# --- Endpoints ---

@app.post("/tasks", response_model=Task, status_code=201)
def create_task(body: TaskCreate):
    task = Task(
        id=_new_id(),
        title=body.title,
        description=body.description,
        status=TaskStatus.NEW,
        created_at=datetime.now(timezone.utc).isoformat(),
    )
    _tasks[task.id] = task
    return task


@app.get("/tasks/stats", response_model=TaskStats)
def get_stats():
    by_status = {TaskStatus.NEW: 0, TaskStatus.IN_PROGRESS: 0, TaskStatus.DONE: 0}
    for task in _tasks.values():
        by_status[task.status] += 1
    return TaskStats(total=len(_tasks), by_status=by_status)


@app.get("/tasks", response_model=list[Task])
def list_tasks(status: Optional[str] = Query(default=None)):
    if status is not None and status not in TaskStatus.ALL:
        raise HTTPException(
            status_code=422,
            detail=f"Invalid status '{status}'. Must be one of: {', '.join(sorted(TaskStatus.ALL))}",
        )
    tasks = list(_tasks.values())
    if status is not None:
        tasks = [t for t in tasks if t.status == status]
    return tasks


@app.get("/tasks/{task_id}", response_model=Task)
def get_task(task_id: int):
    task = _tasks.get(task_id)
    if task is None:
        raise HTTPException(status_code=404, detail=f"Task {task_id} not found")
    return task


@app.patch("/tasks/{task_id}", response_model=Task)
def update_task_status(task_id: int, body: TaskStatusUpdate):
    task = _tasks.get(task_id)
    if task is None:
        raise HTTPException(status_code=404, detail=f"Task {task_id} not found")
    _tasks[task_id] = task.model_copy(update={"status": body.status})
    return _tasks[task_id]


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
