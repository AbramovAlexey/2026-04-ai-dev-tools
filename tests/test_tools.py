"""Direct (no-transport) unit tests for MCP tool functions."""

import os
from pathlib import Path

import pytest

# Point ALLOWED_ROOT at the real sandbox before importing the module so that
# the module-level Path.resolve() picks up the right directory.
_SANDBOX = (Path(__file__).parent.parent / "sandbox").resolve()
os.environ.setdefault("ALLOWED_ROOT", str(_SANDBOX))

from src.server import search_files, list_symbols, read_file_range, run_tests, ALLOWED_ROOT  # noqa: E402


class TestSearchFiles:
    def test_finds_hello_in_sample_py(self):
        result = search_files(query="hello", path=".", case_sensitive=False)

        assert result["status"] == "success"
        assert result["total"] > 0

        files_matched = {m["file"] for m in result["matches"]}
        assert any("sample.py" in f for f in files_matched), (
            f"Expected sample.py in results, got: {files_matched}"
        )

        hello_lines = [m for m in result["matches"] if "hello" in m["text"].lower()]
        assert hello_lines, "No lines containing 'hello' found"

    def test_case_insensitive_by_default(self):
        lower = search_files(query="hello")
        upper = search_files(query="HELLO")
        assert lower["total"] == upper["total"]

    def test_case_sensitive_no_match(self):
        result = search_files(query="HELLO", case_sensitive=True)
        assert result["status"] == "success"
        assert result["total"] == 0

    def test_path_outside_allowed_root_returns_error(self):
        result = search_files(query="anything", path="../../etc")
        assert result["status"] == "error"
        assert "error" in result
        assert result["matches"] == []

    def test_nonexistent_subpath_returns_error(self):
        result = search_files(query="x", path="does_not_exist")
        assert result["status"] == "error"

    def test_no_matches_returns_empty_list(self):
        result = search_files(query="xyzzy_no_such_token_42")
        assert result["status"] == "success"
        assert result["total"] == 0
        assert result["matches"] == []

    def test_match_structure(self):
        result = search_files(query="hello")
        for match in result["matches"]:
            assert "file" in match
            assert "line" in match
            assert "text" in match
            assert isinstance(match["line"], int)
            assert match["line"] >= 1


class TestListSymbols:
    def test_finds_function_and_class_in_sample_py(self):
        result = list_symbols(file_path="sample.py")

        assert result["status"] == "success"
        assert result["file"] == "sample.py"

        by_name = {s["name"]: s for s in result["symbols"]}
        assert "hello" in by_name
        assert by_name["hello"]["kind"] == "function"
        assert by_name["hello"]["is_public"] is True

        assert "Greeter" in by_name
        assert by_name["Greeter"]["kind"] == "class"

        assert "Greeter.greet" in by_name
        assert by_name["Greeter.greet"]["kind"] == "method"

    def test_non_python_file_returns_error(self):
        result = list_symbols(file_path="sample.md")
        assert result["status"] == "error"
        assert "symbols" in result
        assert result["symbols"] == []

    def test_path_outside_allowed_root_returns_error(self):
        result = list_symbols(file_path="../../etc/passwd")
        assert result["status"] == "error"

    def test_is_public_flag(self):
        result = list_symbols(file_path="sample.py")
        assert result["status"] == "success"
        for sym in result["symbols"]:
            expected = not sym["name"].split(".")[-1].startswith("_")
            assert sym["is_public"] == expected


class TestReadFileRange:
    def test_reads_first_three_lines(self):
        result = read_file_range(file_path="sample.py", start=1, end=3)

        assert result["status"] == "success"
        assert result["start"] == 1
        assert result["end"] == 3
        # split on newline (not splitlines) to count blank trailing lines correctly
        lines = result["content"].split("\n")
        assert len(lines) == 3

    def test_default_start_is_one(self):
        result = read_file_range(file_path="sample.py")
        assert result["status"] == "success"
        assert result["start"] == 1

    def test_capped_at_500_lines(self):
        result = read_file_range(file_path="sample.py", start=1)
        assert result["status"] == "success"
        assert (result["end"] - result["start"] + 1) <= 500

    def test_start_beyond_eof_returns_error(self):
        result = read_file_range(file_path="sample.py", start=99999)
        assert result["status"] == "error"

    def test_path_outside_allowed_root_returns_error(self):
        result = read_file_range(file_path="../../etc/passwd")
        assert result["status"] == "error"

    def test_total_lines_is_accurate(self):
        import os
        full_path = ALLOWED_ROOT / "sample.py"
        expected = len(full_path.read_text().splitlines())
        result = read_file_range(file_path="sample.py", start=1)
        assert result["total_lines"] == expected


class TestRunTests:
    def test_runs_and_returns_exit_code(self):
        result = run_tests(test_path=".")
        assert result["status"] == "success"
        assert "exit_code" in result
        assert isinstance(result["exit_code"], int)

    def test_stdout_tail_is_string(self):
        result = run_tests(test_path=".")
        assert isinstance(result["stdout_tail"], str)
        assert isinstance(result["stderr_tail"], str)

    def test_duration_is_positive(self):
        result = run_tests(test_path=".")
        assert result["duration_sec"] > 0

    def test_path_outside_allowed_root_returns_error(self):
        result = run_tests(test_path="../../tmp")
        assert result["status"] == "error"
