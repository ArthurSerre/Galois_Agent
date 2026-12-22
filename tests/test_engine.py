import json
import pytest
from mathbranch.engine import execute, run, validate, verify
from mathbranch.journal import read, verify_files
from mathbranch.providers import save


def action(tool="identity", arguments=None):
    return dict(branch="algebra", parent="root", title="test", summary="test", tool=tool,
                arguments_json=json.dumps(arguments or {"lhs": "(x+1)**2", "rhs": "x*x+2*x+1"}),
                claim="pending", evidence=[], next_step="check")


class TestPlanner:
    __test__ = False
    mode = "test-fixture-not-live"

    def __init__(self):
        self.calls = 0

    def propose(self, context, directory):
        self.calls += 1
        directory.mkdir(parents=True)
        result = action() if self.calls == 1 else action("finish", {})
        if self.calls == 2:
            result["evidence"] = [1]
        save(directory / "answer.json", result)
        return result


def test_worker_json_protocol_catches_sympy_boolean_regression():
    result = execute("polynomial", {"coefficients": [1, 0, 0, -2]})
    assert result["ok"] and result["data"]["discriminant_square_in_Q"] is False
    assert execute("does_not_exist", {})["ok"] is False


def test_timeout_is_an_explicit_failure():
    assert execute("identity", {"lhs": "x", "rhs": "x"}, timeout=0.001)["error"] == "tool timeout"


def test_no_reparenting_or_future_evidence():
    a = action()
    a["evidence"] = [1]
    with pytest.raises(ValueError, match="evidence"):
        validate(a, {"root": ""}, 0)
    a["evidence"] = []
    with pytest.raises(ValueError, match="reparented"):
        validate(a, {"root": "", "algebra": "other"}, 0)


def test_run_replay_and_tamper_detection(tmp_path):
    root = run("test question", TestPlanner(), tmp_path / "case", max_steps=3)
    assert [r["review"] for r in read(root)] == ["rational_identity", "proof_draft"]
    assert verify(root)["tools_recomputed"] == 1
    (root / "proposals" / "001" / "answer.json").write_text("{}", encoding="utf-8")
    with pytest.raises(ValueError, match="integrity"):
        verify_files(root)


def test_backend_failure_has_no_fake_success(tmp_path):
    class Broken:
        mode = "test-fixture-not-live"
        def propose(self, context, directory):
            raise RuntimeError("offline")
    root = run("test", Broken(), tmp_path / "failure", max_steps=2)
    assert read(root)[0]["kind"] == "planner_error"
    assert json.loads((root / "outcome.json").read_text())["status"] == "planner_failed"
    assert verify(root)["tools_recomputed"] == 0
