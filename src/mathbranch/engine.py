"""One planner, a branch graph, a bounded symbolic kernel, and a public journal."""
from __future__ import annotations

from datetime import datetime, timezone
import json
from pathlib import Path
import re
import subprocess
import sys
import time

from . import __version__
from .journal import append, digest, read, seal, verify_files
from .kernel import CATALOG
from .providers import SCHEMA, save


def execute(tool, arguments, timeout=15):
    from .providers import child_environment, terminate
    process = subprocess.Popen([sys.executable, "-m", "mathbranch.worker"], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                               stderr=subprocess.PIPE, encoding="utf-8", errors="replace", env=child_environment())
    started = time.monotonic()
    try:
        out, _ = process.communicate(json.dumps({"tool": tool, "arguments": arguments}), timeout=timeout)
        if process.returncode:
            result = {"ok": False, "error": f"worker exit {process.returncode}"}
        elif len(out) > 100000:
            result = {"ok": False, "error": "tool output budget exceeded"}
        else:
            result = json.loads(out)
    except subprocess.TimeoutExpired:
        terminate(process)
        process.communicate()
        result = {"ok": False, "error": "tool timeout"}
    result["elapsed_seconds"] = round(time.monotonic() - started, 3)
    return result


def validate(action, branches, event_count):
    if not isinstance(action, dict) or set(action) != set(SCHEMA["required"]):
        raise ValueError("invalid action fields")
    for key in set(action) - {"evidence"}:
        if not isinstance(action[key], str) or len(action[key]) > (10000 if key == "claim" else 4000):
            raise ValueError(f"invalid action text: {key}")
    if not re.fullmatch(r"[a-zA-Z0-9_-]{1,40}", action["branch"]) or action["branch"] == "root":
        raise ValueError("invalid branch id")
    if action["branch"] in branches:
        if branches[action["branch"]] != action["parent"]:
            raise ValueError("existing branch cannot be reparented")
    elif action["parent"] not in branches or action["branch"] == action["parent"]:
        raise ValueError("new branch requires an existing parent")
    if action["tool"] not in {*CATALOG, "finish"}:
        raise ValueError("unsupported action tool")
    if not isinstance(action["evidence"], list) or any(type(v) is not int or not 1 <= v <= event_count for v in action["evidence"]):
        raise ValueError("evidence references must name existing event IDs")
    args = json.loads(action["arguments_json"])
    if not isinstance(args, dict):
        raise ValueError("arguments_json must encode an object")
    return args


def run(problem, planner, directory, max_steps=12, tool_timeout=15):
    if not problem.strip() or len(problem) > 12000 or not 1 <= max_steps <= 30:
        raise ValueError("nonempty problem <=12000 characters and step budget 1..30 required")
    root = Path(directory)
    root.mkdir(parents=True, exist_ok=False)
    source = Path(__file__).parent
    save(root / "session.json", {"problem": problem, "mode": planner.mode, "version": __version__, "started_utc": datetime.now(timezone.utc).isoformat(),
                                "max_steps": max_steps, "tool_timeout_seconds": tool_timeout,
                                "source_digest": digest({p.name: p.read_text(encoding="utf-8") for p in sorted(source.glob('*.py'))}),
                                "disclosure": "Public action summaries and tool observations; no private chain of thought. Natural-language proofs are drafts."})
    branches = {"root": ""}
    outcome = "budget_exhausted"
    try:
        for step in range(1, max_steps + 1):
            history = read(root)
            context = {"problem": problem, "tools": CATALOG, "branches": branches, "step": step, "remaining_steps": max_steps - step + 1,
                       "earlier_events": [{"id": r["id"], "title": r.get("action", {}).get("title"), "claim": r.get("action", {}).get("claim"), "review": r.get("review")} for r in history[:-4]],
                       "recent_events": history[-4:]}
            try:
                action = planner.propose(context, root / "proposals" / f"{step:03d}")
                args = validate(action, branches, len(history))
            except Exception as exc:
                append(root, {"kind": "planner_error", "step": step, "error": str(exc)})
                outcome = "planner_failed"
                break
            branches[action["branch"]] = action["parent"]
            if action["tool"] == "finish":
                result = {"ok": True, "data": {"scope": "model synthesis; mathematical proof text remains a human-review draft"}}
                review = "proof_draft"
            else:
                result = execute(action["tool"], args, timeout=tool_timeout)
                data = result.get("data", {})
                review = "tool_error" if not result["ok"] else "computed_evidence"
                if result["ok"] and action["tool"] == "finite_check":
                    review = "finite_support" if data["passed"] else "counterexample"
                if result["ok"] and action["tool"] == "sum_induction":
                    review = "induction_certificate" if data["verified"] else "certificate_rejected"
                if result["ok"] and action["tool"] == "identity":
                    review = "rational_identity" if data["equal"] else "identity_rejected"
            append(root, {"kind": "iteration", "step": step, "action": action, "arguments": args, "observation": result, "review": review})
            print(f"[{step:02d}/{max_steps}] {action['branch']} | {action['title']} | {review}", flush=True)
            if action["tool"] == "finish":
                outcome = "synthesized"
                break
    finally:
        save(root / "outcome.json", {"status": outcome, "events": len(read(root)), "branches": branches,
                                    "meaning": "synthesized means a final narrative was produced, not that the input problem is proved"})
        seal(root)
    return root


def verify(directory, recompute=True):
    count = verify_files(directory)
    records = read(directory)
    checked = 0
    for record in records:
        if record["kind"] != "iteration" or record["action"]["tool"] == "finish":
            continue
        if recompute:
            result = execute(record["action"]["tool"], record["arguments"], timeout=30)
            old = {k: v for k, v in record["observation"].items() if k != "elapsed_seconds"}
            new = {k: v for k, v in result.items() if k != "elapsed_seconds"}
            if old != new:
                raise ValueError(f"recomputation differs at event {record['id']}")
            checked += 1
    return {"files_verified": count, "events_verified": len(records), "tools_recomputed": checked,
            "limit": "Hashes detect accidental changes relative to this manifest, not authorship; same-kernel replay is not independent formal verification."}
