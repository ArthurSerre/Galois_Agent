"""Deterministic host audit, explicitly separate from live model research."""
import json
from pathlib import Path
from mathbranch.kernel import run_tool

cases = {'C4':[1,1,1,1,1], 'V':[1,0,-10,0,1], 'D4':[1,0,0,0,-2], 'A4':[1,0,0,8,12], 'S4':[1,0,0,-1,-1]}
certificates = {name:run_tool('quartic_certificate', {'coefficients':cs}) for name,cs in cases.items()}
assert all(c['irreducible'] and c['group']==name and c['resolvent_discriminant_matches'] for name,c in certificates.items())
result = {'producer':'deterministic host audit; not a model run', 'certificates':certificates,
          'A4_decomposition_identity':run_tool('identity', {'lhs':'x**4+8*x+12','rhs':'(x*x-2)**2+4*(x+1)**2+4'}),
          'prime_D4_samples':run_tool('specialize', {'expression':'x**4-t','values':[2,3,5,7,11,13,17,19]}),
          'limitation':'Specific polynomial certificates and finite samples; general proofs remain human-reviewed.'}
assert result['A4_decomposition_identity']['equal']
assert all(row['group']=='D4' for row in result['prime_D4_samples']['rows'])
path=Path('output/final-audit.json')
path.parent.mkdir(parents=True,exist_ok=True)
path.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
print('Five group witnesses and 8 prime specializations checked:',path)
