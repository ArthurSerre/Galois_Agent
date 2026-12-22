"""Isolate expensive symbolic work in a killable process."""
import json
import sys
from .kernel import run_tool

if __name__ == "__main__":
    try:
        request = json.load(sys.stdin)
        result = {"ok": True, "data": run_tool(request["tool"], request["arguments"])}
    except Exception as exc:
        result = {"ok": False, "error": f"{type(exc).__name__}: {exc}"}
    print(json.dumps(result, ensure_ascii=False))
