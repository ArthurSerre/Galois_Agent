"""Quartic experiments with a resolvent-based cross-check, not just group names."""
import sympy as s
from .kernel import analyze_poly, integer, rational_square


def independent(coefficients):
    """No galois_group call: resolvent, then factor over the discriminant field.

    Uses Conrad, Theorem 3.6 and Appendix A.1. Algorithmic cross-check,
    not an independent CAS or a formally verified theorem implementation.
    """
    x, y = s.symbols('x y')
    if not isinstance(coefficients, list) or len(coefficients) != 5 or coefficients[0] != 1:
        raise ValueError('five monic quartic integer coefficients required')
    cs = [integer(v, -10000, 10000) for v in coefficients]
    f = s.Poly.from_list(cs, x, domain=s.QQ)
    if not f.is_irreducible:
        return {'applicable':False, 'polynomial':str(f.as_expr()), 'factorization':str(s.factor(f.as_expr())),
                'group':None, 'reason':'irreducibility premise fails; no classification made'}
    _, a,b,c,d = cs
    delta = f.discriminant()
    r = s.Poly(y**3-b*y*y+(a*c-4*d)*y+4*b*d-a*a*d-c*c, y, domain=s.QQ)
    rf = s.factor_list(r)[1]
    degrees = sorted(int(g.degree()) for g,m in rf for _ in range(m))
    evidence = dict(applicable=True, polynomial=str(f.as_expr()), discriminant=str(delta),
                    resolvent=str(r.as_expr()), resolvent_degrees=degrees, oracle_called=False,
                    scope='Classical criteria using SymPy exact factorization; no galois_group call, not formal verification.')
    if degrees == [3]:
        group = 'A4' if rational_square(delta) else 'S4'
    elif degrees == [1,1,1]:
        group = 'V'
    elif degrees == [1,2] and not rational_square(delta):
        field = s.QQ.algebraic_field(s.sqrt(delta))
        extended = s.Poly(f.as_expr(),x,domain=field)
        scalar, factors = extended.factor_list()
        product = s.Poly(scalar,x,domain=field)
        for factor, multiplicity in factors:
            product *= factor**multiplicity
        if product != extended:
            raise ArithmeticError('extension factor product mismatch')
        ext_degrees = sorted(int(g.degree()) for g,m in factors for _ in range(m))
        if ext_degrees not in ([4],[2,2]):
            raise ArithmeticError('unexpected factor pattern in discriminant field')
        group = 'D4' if ext_degrees == [4] else 'C4'
        evidence.update(discriminant_field=str(field), extension_factor_degrees=ext_degrees,
                        extension_factors=[str(g.as_expr()) for g,m in factors], factor_product_verified=True)
    else:
        raise ArithmeticError('unexpected resolvent pattern')
    return {**evidence,'group':group}


def certificate(coefficients):
    x, y = s.symbols('x y')
    if len(coefficients) != 5 or coefficients[0] != 1:
        raise ValueError('monic quartic coefficients required')
    coefficients = [integer(v, -10000, 10000) for v in coefficients]
    f = s.Poly.from_list(coefficients, x, domain=s.QQ)
    evidence = analyze_poly(f)
    _, a, b, c, d = coefficients
    resolvent = s.Poly(y**3-b*y**2+(a*c-4*d)*y+4*b*d-a*a*d-c*c, y, domain=s.QQ)
    factors = s.factor_list(resolvent)[1]
    degrees = sorted(int(g.degree()) for g, m in factors for _ in range(m))
    possible = []
    if f.is_irreducible:
        if degrees == [3]:
            possible = ['A4'] if rational_square(f.discriminant()) else ['S4']
        elif degrees == [1, 1, 1]:
            possible = ['V']
        elif degrees == [1, 2]:
            possible = ['C4', 'D4']
    if possible and evidence['group'] not in possible:
        raise ArithmeticError('resolvent and library disagree')
    return {**evidence, 'resolvent': str(resolvent.as_expr()), 'resolvent_factorization': str(s.factor(resolvent.as_expr())),
            'resolvent_factor_degrees': degrees, 'resolvent_candidates': possible,
            'resolvent_discriminant_matches': bool(resolvent.discriminant() == f.discriminant()),
            'crosscheck_scope': 'Classical resolvent criterion; C4 versus D4 remains ambiguous here. V denotes V4. No formal proof checker.'}


def search(args):
    target = args['target']
    if target not in ('C4', 'V', 'D4', 'A4', 'S4'):
        raise ValueError('target must be C4,V,D4,A4,S4')
    ranges = []
    for key in ('a', 'b', 'c'):
        lo, hi = [integer(v, -20, 20) for v in args[key]]
        if lo > hi:
            raise ValueError('range order')
        ranges.append(range(lo, hi+1))
    budget = integer(args.get('budget', 500), 1, 2000)
    histogram, examined, irreducible = {}, 0, 0
    x = s.Symbol('x')
    for a in ranges[0]:
        for b in ranges[1]:
            for c in ranges[2]:
                if examined >= budget:
                    return dict(found=False, examined=examined, irreducible=irreducible, histogram=histogram, stop='budget_exhausted', scope='bounded search; nonexistence not proved')
                examined += 1
                f = s.Poly(x**4+a*x*x+b*x+c, x, domain=s.QQ)
                if not f.is_irreducible:
                    continue
                irreducible += 1
                # Necessary A4 filter greatly reduces expensive group calculations.
                if target == 'A4' and not rational_square(f.discriminant()):
                    continue
                result = certificate([1,0,a,b,c])
                group = result['group']
                histogram[group] = histogram.get(group, 0)+1
                if group == target:
                    return dict(found=True, examined=examined, irreducible=irreducible, histogram=histogram,
                                coefficients=[1,0,a,b,c], certificate=result, stop='target_found',
                                scope='one witness; histogram includes only candidates passing the target-specific prefilter')
    return dict(found=False, examined=examined, irreducible=irreducible, histogram=histogram, stop='range_exhausted', scope='this coefficient box only')
