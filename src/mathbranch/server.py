"""Loopback-only workbench; one background investigation at a time."""
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import re
import threading
from urllib.parse import urlsplit

from .engine import run
from .journal import read
from .providers import APIPlanner, CodexPlanner


def serve(port, runs, backend="codex", model=None):
    root = Path(runs).resolve()
    root.mkdir(parents=True, exist_ok=True)
    web = Path(__file__).parent / "web"
    lock = threading.Lock()
    status = {"running": False, "run": None, "error": None}

    class Handler(BaseHTTPRequestHandler):
        def send(self, code, payload, mime="application/json; charset=utf-8"):
            data = json.dumps(payload, ensure_ascii=False).encode() if mime.startswith("application/json") else payload
            self.send_response(code)
            self.send_header("Content-Type", mime)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Content-Security-Policy", "default-src 'self'; script-src 'self'; style-src 'self'; connect-src 'self'; frame-ancestors 'none'")
            self.end_headers()
            self.wfile.write(data)

        def valid_host(self):
            return self.headers.get("Host") in {f"127.0.0.1:{port}", f"localhost:{port}"}

        def do_GET(self):
            if not self.valid_host():
                return self.send(403, {"error": "loopback host required"})
            path = urlsplit(self.path).path
            if path in ("/", "/app.js", "/style.css"):
                name = {"/": "index.html", "/app.js": "app.js", "/style.css": "style.css"}[path]
                mime = {"/": "text/html; charset=utf-8", "/app.js": "text/javascript; charset=utf-8", "/style.css": "text/css; charset=utf-8"}[path]
                return self.send(200, (web / name).read_bytes(), mime)
            if path == "/api/runs":
                items = []
                for folder in sorted(root.iterdir(), reverse=True):
                    if folder.is_dir() and (folder / "session.json").exists():
                        meta = json.loads((folder / "session.json").read_text(encoding="utf-8"))
                        items.append({"id": folder.name, "mode": meta["mode"], "problem": meta["problem"][:140]})
                return self.send(200, {"runs": items, "job": status})
            match = re.fullmatch(r"/api/run/([a-zA-Z0-9_-]+)", path)
            if match:
                folder = root / match[1]
                if not folder.is_dir() or not (folder / "session.json").exists():
                    return self.send(404, {"error": "unknown run"})
                try:
                    events = read(folder)
                except (json.JSONDecodeError, ValueError):
                    return self.send(409, {"error": "journal being written or failed integrity; retry"})
                outcome = json.loads((folder / "outcome.json").read_text(encoding="utf-8")) if (folder / "outcome.json").exists() else {"status": "running"}
                return self.send(200, {"session": json.loads((folder / "session.json").read_text(encoding="utf-8")), "events": events, "outcome": outcome})
            return self.send(404, {"error": "not found"})

        def do_POST(self):
            if not self.valid_host():
                return self.send(403, {"error": "loopback host required"})
            if self.path != "/api/run":
                return self.send(404, {"error": "not found"})
            if self.headers.get("Origin") not in (None, f"http://127.0.0.1:{port}", f"http://localhost:{port}") or self.headers.get("Content-Type", "").split(";")[0] != "application/json":
                return self.send(403, {"error": "same-origin JSON required"})
            try:
                size = int(self.headers.get("Content-Length", "0"))
                if not 0 < size <= 30000:
                    raise ValueError("body too large or empty")
                body = json.loads(self.rfile.read(size))
                problem, steps = body["problem"], body.get("steps", 10)
                if not isinstance(problem, str) or not problem.strip() or len(problem) > 12000 or type(steps) is not int or not 1 <= steps <= 30:
                    raise ValueError("problem required; steps must be 1..30")
                if not lock.acquire(blocking=False):
                    return self.send(409, {"error": "已有研究正在运行"})
            except (ValueError, KeyError, TypeError) as exc:
                return self.send(400, {"error": str(exc)})
            name = "local-" + datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
            status.update(running=True, run=name, error=None)

            def task():
                try:
                    planner = (CodexPlanner if backend == "codex" else APIPlanner)(model)
                    folder = run(problem, planner, root / name, steps)
                    outcome = json.loads((folder / "outcome.json").read_text(encoding="utf-8"))
                    if outcome["status"] == "planner_failed":
                        status["error"] = "模型调用失败；请查看日志中的 planner_error"
                except Exception as exc:
                    status["error"] = str(exc)
                finally:
                    status["running"] = False
                    lock.release()

            threading.Thread(target=task, daemon=True).start()
            self.send(202, {"run": name})

        def log_message(self, *args):
            pass

    print(f"MathBranch: http://127.0.0.1:{port} | backend={backend}", flush=True)
    ThreadingHTTPServer(("127.0.0.1", port), Handler).serve_forever()
