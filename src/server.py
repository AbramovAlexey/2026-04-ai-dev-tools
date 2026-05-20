import ast
import logging
import os
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from mcp.server.fastmcp import FastMCP

load_dotenv()

ALLOWED_ROOT = Path(os.getenv("ALLOWED_ROOT", "./sandbox")).resolve()

# Configure logging: stderr + rotating file. Never write to stdout — that's the MCP wire.
_log_dir = Path("logs")
_log_dir.mkdir(exist_ok=True)

_formatter = logging.Formatter("%(asctime)s %(levelname)s %(name)s %(message)s")

_file_handler = logging.FileHandler(_log_dir / "mcp.log", encoding="utf-8")
_file_handler.setFormatter(_formatter)

_stderr_handler = logging.StreamHandler(sys.stderr)
_stderr_handler.setFormatter(_formatter)

logging.basicConfig(level=logging.INFO, handlers=[_file_handler, _stderr_handler])

logger = logging.getLogger(__name__)
tools_logger = logging.getLogger("mcp.tools")

mcp = FastMCP("mcp-project-helper")

_MAX_MATCHES = 200
_MAX_FILE_BYTES = 5 * 1024 * 1024  # 5 MB


def _is_binary(data: bytes) -> bool:
    """Heuristic: treat file as binary if it contains a null byte in the first 8 KB."""
    return b"\x00" in data[:8192]


def _resolve_search_root(path: str) -> tuple[Path | None, str | None]:
    """Resolve *path* relative to ALLOWED_ROOT; return (resolved, None) or (None, error_msg)."""
    candidate = (ALLOWED_ROOT / path).resolve()
    try:
        candidate.relative_to(ALLOWED_ROOT)
    except ValueError:
        return None, f"Path '{path}' resolves outside ALLOWED_ROOT ({ALLOWED_ROOT})"
    if not candidate.exists():
        return None, f"Path '{candidate}' does not exist"
    return candidate, None


@mcp.tool(
    description=(
        "Search for a text query across all text files under ALLOWED_ROOT. "
        "Returns up to 200 matching lines with file path, line number, and line content. "
        "Binary files and files larger than 5 MB are skipped automatically."
    )
)
def search_files(
    query: str,
    path: str = ".",
    case_sensitive: bool = False,
) -> dict[str, Any]:
    """
    Search for *query* in every text file inside ALLOWED_ROOT / *path*.

    Args:
        query: Text to search for.
        path: Sub-path within ALLOWED_ROOT to restrict the search (default: root).
        case_sensitive: Whether the match is case-sensitive (default: false).
    """
    tools_logger.info(
        "search_files called query=%r path=%r case_sensitive=%s",
        query,
        path,
        case_sensitive,
    )

    search_root, err = _resolve_search_root(path)
    if err:
        tools_logger.info("search_files error=%s", err)
        return {"status": "error", "error": err, "matches": [], "total": 0}

    needle = query if case_sensitive else query.lower()
    matches: list[dict[str, Any]] = []

    for filepath in sorted(search_root.rglob("*")):
        if not filepath.is_file():
            continue
        if filepath.stat().st_size > _MAX_FILE_BYTES:
            tools_logger.debug("search_files skipping large file %s", filepath)
            continue

        try:
            raw = filepath.read_bytes()
        except OSError:
            continue

        if _is_binary(raw):
            continue

        try:
            text = raw.decode("utf-8")
        except UnicodeDecodeError:
            try:
                text = raw.decode("latin-1")
            except UnicodeDecodeError:
                continue

        rel = str(filepath.relative_to(ALLOWED_ROOT))
        for lineno, line in enumerate(text.splitlines(), start=1):
            haystack = line if case_sensitive else line.lower()
            if needle in haystack:
                matches.append({"file": rel, "line": lineno, "text": line.rstrip()})
                if len(matches) >= _MAX_MATCHES:
                    break

        if len(matches) >= _MAX_MATCHES:
            break

    tools_logger.info("search_files status=success total=%d", len(matches))
    return {"status": "success", "matches": matches, "total": len(matches)}


_MAX_READ_LINES = 500
_RUN_TESTS_TIMEOUT = 60


def _resolve_file(file_path: str) -> tuple[Path | None, str | None]:
    """Resolve *file_path* relative to ALLOWED_ROOT; ensure it is a file that exists."""
    candidate = (ALLOWED_ROOT / file_path).resolve()
    try:
        candidate.relative_to(ALLOWED_ROOT)
    except ValueError:
        return None, f"Path '{file_path}' resolves outside ALLOWED_ROOT ({ALLOWED_ROOT})"
    if not candidate.exists():
        return None, f"File '{candidate}' does not exist"
    if not candidate.is_file():
        return None, f"'{candidate}' is not a file"
    return candidate, None


@mcp.tool(
    description=(
        "Parse a Python source file with the ast module and return every top-level "
        "function, class, and method with its name, kind, line number, and visibility. "
        "Non-Python files are rejected with status=error."
    )
)
def list_symbols(file_path: str) -> dict[str, Any]:
    """
    List all functions, classes, and methods defined in a Python file.

    Args:
        file_path: Path to the .py file, relative to ALLOWED_ROOT.
    """
    tools_logger.info("list_symbols called file_path=%r", file_path)

    if not file_path.endswith(".py"):
        err = f"'{file_path}' is not a Python file (.py required)"
        tools_logger.info("list_symbols error=%s", err)
        return {"status": "error", "error": err, "file": file_path, "symbols": []}

    resolved, err = _resolve_file(file_path)
    if err:
        tools_logger.info("list_symbols error=%s", err)
        return {"status": "error", "error": err, "file": file_path, "symbols": []}

    try:
        source = resolved.read_text(encoding="utf-8")
        tree = ast.parse(source, filename=str(resolved))
    except SyntaxError as exc:
        err = f"Syntax error in '{file_path}': {exc}"
        tools_logger.info("list_symbols error=%s", err)
        return {"status": "error", "error": err, "file": file_path, "symbols": []}

    symbols: list[dict[str, Any]] = []
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            kind: str
            if isinstance(node, ast.ClassDef):
                kind = "class"
                symbols.append({
                    "name": node.name,
                    "kind": kind,
                    "line": node.lineno,
                    "is_public": not node.name.startswith("_"),
                })
                for item in node.body:
                    if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)):
                        symbols.append({
                            "name": f"{node.name}.{item.name}",
                            "kind": "method",
                            "line": item.lineno,
                            "is_public": not item.name.startswith("_"),
                        })
            else:
                # only top-level functions (not nested inside a class — those are handled above)
                parent = getattr(node, "_parent", None)
                if parent is None:
                    symbols.append({
                        "name": node.name,
                        "kind": "function",
                        "line": node.lineno,
                        "is_public": not node.name.startswith("_"),
                    })

    # ast.walk gives no parent info; redo with a simple top-level + class-body pass
    symbols = []
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            symbols.append({
                "name": node.name,
                "kind": "function",
                "line": node.lineno,
                "is_public": not node.name.startswith("_"),
            })
        elif isinstance(node, ast.ClassDef):
            symbols.append({
                "name": node.name,
                "kind": "class",
                "line": node.lineno,
                "is_public": not node.name.startswith("_"),
            })
            for item in node.body:
                if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    symbols.append({
                        "name": f"{node.name}.{item.name}",
                        "kind": "method",
                        "line": item.lineno,
                        "is_public": not item.name.startswith("_"),
                    })

    rel = str(resolved.relative_to(ALLOWED_ROOT))
    tools_logger.info("list_symbols status=success total=%d", len(symbols))
    return {"status": "success", "file": rel, "symbols": symbols}


@mcp.tool(
    description=(
        "Read a contiguous range of lines from a text file inside ALLOWED_ROOT. "
        "Lines are 1-indexed. At most 500 lines are returned per call. "
        "Useful for inspecting a specific function or section without loading the whole file."
    )
)
def read_file_range(
    file_path: str,
    start: int = 1,
    end: int | None = None,
) -> dict[str, Any]:
    """
    Read lines *start* through *end* (inclusive, 1-indexed) from a file.

    Args:
        file_path: Path to the file, relative to ALLOWED_ROOT.
        start: First line to return (default: 1).
        end: Last line to return inclusive. Omit for end-of-file (capped at start+499).
    """
    tools_logger.info(
        "read_file_range called file_path=%r start=%d end=%s", file_path, start, end
    )

    resolved, err = _resolve_file(file_path)
    if err:
        tools_logger.info("read_file_range error=%s", err)
        return {"status": "error", "error": err, "file": file_path}

    if start < 1:
        err = f"'start' must be >= 1, got {start}"
        tools_logger.info("read_file_range error=%s", err)
        return {"status": "error", "error": err, "file": file_path}

    try:
        lines = resolved.read_text(encoding="utf-8").splitlines()
    except UnicodeDecodeError:
        err = f"Cannot decode '{file_path}' as UTF-8"
        tools_logger.info("read_file_range error=%s", err)
        return {"status": "error", "error": err, "file": file_path}

    total_lines = len(lines)
    effective_end = min(end, total_lines) if end is not None else min(start + _MAX_READ_LINES - 1, total_lines)
    effective_end = min(effective_end, start + _MAX_READ_LINES - 1)

    if start > total_lines:
        err = f"'start' ({start}) exceeds file length ({total_lines} lines)"
        tools_logger.info("read_file_range error=%s", err)
        return {"status": "error", "error": err, "file": file_path}

    content = "\n".join(lines[start - 1 : effective_end])
    rel = str(resolved.relative_to(ALLOWED_ROOT))
    tools_logger.info(
        "read_file_range status=success lines=%d-%d total=%d",
        start, effective_end, total_lines,
    )
    return {
        "status": "success",
        "file": rel,
        "start": start,
        "end": effective_end,
        "content": content,
        "total_lines": total_lines,
    }


@mcp.tool(
    description=(
        "Run pytest inside ALLOWED_ROOT with a 60-second timeout. "
        "Returns exit code, last 4000 chars of stdout, last 2000 chars of stderr, "
        "and wall-clock duration. The test path is resolved relative to ALLOWED_ROOT."
    )
)
def run_tests(test_path: str = ".") -> dict[str, Any]:
    """
    Execute pytest and return its output.

    Args:
        test_path: Sub-path within ALLOWED_ROOT to pass to pytest (default: all tests).
    """
    tools_logger.info("run_tests called test_path=%r", test_path)

    candidate = (ALLOWED_ROOT / test_path).resolve()
    try:
        candidate.relative_to(ALLOWED_ROOT)
    except ValueError:
        err = f"test_path '{test_path}' resolves outside ALLOWED_ROOT ({ALLOWED_ROOT})"
        tools_logger.info("run_tests error=%s", err)
        return {"status": "error", "error": err}

    if not candidate.exists():
        err = f"test_path '{candidate}' does not exist"
        tools_logger.info("run_tests error=%s", err)
        return {"status": "error", "error": err}

    cmd = [sys.executable, "-m", "pytest", str(candidate), "--tb=short", "-q"]
    t0 = time.monotonic()
    try:
        proc = subprocess.run(
            cmd,
            cwd=ALLOWED_ROOT,
            capture_output=True,
            text=True,
            timeout=_RUN_TESTS_TIMEOUT,
        )
        duration = round(time.monotonic() - t0, 2)
        stdout_tail = proc.stdout[-4000:] if proc.stdout else ""
        stderr_tail = proc.stderr[-2000:] if proc.stderr else ""
        tools_logger.info(
            "run_tests status=success exit_code=%d duration=%.2fs",
            proc.returncode, duration,
        )
        return {
            "status": "success",
            "exit_code": proc.returncode,
            "stdout_tail": stdout_tail,
            "stderr_tail": stderr_tail,
            "duration_sec": duration,
        }
    except subprocess.TimeoutExpired:
        duration = round(time.monotonic() - t0, 2)
        err = f"pytest timed out after {_RUN_TESTS_TIMEOUT}s"
        tools_logger.info("run_tests error=%s", err)
        return {"status": "error", "error": err, "duration_sec": duration}


def main() -> None:
    logger.info("Starting mcp-project-helper, ALLOWED_ROOT=%s", ALLOWED_ROOT)
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
