import os,sys,subprocess,secrets,select
from pathlib import Path
import pytest
from omunta_legacy.codec import *
from omunta_legacy.client import *
from omunta_legacy.ledger import *
from omunta_legacy.network import Peer
from omunta_legacy.witness import Witness,init_identity
from omunta_legacy.demo import private_file

@pytest.mark.parametrize('stage',['before_stage','after_stage','after_wipe','after_release'])
def test_abrupt_exit_after_signing(tmp_path,stage):
    path=tmp_path/'crash'; identity=init_identity(path); token=secrets.token_hex(32); private_file(path/'rpc.token',token)
    env=os.environ.copy(); env['PYTHONPATH']=str(Path(__file__).resolve().parents[1]/'src')
    p=subprocess.Popen([sys.executable,str(Path(__file__).with_name('crash_worker.py')),str(path),stage],stdout=subprocess.PIPE,stderr=subprocess.PIPE,env=env)
    nodes=[]; recovered=None
    try:
        assert select.select([p.stdout],[],[],10)[0], 'startup timeout'
        d=decode(p.stdout.readline()); peer=Peer(f'http://127.0.0.1:{d["port"]}',token,d['public']); assert peer.public==identity
        for i in range(6):
            q=tmp_path/f'w{i}'; init_identity(q); nodes.append(Witness(q))
        peers=[peer]+nodes; wallets=[Ed25519PrivateKey.generate() for _ in range(7)]; g=build_genesis(peers,[pub(k) for k in wallets],start_unix=0); pin=H(g)
        for q in [path]+[w.path for w in nodes]: (q/'genesis.pin').write_text(pin)
        state=next(iter(Ledger(g,pin).unspent.values())); obj=state['id']; body=make_body(g,state,make_core(g,state,'mint'),peers); v=decision(body)
        a={}
        for w in nodes:
            r=w.prepare(g,pin,[],body,0,{},0); a[r['slot']]=r['sig']
        pc=qc('prepare',0,v,a); a={}
        for w in nodes:
            r=w.commit(g,pin,[],body,pc,0); a[r['slot']]=r['sig']
        cc=qc('commit',0,v,a)
        with pytest.raises(OSError): peer.seal(g,pin,[],body,cc,0)
        assert p.wait(timeout=5)==73
        recovered=Witness(path)
        if stage=='before_stage':
            assert recovered._row(obj)['sig'] is None
            with pytest.raises(Reject): recovered.seal(g,pin,[],body,cc,0)
        else:
            r=recovered.seal(g,pin,[],body,cc,0); assert verify(state['seals'][0],seal_msg(pin,obj,v),r['sig']); assert recovered.recover(g,pin,[],obj)['commit']==cc
        assert not recovered.keys
        with pytest.raises(Reject): recovered.enroll(H(g['base']),obj)
        # The six surviving processes can still finalize this transaction.
        rec=complete(g,[],body,cc,nodes); assert Ledger(g,pin,[rec]).total==INITIAL
    finally:
        if recovered: recovered.close()
        for w in nodes: w.close()
        if p.poll() is None: p.kill()
        p.communicate(timeout=5)
