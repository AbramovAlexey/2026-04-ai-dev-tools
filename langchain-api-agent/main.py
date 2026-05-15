import sys

from app.agent import run_agent

_USAGE = "Usage: python main.py \"<query>\"\nExample: python main.py \"создай задачу 'купить молоко'\""


def main() -> int:
    if len(sys.argv) < 2 or not sys.argv[1].strip():
        print(_USAGE, file=sys.stderr)
        return 1

    response = run_agent(sys.argv[1].strip())
    print(response.to_text())
    return 0 if response.status == "success" else 1


if __name__ == "__main__":
    sys.exit(main())
