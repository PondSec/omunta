import sys,time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
import pytest
from omunta_legacy.codec import *
from omunta_legacy.witness import Witness,init_identity
from omunta_legacy.client import build_genesis,make_core,make_body,finalize
from omunta_legacy.ledger import Ledger
from omunta_legacy.policy import ATOMS

class Lab:
    def __init__(self,tmp):
        self.tmp=tmp; self.now=1_000_000; self.nodes=[]
        self.wallets=[Ed25519PrivateKey.generate() for _ in range(7)]
        for i in range(7): self.add()
        self.g=build_genesis(self.nodes,[pub(k) for k in self.wallets],start_unix=self.now)
        self.pin=H(self.g)
        for w in self.nodes: (w.path/'genesis.pin').write_text(self.pin)
        self.records=[]
    def add(self):
        p=self.tmp/f'w{len(self.nodes)}'; init_identity(p); w=Witness(p,clock=lambda:self.now); self.nodes.append(w)
        if hasattr(self,'pin'): (p/'genesis.pin').write_text(self.pin)
        return w
    def ledger(self): return Ledger(self.g,self.pin,self.records)
    def mint(self,peers=None,max_epoch=0):
        peers=self.nodes[:7] if peers is None else peers
        s=next(x for x in self.ledger().unspent.values() if x['kind']=='mint')
        b=make_body(self.g,s,make_core(self.g,s,'mint'),peers)
        self.records.append(finalize(self.g,self.records,b,peers,max_epoch=max_epoch)); return b
    def coin(self,slot=0): return next(x for x in self.ledger().unspent.values() if x['kind']=='coin' and x['owner']==pub(self.wallets[slot]))
    def spend(self,s,slot=1,peers=None,owner=None):
        peers=self.nodes[:7] if peers is None else peers
        return make_body(self.g,s,make_core(self.g,s,'spend',[{'owner':pub(self.wallets[slot]),'units':s['units']}]),peers,owner or self.wallets[0])
    def close(self):
        for w in self.nodes:
            try: w.close()
            except Exception: pass
@pytest.fixture
def lab(tmp_path):
    l=Lab(tmp_path)
    try: yield l
    finally: l.close()


@pytest.fixture(scope="module")
def create_ticket_plot():
    """Isolate chiapos, which changes both RLIMIT_NOFILE limits on Linux."""
    import subprocess

    def create(directory, plot_id):
        if sys.platform == "linux":
            import resource
            limits = resource.getrlimit(resource.RLIMIT_NOFILE)
        subprocess.run([sys.executable, "-c", """
import sys
import chiapos
d, plot_id = sys.argv[1:]
chiapos.DiskPlotter().create_plot_disk(
    d, d, d, "a.plot", 18, bytes(48), bytes.fromhex(plot_id), 200, 32, 2000, 2, False)
""", directory, plot_id.hex()], check=True)
        if sys.platform == "linux":
            assert resource.getrlimit(resource.RLIMIT_NOFILE) == limits

    return create
