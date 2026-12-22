from http.server import BaseHTTPRequestHandler, HTTPServer
import json
import threading
import pytest

from mathbranch.providers import APIPlanner


@pytest.mark.parametrize("output_format", ["json_schema", "json_object"])
def test_structured_api_transport_with_local_service(tmp_path, monkeypatch, output_format):
    observed = []
    answer = {"branch": "a", "parent": "root", "title": "本地协议测试", "summary": "test", "tool": "finish", "arguments_json": "{}", "claim": "draft", "evidence": [], "next_step": "stop"}

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            observed.append((self.path, json.loads(self.rfile.read(int(self.headers["Content-Length"])))))
            data = json.dumps({"model": "local-test-fixture", "choices": [{"message": {"content": json.dumps(answer)}}], "usage": {"prompt_tokens": 12, "completion_tokens": 4}}).encode()
            self.send_response(200)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
        def log_message(self, *args):
            pass

    server = HTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    monkeypatch.setenv("OPENAI_API_KEY", "local-test-placeholder")
    monkeypatch.setenv("MATHBRANCH_API_BASE", f"http://127.0.0.1:{server.server_port}/v1")
    monkeypatch.setenv("NO_PROXY", "127.0.0.1")
    monkeypatch.setenv("MATHBRANCH_API_FORMAT", output_format)
    try:
        response = APIPlanner("local-test-fixture").propose({"problem": "test"}, tmp_path / "call")
        assert response == answer
        assert observed[0][0] == "/v1/chat/completions"
        assert observed[0][1]["response_format"]["type"] == output_format
        if output_format == "json_schema":
            assert observed[0][1]["response_format"]["json_schema"]["strict"] is True
        else:
            instructions = observed[0][1]["messages"][0]["content"]
            assert "JSON" in instructions and "arguments_json" in instructions and "Example JSON output" in instructions
        meta = json.loads((tmp_path / "call" / "metadata.json").read_text(encoding="utf-8"))
        assert meta["accepted"] and meta["effective_model"] == "local-test-fixture"
        assert "local-test-placeholder" not in (tmp_path / "call" / "request.json").read_text(encoding="utf-8")
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=3)


def test_deepseek_default_format_and_manual_override(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "local-test-placeholder")
    monkeypatch.setenv("MATHBRANCH_API_BASE", "https://api.deepseek.com")
    monkeypatch.setenv("MATHBRANCH_API_FORMAT", "auto")
    monkeypatch.delenv("MATHBRANCH_DEEPSEEK_THINKING", raising=False)
    planner = APIPlanner("deepseek-flash")
    assert planner.url == "https://api.deepseek.com/chat/completions"
    assert planner.output_format == "json_object" and planner.thinking == "disabled"
    monkeypatch.setenv("MATHBRANCH_API_FORMAT", "json_schema")
    assert APIPlanner("deepseek-flash").output_format == "json_schema"


def test_invalid_format_is_rejected_before_network_request(monkeypatch):
    monkeypatch.setenv("MATHBRANCH_API_FORMAT", "unsupported")
    with pytest.raises(ValueError, match="MATHBRANCH_API_FORMAT"):
        APIPlanner("test")
