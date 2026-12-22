import pytest
from mathbranch.kernel import expression, run_tool


@pytest.mark.parametrize("text", ["__import__('os').system('whoami')", "x.__class__", "[x for x in []]", "2**100000", "sin(x)", "True", "1/0"])
def test_expression_rejects_executable_or_unbounded_input(text):
    with pytest.raises((ValueError, SyntaxError)):
        expression(text)


def test_cubic_group_and_frobenius():
    result = run_tool("polynomial", {"coefficients": [1, 0, 0, -2]})
    assert result["group"] == "S3" and result["order"] == 6
    assert result["independent_cubic_criterion"] == "S3"
    assert result["discriminant"] == "-108"
    assert result["cycle_evidence"][0]["status"].startswith("bad prime")
    assert result["cycle_evidence"][2]["cycle_type"] == [1, 2]


def test_irreducible_square_discriminant_cubic():
    result = run_tool("polynomial", {"coefficients": [1, 1, -2, -1]})
    assert result["group"] == "A3" and result["discriminant_square_in_Q"]


def test_parameter_counterexample_has_no_spurious_group():
    rows = run_tool("specialize", {"expression": "x**3-t", "values": [1, 2, 8]})["rows"]
    assert [r["irreducible"] for r in rows] == [False, True, False]
    assert rows[0]["group"] is None and rows[2]["group"] is None


def test_square_class_rank_detects_relations_and_squares():
    assert run_tool("square_classes", {"radicands": [2, 3, 6]})["extension_degree"] == 4
    assert run_tool("square_classes", {"radicands": [2, 3, 5]})["extension_degree"] == 8
    assert run_tool("square_classes", {"radicands": [1, 4, 9]})["group"] == "trivial"


def test_real_counterexample_and_finite_scope():
    bad = run_tool("finite_check", {"lhs": "n*n+n+41", "rhs": "0", "relation": "gt", "start": 0, "stop": 20})
    assert bad["passed"] and "not an infinite proof" in bad["scope"]
    bad = run_tool("finite_check", {"lhs": "n*n", "rhs": "2*n", "relation": "ge", "start": 0, "stop": 10})
    assert bad["counterexample"]["n"] == 1


def test_induction_checks_base_step_and_poles():
    assert run_tool("sum_induction", {"term": "n**3", "formula": "(n*(n+1)/2)**2", "start": 1})["verified"]
    assert not run_tool("sum_induction", {"term": "n**3", "formula": "(n*(n+1)/2)**2+1", "start": 1})["verified"]
    with pytest.raises(ValueError, match="pole"):
        run_tool("sum_induction", {"term": "1/(n-2)", "formula": "1/(n-2)", "start": 1})
    with pytest.raises(ValueError, match="pole"):
        run_tool("sum_induction", {"term": "(n-2)/(n-2)", "formula": "n", "start": 1})


def test_exact_matrix_solution_is_not_unique():
    result = run_tool("matrix", {"rows": [[1, 2, 3], [2, 4, 6], [1, 1, 1]], "rhs": [1, 2, 0]})
    assert result["rank"] == 2 and result["determinant"] == "0"
    assert len(result["nullspace"]) == 1 and "tau0" in result["solution_set"]
