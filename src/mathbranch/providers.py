"""Planning transports; output is a public action proposal, never private reasoning."""
from __future__ import annotations

import json
import os
from pathlib import Path
import shutil
import subprocess
import time
import urllib.request
import urllib.error
from urllib.parse import urlsplit

SCHEMA = {
    "type": "object", "additionalProperties": False,
    "properties": {
        "branch": {"type": "string"}, "parent": {"type": "string"}, "title": {"type": "string"},
        "summary": {"type": "string"}, "tool": {"type": "string"}, "arguments_json": {"type": "string"},
        "claim": {"type": "string"}, "evidence": {"type": "array", "items": {"type": "integer"}},
        "next_step": {"type": "string"},
    },
    "required": ["branch", "parent", "title", "summary", "tool", "arguments_json", "claim", "evidence", "next_step"],
}

GUIDANCE = """You plan a mathematics investigation. Return ONLY one structured public action.
All text intended for students must be in Chinese; expressions use Python arithmetic (** for powers).
Use ONLY supplied observations. Do not call any built-in tools, commands, browsing or file access.
The host executes one tool and sends the actual result back to you. Do not invent results.
summary: concise public justification and test objective (<=100 Chinese characters), NOT private chain of thought.
branch: stable short ASCII identifier; parent: existing branch or 'root' when creating a branch.
The branch id 'root' is RESERVED and cannot be used for any action, including finish.
For a final synthesis use a new branch 'conclusion' with parent 'root'. Existing branches keep their original parent.
Choose branches adaptively, revise after counterexamples, and cite earlier evidence event numbers.
Keep claims scoped: finite tests are not infinite proofs; natural-language proofs remain drafts.
tool='finish' with arguments_json='{}' ends the investigation; claim must summarize achievements,
unresolved questions and any short, checkable mathematical proof, without claiming general unsolved problems solved.
Use at least 7 meaningful tool steps before finishing unless the budget is smaller or the question is simple.
Aim to test a tempting overgeneralization, use its actual counterexample to repair the domain,
then explore a substantially different route if useful. You can stop with an honest partial result.
No generated code is executed. Available tools are the catalog below.
"""


def child_environment():
    env = os.environ.copy()
    env["PYTHONIOENCODING"] = "utf-8"
    if os.name == "nt" and not any(env.get(k) for k in ("HTTPS_PROXY", "HTTP_PROXY", "ALL_PROXY")):
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Internet Settings") as key:
                enabled = winreg.QueryValueEx(key, "ProxyEnable")[0]
                proxy = winreg.QueryValueEx(key, "ProxyServer")[0] if enabled else ""
            if "=" in proxy:
                pairs = dict(p.split("=", 1) for p in proxy.split(";") if "=" in p)
                proxy = pairs.get("https", pairs.get("http", ""))
            if proxy:
                env["HTTPS_PROXY"] = env["HTTP_PROXY"] = proxy if "://" in proxy else "http://" + proxy
        except OSError:
            pass
    return env


def terminate(process):
    if os.name == "nt":
        subprocess.run(["taskkill", "/PID", str(process.pid), "/T", "/F"], capture_output=True)
    else:
        process.kill()


def save(path, data):
    Path(path).write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


class CodexPlanner:
    mode = "live-codex"

    def __init__(self, model=None, timeout=180):
        self.model, self.timeout = model, timeout
        self.executable = shutil.which("codex")
        if not self.executable:
            raise RuntimeError("codex CLI is required; install/login first or use --backend api")

    def propose(self, context, directory):
        directory = Path(directory).resolve()
        directory.mkdir(parents=True)
        save(directory / "request.json", {"instructions": GUIDANCE, "context": context})
        save(directory / "schema.json", SCHEMA)
        answer = directory / "answer.json"
        workspace = directory / "empty-workspace"
        workspace.mkdir()
        command = [self.executable, "exec", "--json", "--sandbox", "read-only", "--ignore-user-config", "--ignore-rules", "--ephemeral", "--skip-git-repo-check",
                   "--color", "never", "-C", str(workspace), "--output-schema", str(directory / "schema.json"), "-o", str(answer)]
        if self.model:
            command += ["--model", self.model]
        command += ["-"]
        started = time.monotonic()
        meta = {"mode": self.mode, "requested_model": self.model, "provider_requests": "unknown", "cost": "unknown", "accepted": False}
        try:
            process = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                       encoding="utf-8", errors="replace", env=child_environment())
            try:
                stdout, _stderr = process.communicate(GUIDANCE + "\n" + json.dumps(context, ensure_ascii=False), timeout=self.timeout)
            except subprocess.TimeoutExpired:
                terminate(process)
                process.communicate()
                raise RuntimeError("planner timeout")
            # Persist only public lifecycle/usage. Internal reasoning items are discarded.
            events, forbidden = [], []
            for line in stdout.splitlines():
                if not line.strip():
                    continue
                event = json.loads(line)
                if event.get("type") in ("turn.completed", "turn.failed", "error", "turn.started", "thread.started"):
                    events.append({k: event[k] for k in ("type", "usage") if k in event})
                item = event.get("item", {})
                if item and item.get("type") not in ("reasoning", "agent_message", "error"):
                    forbidden.append(item.get("type"))
            save(directory / "lifecycle.json", events)
            meta.update(exit_code=process.returncode, usage=next((e["usage"] for e in reversed(events) if "usage" in e), None))
            if process.returncode or not answer.exists() or forbidden:
                if answer.exists():
                    answer.unlink()
                raise RuntimeError(f"planner failed (exit={process.returncode}, forbidden_actions={forbidden}); no simulated fallback")
            data = json.loads(answer.read_text(encoding="utf-8"))
            meta["accepted"] = True
            return data
        except Exception as exc:
            meta["error"] = str(exc)
            raise
        finally:
            meta["elapsed_seconds"] = round(time.monotonic() - started, 3)
            save(directory / "metadata.json", meta)


class APIPlanner:
    mode = "live-api"

    def __init__(self, model=None, timeout=180):
        self.model = model or os.environ.get("MATHBRANCH_MODEL")
        self.key = os.environ.get("OPENAI_API_KEY")
        self.url = os.environ.get("MATHBRANCH_API_BASE", "https://api.openai.com/v1").rstrip("/") + "/chat/completions"
        self.deepseek = urlsplit(self.url).hostname == "api.deepseek.com"
        output_format = os.environ.get("MATHBRANCH_API_FORMAT", "auto")
        self.output_format = ("json_object" if self.deepseek else "json_schema") if output_format == "auto" else output_format
        if self.output_format not in ("json_schema", "json_object"):
            raise ValueError("MATHBRANCH_API_FORMAT must be auto, json_schema or json_object")
        self.thinking = os.environ.get("MATHBRANCH_DEEPSEEK_THINKING", "disabled")
        if self.deepseek and self.thinking not in ("enabled", "disabled"):
            raise ValueError("MATHBRANCH_DEEPSEEK_THINKING must be enabled or disabled")
        self.timeout = timeout
        if not self.model or not self.key:
            raise ValueError("API mode requires OPENAI_API_KEY and --model (or MATHBRANCH_MODEL)")

    def propose(self, context, directory):
        directory = Path(directory)
        directory.mkdir(parents=True)
        instructions = GUIDANCE
        response_format = {"type": "json_schema", "json_schema": {"name": "math_action", "strict": True, "schema": SCHEMA}}
        if self.output_format == "json_object":
            example = {"branch": "algebra", "parent": "root", "title": "检验一个恒等式", "summary": "用符号工具检查两边是否相等。",
                       "tool": "identity", "arguments_json": '{"lhs":"(x+1)**2","rhs":"x*x+2*x+1"}',
                       "claim": "待核验的恒等式", "evidence": [], "next_step": "根据工具返回决定下一步。"}
            instructions += ("\nReturn a single JSON object, no markdown fences. Match this JSON Schema exactly:\n"
                             + json.dumps(SCHEMA, ensure_ascii=False)
                             + "\nExample JSON output (format only; choose your own action based on the actual question):\n"
                             + json.dumps(example, ensure_ascii=False))
            response_format = {"type": "json_object"}
        save(directory / "request.json", {"instructions": instructions, "context": context})
        body = {"model": self.model, "messages": [{"role": "system", "content": instructions}, {"role": "user", "content": json.dumps(context, ensure_ascii=False)}],
                "response_format": response_format}
        if self.deepseek:
            body.update(thinking={"type": self.thinking}, max_tokens=16384 if self.thinking == "enabled" else 8192)
        req = urllib.request.Request(self.url, data=json.dumps(body).encode(), headers={"Authorization": "Bearer " + self.key, "Content-Type": "application/json"})
        started = time.monotonic()
        meta = {"mode": self.mode, "accepted": False, "provider_requests": 1, "cost": "unknown", "requested_model": self.model,
                "output_format": self.output_format}
        if self.deepseek:
            meta["thinking"] = self.thinking
        try:
            with urllib.request.build_opener(urllib.request.ProxyHandler({k.lower().replace('_proxy', ''): v for k, v in child_environment().items() if k in ("HTTP_PROXY", "HTTPS_PROXY")})).open(req, timeout=self.timeout) as res:
                payload = json.load(res)
            choice = payload["choices"][0]
            if choice.get("finish_reason") == "length":
                raise ValueError("API output truncated at token limit")
            if not choice["message"].get("content"):
                raise ValueError("API returned empty JSON content")
            action = json.loads(choice["message"]["content"])
            save(directory / "answer.json", action)
            meta.update(accepted=True, usage=payload.get("usage"), effective_model=payload.get("model"))
            return action
        except urllib.error.HTTPError as exc:
            meta.update(error="HTTPError", http_status=exc.code)
            hint = {400: "check model name and API output format", 401: "invalid or missing API key", 402: "insufficient API balance",
                    403: "API access denied", 429: "API rate limit reached"}.get(exc.code, "provider HTTP error")
            raise RuntimeError(f"API planner failed: HTTP {exc.code} ({hint}); no simulated fallback") from None
        except Exception as exc:
            meta["error"] = type(exc).__name__
            raise RuntimeError(f"API planner failed: {type(exc).__name__}; no simulated fallback") from None
        finally:
            meta["elapsed_seconds"] = round(time.monotonic() - started, 3)
            save(directory / "metadata.json", meta)
