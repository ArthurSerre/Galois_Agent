import pytest
import mathbranch.kernel as kernel
from mathbranch.quartic import independent

@pytest.mark.parametrize('cs,expected', [([1,0,0,0,-2],'D4'),([1,0,-4,0,2],'C4'),([1,0,-10,0,1],'V'),([1,0,0,8,12],'A4'),([1,0,0,-1,-1],'S4'),([1,0,0,5,5],'C4')])
def test_classifier_without_group_oracle(monkeypatch,cs,expected):
    def forbidden(*args,**kwargs):
        raise AssertionError('Galois oracle must not be called')
    monkeypatch.setattr(kernel,'galois_group',forbidden)
    r=independent(cs)
    assert r['group']==expected and r['oracle_called'] is False
    if expected in ('C4','D4'):
        assert r['factor_product_verified']

def test_reducible_parameter_is_not_assigned_group():
    assert independent([1,0,-8,0,4])['applicable'] is False
