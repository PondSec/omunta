import pytest
from omunta_legacy.labctl import atoms,init,read,save,wallet,get_peers
from omunta_legacy.codec import Reject,pub

def test_exact_amount():
    assert atoms('0.00000001')==1 and atoms('20')==2_000_000_000 and atoms('1.23456789')==123456789
@pytest.mark.parametrize('bad',['0','1.000000001','1e2','-1','1,2','1.',' 2','NaN'])
def test_bad_amount(bad):
    with pytest.raises(Reject): atoms(bad)
def test_lab_init(tmp_path):
    p=tmp_path/'lab'; x=init(p,17400); assert x['witnesses']==7 and x['relays']==3
    assert len({pub(wallet(p,i)) for i in range(7)})==7
    assert len({x.public for x in get_peers(p)[:7]})==7
    assert (p/'wallet0.key').stat().st_mode&0o077==0
    assert not (p/'proof.json').exists()
    with pytest.raises(FileExistsError): init(p,17400)
    save(p/'atomic-test.json',{'a':1}); save(p/'atomic-test.json',{'a':2}); assert read(p/'atomic-test.json')=={'a':2}
