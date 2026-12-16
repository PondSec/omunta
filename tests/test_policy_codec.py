import pytest,random,itertools
from omunta_legacy.codec import *
from omunta_legacy.policy import *
from omunta_legacy.network import Peer

def test_exact_money():
    assert (INITIAL,HALVING,ROUND_SECONDS)==(2_000_000_000,420420,300)
    assert cap()==1_681_679_994_534_540
    assert HALVING*ROUND_SECONDS==126126000
    assert reward(0)==reward(HALVING-1)==INITIAL
    assert reward(HALVING)==10*ATOMS
    assert reward(30*HALVING)==1 and reward(31*HALVING)==0
    assert sum(reward(k*HALVING)*HALVING for k in range(31))==cap()
@pytest.mark.parametrize('k',range(31))
def test_halving_boundary(k):
    for e in [k*HALVING,k*HALVING+1,(k+1)*HALVING-1]:
        a=allocation(e); assert len(a)==7 and sum(a)==reward(e)==INITIAL>>k and max(a)-min(a)<=1
@pytest.mark.parametrize('bad',[True,False,-1,1.0,'1',None,2**63])
def test_bad_epoch(bad):
    with pytest.raises(Reject): reward(bad)
@pytest.mark.parametrize('bad',[b'{"a":1,"a":2}',b'{"x":1.0}',b'NaN',b'Infinity',b'9223372036854775808',b'\xff',b'['*42+b'0'+b']'*42,b'x'*(MAX_WIRE+1),b'{"x":"\\u00e9"}'])
def test_bad_wire(bad):
    with pytest.raises(Reject): decode(bad)
def test_canonical():
    assert encode({'z':1,'a':[False,None]})==b'{"a":[false,null],"z":1}'
    assert H({'z':1,'a':2})==H({'a':2,'z':1})
    assert H(msg('a','b'))!=H(msg('b','a'))
def test_signature_domains():
    k=Ed25519PrivateKey.generate(); m=msg('vote','x'); s=sign(k,m)
    assert verify(pub(k),m,s) and not verify(pub(k),msg('seal','x'),s)
@pytest.mark.parametrize('url',['http://127.0.0.1:80@evil.example','https://127.0.0.1:80','http://0.0.0.0:80','http://127.0.0.1:0','http://127.0.0.1:99999'])
def test_loopback_only(url):
    with pytest.raises(Reject): Peer(url,'a')
def test_fuzz_codec():
    r=random.Random(826); n=0
    for _ in range(10000):
        b=r.randbytes(r.randrange(0,128))
        try: x=decode(b); assert decode(encode(x))==x
        except Reject: n+=1
    assert n>9900
