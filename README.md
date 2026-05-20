# mcp-project-helper

## Overview

## MCP basics

MCP (Model Context Protocol) is an open protocol that lets AI clients (Claude Code, Cursor, VS Code Copilot, etc.)
talk to local or remote servers that expose **tools**, **resources**, and **prompts**.

When Claude Code opens a project that contains an `.mcp.json` file, it reads the server configuration and
spawns each listed server as a child process. Communication happens over the process's **stdin/stdout pipes**
using JSON-RPC 2.0 messages — this is the stdio transport. Claude Code starts by sending an `initialize`
handshake followed by `tools/list`; the server responds with the full catalogue of available tools and their
schemas. After that, whenever the model decides a tool is useful, it sends a `tools/call` request over stdin
and reads the structured JSON result back from stdout. Nothing goes to a network socket — the entire exchange
is local and synchronous from the model's perspective.

A **tool** in this project is a plain Python function decorated with `@mcp.tool()` from **FastMCP**
(see [src/server.py:L57](src/server.py#L57), [L148](src/server.py#L148), [L244](src/server.py#L244),
[L310](src/server.py#L310)). FastMCP inspects the function's type annotations and docstring at startup and
automatically generates a JSON Schema that is sent to the client during `tools/list`. The model sees that
schema — parameter names, types, defaults, and description — and uses it to decide when and how to call the
tool. No manual schema writing is required: adding a typed argument to the function signature is enough to
expose it to the agent.

## Installation

```bash
git clone <repo-url>
cd mcp-project-helper

python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate

pip install -e .
pip install pytest               # for running tests
```

## Configuration for Claude Code

<!-- Source: https://docs.anthropic.com/en/docs/claude-code/mcp -->

**1. Install dependencies** (if not done yet):

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e .
```

**2. Configure `.env`:**

```bash
cp .env.example .env
# Optionally change ALLOWED_ROOT to the desired directory
```

**3. Set paths in `.mcp.json`:**

The `.mcp.json` file is already in the project root. Replace the placeholder with the real absolute path:

```bash
# Find the absolute path of the project:
pwd
```

Then open `.mcp.json` and replace both occurrences of `/ABSOLUTE/PATH/TO/PROJECT`
with the output of the command above. Example of the final file:

```json
{
  "mcpServers": {
    "project-helper": {
      "type": "stdio",
      "command": "/home/user/mcp-project-helper/.venv/bin/python",
      "args": ["-m", "src.server"],
      "cwd": "/home/user/mcp-project-helper"
    }
  }
}
```

**4. Restart Claude Code:**

Claude Code picks up `.mcp.json` from the working directory automatically when the project is opened.
If the server was already loaded — restart Claude Code or run in the chat:

```
/mcp
```

Click the **Reconnect** button next to `project-helper` if the status shows as `disconnected`.

**5. Verify the server is visible:**

In the Claude Code chat run:

```
/mcp
```

You will see a panel with all connected servers. The `project-helper` server should appear
with the number of available tools (4 tools) and status `connected`.

## Tools

All tools operate inside `ALLOWED_ROOT` (configured via `.env`). Paths that escape the root are rejected.

---

### `search_files`

Full-text search across every text file in the tree.

| Parameter | Type | Default | Description |
|---|---|---|---|
| `query` | string | — | Text to search for |
| `path` | string | `"."` | Sub-directory to restrict search |
| `case_sensitive` | bool | `false` | Case-sensitive matching |

Binary files and files > 5 MB are skipped. Returns at most 200 matches.

**Input:**
```json
{ "query": "Greeter", "path": ".", "case_sensitive": false }
```
**Output:**
```json
{
  "status": "success",
  "matches": [
    { "file": "sample.py", "line": 5,  "text": "class Greeter:" },
    { "file": "sample.py", "line": 16, "text": "        return f\"Greeter(greeting={self.greeting!r})\"" }
  ],
  "total": 2
}
```

---

### `list_symbols`

Parse a Python file with `ast` and return every top-level function, class, and method.

| Parameter | Type | Default | Description |
|---|---|---|---|
| `file_path` | string | — | Path to `.py` file relative to `ALLOWED_ROOT` |

**Input:**
```json
{ "file_path": "sample.py" }
```
**Output:**
```json
{
  "status": "success",
  "file": "sample.py",
  "symbols": [
    { "name": "hello",         "kind": "function", "line": 1,  "is_public": true },
    { "name": "Greeter",       "kind": "class",    "line": 5,  "is_public": true },
    { "name": "Greeter.__init__", "kind": "method","line": 6,  "is_public": false },
    { "name": "Greeter.greet", "kind": "method",   "line": 10, "is_public": true },
    { "name": "Greeter.__repr__","kind": "method", "line": 13, "is_public": false }
  ]
}
```

---

### `read_file_range`

Read a slice of lines from any text file. At most 500 lines per call.

| Parameter | Type | Default | Description |
|---|---|---|---|
| `file_path` | string | — | Path to file relative to `ALLOWED_ROOT` |
| `start` | int | `1` | First line (1-indexed, inclusive) |
| `end` | int \| null | null | Last line (inclusive); omit for end-of-file |

**Input:**
```json
{ "file_path": "sample.py", "start": 5, "end": 10 }
```
**Output:**
```json
{
  "status": "success",
  "file": "sample.py",
  "start": 5,
  "end": 10,
  "content": "class Greeter:\n    def __init__(self, greeting: str = \"Hi\") -> None:\n        self.greeting = greeting\n\n    def greet(self, name: str) -> str:\n        return f\"{self.greeting}, {name}!\"",
  "total_lines": 16
}
```

---

### `run_tests`

Run `pytest` inside `ALLOWED_ROOT`. Timeout: 60 s. Output is truncated to the last 4 000 / 2 000 chars.

| Parameter | Type | Default | Description |
|---|---|---|---|
| `test_path` | string | `"."` | Sub-path within `ALLOWED_ROOT` to pass to pytest |

**Input:**
```json
{ "test_path": "." }
```
**Output:**
```json
{
  "status": "success",
  "exit_code": 0,
  "stdout_tail": "7 passed in 0.34s\n",
  "stderr_tail": "",
  "duration_sec": 0.51
}
```

## Tool outputs contract

Every tool response is a JSON object that always contains `"status"` (`"success"` or `"error"`).

- **`status: "error"`** — the key `"error"` is present and contains a human-readable message. All other payload fields may be absent or empty. No exception is raised to the MCP layer.
- **`status: "success"`** — the key `"error"` is absent. All documented payload fields are present.
- **Paths in responses** are always relative to `ALLOWED_ROOT` (e.g. `"sample.py"`, not an absolute path). The server never reveals the absolute filesystem location of `ALLOWED_ROOT`.
- **Path validation** happens before any I/O: if the resolved path escapes `ALLOWED_ROOT`, the tool returns `status: "error"` immediately.
- **Numeric limits** are enforced silently: `search_files` caps at 200 matches, `read_file_range` caps at 500 lines. The response always reflects the actual returned count, not the cap.
- **Binary / undecodable files** are skipped by `search_files` without raising an error.
- **Stdout is never used for logging** — all log output goes to `stderr` and `logs/mcp.log`.

## Demo runs

### 1. search_files — search for "Greeter"

- **User query:** Найди "Greeter" в проекте.
- **Expected tool:** `search_files`
- **Actual call (from logs/mcp.log):**
  ```
  2026-05-20 15:46:11,392 INFO mcp.tools search_files called query='Greeter' path='.' case_sensitive=False
  2026-05-20 15:46:11,393 INFO mcp.tools search_files status=success total=4
  ```
- **Result summary:** 4 matches found — class definition and `__repr__` in `sample.py`, import and usage in `sample.md`.

---

### 2. list_symbols — public symbols in sample.py

- **User query:** Покажи все публичные функции и классы в sample.py.
- **Expected tool:** `list_symbols`
- **Actual call (from logs/mcp.log):**
  ```
  2026-05-20 15:58:29,000 INFO mcp.tools list_symbols called file_path='sample.py'
  2026-05-20 15:58:29,001 INFO mcp.tools list_symbols status=success total=5
  ```
- **Result summary:** 5 symbols returned; 3 public: function `hello`, class `Greeter`, method `Greeter.greet`. Private `__init__` and `__repr__` are marked `is_public: false`.

---

### 3. run_tests — running tests

- **User query:** Запусти тесты и покажи результат.
- **Expected tool:** `run_tests`
- **Actual call (from logs/mcp.log):**
  ```
  2026-05-20 15:58:55,805 INFO mcp.tools run_tests called test_path='.'
  2026-05-20 15:58:56,262 INFO mcp.tools run_tests status=success exit_code=5 duration=0.46s
  ```
- **Result summary:** `exit_code=5` — pytest found no tests: the project has no tests yet.

---

### 4. search_files — case-insensitive search for "hello"

- **User query:** Найди все вхождения "hello" без учёта регистра.
- **Expected tool:** `search_files`
- **Actual call (from logs/mcp.log):**
  ```
  2026-05-20 16:00:29,283 INFO mcp.tools search_files called query='hello' path='.' case_sensitive=False
  2026-05-20 16:00:29,284 INFO mcp.tools search_files status=success total=2
  ```
- **Result summary:** 2 matches found in `sample.py`: the `def hello(...)` definition line and the return value `"Hello, {name}!"`.

---

### 5. pytest question — answered from model knowledge

- **User query:** Что означает exit code 5 в pytest?
- **Expected tool:** —
- **Actual call:** No MCP call — general question answered from model training data.
- **Result summary:** The model answered directly: exit code 5 means pytest found no tests matching the given filters. No tools needed since the question requires no access to project files.

---

### 6. Python syntax question — answered from model knowledge

- **User query:** Чем `ast.walk` отличается от прямого обхода `tree.body`?
- **Expected tool:** —
- **Actual call:** No MCP call — question about the Python standard library, no file access required.
- **Result summary:** The model explained from knowledge: `ast.walk` traverses the entire tree recursively (including nested functions and classes), while `tree.body` gives only top-level nodes. Calling `search_files` or `list_symbols` would have been unnecessary.

## Code references

- **Server startup and tool registration** — [src/server.py:L34](src/server.py#L34) (`FastMCP` init), `@mcp.tool()` decorators at [L57](src/server.py#L57), [L148](src/server.py#L148), [L244](src/server.py#L244), [L310](src/server.py#L310), entry point [src/server.py:L370-L376](src/server.py#L370-L376)

- **Tool `search_files`** — implementation [src/server.py:L57-L127](src/server.py#L57-L127), logging [L77-L82](src/server.py#L77-L82) (call) and [L126](src/server.py#L126) (result)

- **Tool `list_symbols`** — implementation [src/server.py:L148-L241](src/server.py#L148-L241), logging [L162](src/server.py#L162) (call) and [L240](src/server.py#L240) (result)

- **Tool `read_file_range`** — implementation [src/server.py:L244-L307](src/server.py#L244-L307), logging [L264-L266](src/server.py#L264-L266) (call) and [L296-L299](src/server.py#L296-L299) (result)

- **Tool `run_tests`** — implementation [src/server.py:L310-L367](src/server.py#L310-L367), logging [L324](src/server.py#L324) (call) and [L352-L355](src/server.py#L352-L355) (result)

- **Response contract** — [README.md: Tool outputs contract section](README.md#L223)

- **Demo runs** — [README.md: Demo runs section](README.md#L237), raw logs: [logs/mcp.log](logs/mcp.log)
