import pytest
from mathbranch.quartic import certificate, search

@pytest.mark.parametrize('cs,group,candidates', [([1,0,0,-1,-1],'S4',['S4']),([1,0,0,0,-2],'D4',['C4','D4']),([1,0,-10,0,1],'V',['V']),([1,0,-4,0,2],'C4',['C4','D4']),([1,0,0,8,12],'A4',['A4']),([1,1,1,1,1],'C4',['C4','D4'])])
def test_five_groups_and_resolvent(cs,group,candidates):
    result=certificate(cs)
    assert result['group']==group
    assert result['resolvent_candidates']==candidates
    assert result['resolvent_discriminant_matches']

def test_search_failure_is_not_nonexistence():
    r=search(dict(target='A4',a=[0,0],b=[-3,3],c=[-3,3],budget=49))
    assert not r['found'] and r['examined']==49
    r=search(dict(target='A4',a=[0,0],b=[-10,10],c=[-15,15],budget=651))
    assert r['found'] and r['certificate']['group']=='A4'
