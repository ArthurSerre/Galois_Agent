"""Exhaustive finite cross-check; no assertion of proof by sampling."""
import json
import math
from pathlib import Path
import sympy as s
from sympy.polys.numberfields import galois_group
from mathbranch.quartic import independent

x=s.Symbol('x')
rows=[]
histogram={}
skipped=0
for a in range(-3,4):
 for b in range(-3,4):
  for c in range(-3,4):
   cs=[1,0,a,b,c]
   f=s.Poly.from_list(cs,x,domain=s.QQ)
   if not f.is_irreducible:
    skipped+=1
    continue
   result=independent(cs)
   oracle=galois_group(f,by_name=True)[0].name
   rows.append({'coefficients':cs,'classifier':result['group'],'oracle':oracle,'agree':result['group']==oracle})
   histogram[oracle]=histogram.get(oracle,0)+1
anchors=[[1,1,1,1,1],[1,0,-10,0,1],[1,0,0,0,-2],[1,0,0,8,12],[1,0,0,-1,-1],[1,0,0,5,5]]
anchor_certificates=[independent(cs) for cs in anchors]
families=[]
for n in range(2,51):
 if s.integer_nthroot(n,2)[1]: continue
 expected='C4' if s.integer_nthroot(n-1,2)[1] else 'D4'
 result=independent([1,0,-2*n,0,n])
 families.append({'n':n,'predicted':expected,'actual':result['group'],'agree':expected==result['group']})
parameters=[2]
for _ in range(5):
 parameters.append(math.prod(parameters)**2+1)
recursive_checks={'parameters':parameters,'all_nonsquare':all(math.isqrt(n)**2!=n for n in parameters),
 'pairwise_coprime':all(math.gcd(a,b)==1 for i,a in enumerate(parameters) for b in parameters[i+1:]),
 'scope':'six exact parameter checks, not Galois computations at these large coefficients; general distinct-field claim uses the written proof'}
assert recursive_checks['all_nonsquare'] and recursive_checks['pairwise_coprime']
result={'producer':'deterministic host audit, not a live model run','box':'x^4+a*x^2+b*x+c; a,b,c=-3..3',
 'total_candidates':343,'reducible_skipped':skipped,'irreducible_checked':len(rows),'histogram':histogram,
 'mismatches':[r for r in rows if not r['agree']],'rows':rows,'anchor_certificates':anchor_certificates,
 'family_checks':families,'recursive_distinct_field_parameters':recursive_checks,'scope':'finite cross-check; both routes share SymPy arithmetic; no formal proof or novelty claim'}
Path('output/independent-audit.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
assert not result['mismatches'] and all(r['agree'] for r in families)
print(json.dumps({k:v for k,v in result.items() if k in ['total_candidates','reducible_skipped','irreducible_checked','histogram','mismatches']}))
print('parameter instances:',len(families))
