"""Small, bounded mathematical tools. No eval, exec, shell, or generated code."""
from __future__ import annotations

import ast
import math
import warnings
from fractions import Fraction

import sympy as s
from sympy.polys.numberfields import galois_group
from sympy.utilities.exceptions import SymPyDeprecationWarning

warnings.filterwarnings("ignore", category=SymPyDeprecationWarning)

CATALOG = {
    "quartic_independent": "{coefficients:[1,a,b,c,d]}. Classify irreducible quartics WITHOUT calling galois_group: QQ resolvent and discriminant, then exact factorization over Q(sqrt(discriminant)) to distinguish C4/D4. V means V4. Reducible inputs explicitly rejected as inapplicable.",
    "quartic_certificate": "{coefficients:[1,a,b,c,d]}. Quartic group, discriminant, cubic resolvent and its QQ factorization; independent criterion leaves C4/D4 ambiguous.",
    "quartic_search": "{target:'C4'|'V'|'D4'|'A4'|'S4', a:[min,max], b:[min,max], c:[min,max], budget:1..2000}. Search x**4+a*x**2+b*x+c in integer boxes within -20..20, stopping at first witness. A4 uses square discriminant prefilter. V means V4.",
    "polynomial": "{coefficients:[integers highest degree first], primes?:[small primes]}. Exact QQ factorization, discriminant, Galois group (irreducible degree 2..6), good-prime cycle evidence.",
    "specialize": "{expression:polynomial in x,t, values:[integers]}. Analyze <=25 specializations, degree <=6.",
    "identity": "{lhs:expression, rhs:expression}. Exact rational-function identity in x,n,t,a,b (no functions).",
    "finite_check": "{lhs:expression in n, rhs:expression in n, relation:'eq'|'ge'|'gt', start:integer, stop:integer}. Bounded integer experiment; returns first counterexample, never an infinite proof.",
    "sum_induction": "{term:expression in n, formula:expression in n, start:integer}. Check base case and F(n)-F(n-1)=term(n); rational expressions only, excludes poles on the integer domain.",
    "matrix": "{rows:[[rational strings]], rhs?:[rational strings]}. Exact rank, determinant, nullspace, optional linear system.",
    "square_classes": "{radicands:[positive integers]}. GF(2) prime-valuation rank, multiquadratic extension degree and group by the square-class theorem.",
}


def integer(value, low=-1000000, high=1000000):
    if type(value) is not int or not low <= value <= high:
        raise ValueError(f"integer required in [{low},{high}]")
    return value


def expression(text, denominators=None):
    """Parse an arithmetic AST directly into SymPy; never use sympify on text."""
    if not isinstance(text, str) or len(text) > 600:
        raise ValueError("expression must be a string of <=600 characters")
    tree = ast.parse(text, mode="eval")
    if sum(1 for _ in ast.walk(tree)) > 160:
        raise ValueError("expression too complex")
    names = {name: s.Symbol(name) for name in ("x", "n", "t", "a", "b")}

    def convert(node):
        if isinstance(node, ast.Constant) and type(node.value) is int:
            return s.Integer(integer(node.value))
        if isinstance(node, ast.Name) and node.id in names:
            return names[node.id]
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.USub, ast.UAdd)):
            v = convert(node.operand)
            return -v if isinstance(node.op, ast.USub) else v
        if isinstance(node, ast.BinOp):
            left, right = convert(node.left), convert(node.right)
            if isinstance(node.op, ast.Pow):
                if not right.is_Integer or abs(int(right)) > 12:
                    raise ValueError("exponent must be an integer between -12 and 12")
                if right < 0 and denominators is not None:
                    denominators.append(left)
                return left ** right
            if isinstance(node.op, ast.Add):
                return left + right
            if isinstance(node.op, ast.Sub):
                return left - right
            if isinstance(node.op, ast.Mult):
                return left * right
            if isinstance(node.op, ast.Div):
                if right == 0:
                    raise ValueError("division by zero")
                if denominators is not None:
                    denominators.append(right)
                return left / right
        raise ValueError("only integer arithmetic and x,n,t,a,b are supported")

    out = convert(tree.body)
    if out.has(s.zoo, s.nan, s.oo, -s.oo):
        raise ValueError("undefined expression")
    return out


def rational_square(q):
    q = s.Rational(q)
    return bool(q >= 0 and math.isqrt(int(q.p)) ** 2 == q.p and math.isqrt(int(q.q)) ** 2 == q.q)


def analyze_poly(poly, primes=None):
    x = s.Symbol("x")
    if poly.gens != (x,) or not 1 <= poly.degree() <= 6 or poly.domain != s.QQ:
        raise ValueError("QQ polynomial in x of degree 1..6 required")
    if any(abs(c.p) > 10**9 or c.q > 10**6 for c in poly.all_coeffs()):
        raise ValueError("coefficient budget exceeded")
    disc = poly.discriminant()
    out = {"polynomial": str(poly.as_expr()), "degree": poly.degree(), "irreducible": bool(poly.is_irreducible),
           "factorization": str(s.factor(poly.as_expr())), "discriminant": str(disc), "discriminant_square_in_Q": rational_square(disc),
           "group": None, "order": None, "cycle_evidence": [], "scope": "one polynomial over Q; splitting field, not necessarily Q(root)"}
    if poly.is_irreducible and poly.degree() >= 2:
        group, _ = galois_group(poly)
        named, _ = galois_group(poly, by_name=True)
        out.update(group=named.name, order=int(group.order()))
        if poly.degree() == 3:
            out["independent_cubic_criterion"] = "A3" if rational_square(disc) else "S3"
            if out["group"] != out["independent_cubic_criterion"]:
                raise ArithmeticError("cubic criterion disagrees with library")
    for prime in (primes if primes is not None else [2, 3, 5, 7, 11]):
        prime = integer(prime, 2, 101)
        if not s.isprime(prime):
            raise ValueError("prime modulus required")
        if any(c.q % prime == 0 for c in poly.all_coeffs()) or poly.LC().p % prime == 0 or disc.p % prime == 0:
            out["cycle_evidence"].append({"prime": prime, "status": "bad prime, skipped"})
            continue
        reduced = s.Poly(poly.as_expr(), x, modulus=prime)
        _, factors = s.factor_list(reduced)
        out["cycle_evidence"].append({"prime": prime, "status": "good prime", "cycle_type": sorted(int(f.degree()) for f, count in factors for _ in range(count))})
    return out


def run_tool(tool, args):
    if not isinstance(args, dict):
        raise ValueError("arguments must be an object")
    x, n, t = s.symbols("x n t")
    if tool == 'quartic_independent':
        from .quartic import independent
        return independent(args['coefficients'])
    if tool == 'quartic_certificate':
        from .quartic import certificate
        return certificate(args['coefficients'])
    if tool == 'quartic_search':
        from .quartic import search
        return search(args)
    if tool == "polynomial":
        cs = args["coefficients"]
        if not isinstance(cs, list) or not 2 <= len(cs) <= 7 or cs[0] == 0:
            raise ValueError("2..7 coefficients, nonzero leading coefficient required")
        poly = s.Poly.from_list([integer(v) for v in cs], x, domain=s.QQ)
        primes = args.get("primes", [2, 3, 5, 7, 11])
        if not isinstance(primes, list) or len(primes) > 12:
            raise ValueError("at most 12 prime moduli")
        return analyze_poly(poly, primes)
    if tool == "specialize":
        expr = expression(args["expression"])
        if not expr.free_symbols <= {x, t}:
            raise ValueError("only x,t allowed")
        values = args["values"]
        if not isinstance(values, list) or not 1 <= len(values) <= 25:
            raise ValueError("1..25 specialization values required")
        rows = []
        for v in values:
            v = integer(v, -1000, 1000)
            row = analyze_poly(s.Poly(expr.subs(t, v), x, domain=s.QQ), [])
            rows.append({"t": v, **row})
        return {"rows": rows, "scope": "finite specializations only; no theorem about all parameters"}
    if tool == "identity":
        lhs, rhs = expression(args["lhs"]), expression(args["rhs"])
        delta = s.cancel(lhs - rhs)
        return {"equal": delta == 0, "residual": str(delta), "scope": "rational-function identity wherever both input expressions are defined"}
    if tool == "finite_check":
        lhs, rhs = expression(args["lhs"]), expression(args["rhs"])
        if not (lhs.free_symbols | rhs.free_symbols) <= {n}:
            raise ValueError("only n allowed")
        start, stop = integer(args["start"], -10000, 10000), integer(args["stop"], -10000, 10000)
        if not start <= stop or stop - start > 2000:
            raise ValueError("invalid range or >2001 evaluations")
        rel = args["relation"]
        if rel not in ("eq", "ge", "gt"):
            raise ValueError("unknown relation")
        for k in range(start, stop + 1):
            a, b = lhs.subs(n, k), rhs.subs(n, k)
            if a.has(s.zoo, s.nan, s.oo, -s.oo) or b.has(s.zoo, s.nan, s.oo, -s.oo):
                raise ValueError(f"undefined value at n={k}")
            ok = {"eq": a == b, "ge": a >= b, "gt": a > b}[rel]
            if not bool(ok):
                return {"passed": False, "tested": k - start + 1, "counterexample": {"n": k, "lhs": str(a), "rhs": str(b)}, "scope": f"integers {start}..{stop}"}
        return {"passed": True, "tested": stop - start + 1, "scope": f"integers {start}..{stop} only; not an infinite proof"}
    if tool == "sum_induction":
        denominators = []
        term, formula = expression(args["term"], denominators), expression(args["formula"], denominators)
        if not (term.free_symbols | formula.free_symbols) <= {n}:
            raise ValueError("only n allowed")
        start = integer(args.get("start", 1), -100, 100)
        # Denominator roots are over-approximated in C, so undecidable roots reject.
        # Preserve original division domains, including holes canceled by SymPy.
        for denominator in denominators:
            roots = s.solveset(s.numer(s.cancel(denominator)), n, domain=s.S.Complexes)
            if roots is not s.EmptySet:
                if not isinstance(roots, s.FiniteSet) or any(r.is_integer is None or (r.is_integer and r >= start) for r in roots):
                    raise ValueError("a pole on the induction domain cannot be excluded")
        base = s.cancel(formula.subs(n, start) - term.subs(n, start))
        step = s.cancel(formula - formula.subs(n, n - 1) - term)
        return {"base_residual": str(base), "step_residual": str(step), "verified": base == 0 and step == 0,
                "scope": f"sum term(k), k={start}..n, for every integer n>={start}; algebraic induction certificate"}
    if tool == "matrix":
        rows = args["rows"]
        if not isinstance(rows, list) or not 1 <= len(rows) <= 10 or not all(isinstance(r, list) and 1 <= len(r) <= 10 for r in rows) or len({len(r) for r in rows}) != 1:
            raise ValueError("rectangular matrix up to 10x10 required")
        def rational(v):
            if not isinstance(v, (str, int)) or len(str(v)) > 40:
                raise ValueError("short rational required")
            f = Fraction(v)
            if abs(f.numerator) > 10**9 or f.denominator > 10**9:
                raise ValueError("rational budget exceeded")
            return s.Rational(f.numerator, f.denominator)
        matrix = s.Matrix([[rational(v) for v in row] for row in rows])
        out = {"rank": int(matrix.rank()), "determinant": str(matrix.det()) if matrix.rows == matrix.cols else None,
               "nullspace": [list(map(str, v)) for v in matrix.nullspace()], "scope": "exact rational linear algebra"}
        if "rhs" in args:
            if not isinstance(args["rhs"], list) or len(args["rhs"]) != matrix.rows:
                raise ValueError("rhs dimension mismatch")
            out["solution_set"] = str(s.linsolve((matrix, s.Matrix([rational(v) for v in args["rhs"]]))))
        return out
    if tool == "square_classes":
        values = args["radicands"]
        if not isinstance(values, list) or not 1 <= len(values) <= 20:
            raise ValueError("1..20 radicands required")
        factors = [s.factorint(integer(v, 1, 10**6)) for v in values]
        primes = sorted({int(p) for fs in factors for p in fs})
        vectors = [[int(fs.get(p, 0) % 2) for p in primes] for fs in factors]
        basis = {}
        for vector in vectors:
            mask = sum(v << i for i, v in enumerate(vector))
            while mask:
                pivot = mask.bit_length() - 1
                if pivot not in basis:
                    basis[pivot] = mask
                    break
                mask ^= basis[pivot]
        rank = len(basis)
        return {"radicands": values, "primes": primes, "valuation_vectors_mod_2": vectors, "rank_F2": rank,
                "extension_degree": 2 ** rank, "group": f"(C2)^{rank}" if rank else "trivial",
                "scope": "Q(sqrt(d1),...,sqrt(dm))/Q for these positive rational radicands, using the multiquadratic square-class theorem; no all-r certificate"}
    raise ValueError(f"unsupported tool: {tool}")
