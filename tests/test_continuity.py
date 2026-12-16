"""Positive tests AND negative model counterexamples for SSE reference backend."""
import os, shutil, sqlite3, subprocess, sys
from pathlib import Path
import pytest
from omunta_legacy.codec import H, pub, verify, Reject, encode
from omunta_legacy.continuity import provision, CONFIG, ANCHOR
from omunta_legacy.witness import Witness, init_identity
from omunta_legacy.client import build_genesis, make_core, make_body, finalize, complete, qc, fresh
from omunta_legacy.ledger import Ledger, decision, seal_msg, enroll_pop
from omunta_legacy.policy import INITIAL
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey


def new(tmp, name='node'):
    p=tmp/name; a=tmp/(name+'-anchor'); provision(p,a); return p,a


def backup(w,dest):
    db=sqlite3.connect(dest)
    try: w.db.backup(db)
    finally: db.close()


def restore_db(path,backup_path):
    for suffix in ('-wal','-shm'): (path/('state.sqlite3'+suffix)).unlink(missing_ok=True)
    shutil.copyfile(backup_path,path/'state.sqlite3')
    (path/'state.sqlite3').chmod(0o600)


def crash(path,tmp,method,args,stage,occurrence=1):
    payload=tmp/'crash-input.json'; payload.write_bytes(encode({'method':method,'args':args}))
    env=os.environ.copy(); env['PYTHONPATH']=str(Path(__file__).resolve().parents[1]/'src')
    p=subprocess.run([sys.executable,str(Path(__file__).with_name('durable_crash_worker.py')),str(path),str(payload),stage,str(occurrence)],env=env,capture_output=True,timeout=30)
    assert p.returncode==73, p.stderr.decode(errors='replace')


def test_restart_same_enrollment_and_capsule(tmp_path):
    p,a=new(tmp_path); scope,obj=H('scope'),H('object'); w=Witness(p)
    x=w.enroll(scope,obj); seq=w.anchor.load()['seq']; assert seq==1
    assert not (p/'identity.key').exists(); assert (a/'identity.key').exists()
    cap=w.db.execute('SELECT capsule FROM durable_keys').fetchone()[0]
    assert len(cap)==208 and verify(x['key'],enroll_pop(scope,obj,x['key']),x['pop'])
    old=w.keys[obj]; w.close(); assert old.wiped
    for _ in range(3):
        w=Witness(p); assert w.enroll(scope,obj)==x and w.anchor.load()['seq']==seq; w.close()


@pytest.mark.parametrize('point,committed',[('enroll_key_created',False),('anchor_pending',False),('anchor_db_committed',True),('anchor_finalized',True)])
def test_real_exit_during_enrollment(tmp_path,point,committed):
    p,a=new(tmp_path); scope,obj=H('scope'),H('object')
    crash(p,tmp_path,'enroll',[scope,obj],point)
    w=Witness(p)
    try:
        old=w.db.execute('SELECT pub FROM enrolled WHERE id=?',(obj,)).fetchone()
        assert bool(old)==committed
        assert len(list((a/'vault').glob('*.wrap')))==int(committed)
        x=w.enroll(scope,obj)
        if committed: assert x['key']==old[0]
        assert len(list((a/'vault').glob('*.wrap')))==1
        assert w.anchor.load()['pending'] is None
    finally: w.close()


@pytest.mark.parametrize('mode',['database','database_and_vault','tamper','missing_anchor','missing_config','missing_database','wrong_identity','insecure_anchor','anchor_corrupt'])
def test_fail_closed_after_storage_attack(tmp_path,mode):
    p,a=new(tmp_path); w=Witness(p); b=tmp_path/'backup.sqlite3'; backup(w,b)
    w.enroll(H('s'),H('o')); w.close()
    if mode.startswith('database'):
        restore_db(p,b)
        if mode=='database_and_vault':
            for k in (a/'vault').glob('*.wrap'): k.unlink()
    elif mode=='tamper':
        with sqlite3.connect(p/'state.sqlite3') as db: db.execute("UPDATE instances SET view=42")
    elif mode=='missing_anchor': (a/ANCHOR).unlink()
    elif mode=='missing_config': (p/CONFIG).unlink()
    elif mode=='missing_database': (p/'state.sqlite3').unlink()
    elif mode=='wrong_identity': (a/'identity.key').write_bytes(bytes(32))
    elif mode=='insecure_anchor': (a/ANCHOR).chmod(0o644)
    elif mode=='anchor_corrupt': (a/ANCHOR).write_bytes(b'{}')
    with pytest.raises((Reject,OSError,sqlite3.Error)): Witness(p)


def test_identical_current_db_backup_is_recoverable(tmp_path):
    p,a=new(tmp_path); w=Witness(p); x=w.enroll(H('s'),H('o')); b=tmp_path/'current.sqlite3'; backup(w,b); w.close(); restore_db(p,b)
    w=Witness(p); assert w.enroll(H('s'),H('o'))==x; w.close()


@pytest.mark.parametrize('mode',['missing','zeroed','wrong_key','short','symlink','permissions'])
def test_missing_or_corrupt_wrapping_key_never_regenerated(tmp_path,mode):
    p,a=new(tmp_path); w=Witness(p); x=w.enroll(H('s'),H('o')); w.close(); k=a/'vault'/(x['key']+'.wrap')
    if mode=='missing': k.unlink()
    elif mode=='zeroed': k.write_bytes(bytes(32))
    elif mode=='wrong_key': k.write_bytes(os.urandom(32))
    elif mode=='short': k.write_bytes(b'bad')
    elif mode=='permissions': k.chmod(0o644)
    elif mode=='symlink': k.unlink(); k.symlink_to(a/'identity.key')
    w=Witness(p)
    try:
        with pytest.raises((Reject,OSError)): w.enroll(H('s'),H('o'))
        assert w.db.execute('SELECT pub FROM enrolled').fetchone()==(x['key'],)
    finally: w.close()


def test_capsule_is_bound_to_object_scope_and_public(tmp_path):
    p,a=new(tmp_path); w=Witness(p); s,o=H('s'),H('o'); x=w.enroll(s,o); cap=w.db.execute('SELECT capsule FROM durable_keys').fetchone()[0]
    try:
        for sc,ob,ca in [(H('wrong'),o,cap),(s,H('wrong'),cap),(s,o,cap[:-2]+('00' if cap[-2:]!='00' else '11'))]:
            with pytest.raises(Reject): w.vault.load(sc,ob,x['key'],ca)
    finally: w.close()


def test_no_duplicate_signer_or_provision(tmp_path):
    p,a=new(tmp_path); w=Witness(p)
    try:
        with pytest.raises((OSError,Reject)): Witness(p)
        with pytest.raises((OSError,Reject)): provision(p,tmp_path/'another')
        clone=tmp_path/'clone'; shutil.copytree(p,clone); clone.chmod(0o700)
        with pytest.raises((OSError,Reject)): Witness(clone)
    finally: w.close()


def test_poisoned_after_interrupted_anchor_update(tmp_path):
    p,a=new(tmp_path); w=Witness(p)
    def fault(point):
        if point=='anchor_db_committed': raise RuntimeError('simulated I/O interruption')
    w.fault=fault
    with pytest.raises(RuntimeError): w.enroll(H('s'),H('o'))
    with pytest.raises(Reject,match='uncertain'): w.enroll(H('s'),H('o'))
    w.close(); w=Witness(p)
    try: assert w.enroll(H('s'),H('o'))['key']==w.db.execute('SELECT pub FROM enrolled').fetchone()[0]
    finally: w.close()


class Net:
    def __init__(self,tmp,durable=1):
        self.tmp=tmp; self.nodes=[]; self.durable=durable; self.wallets=[Ed25519PrivateKey.generate() for _ in range(7)]
        for i in range(7):
            if i<durable: p,a=new(tmp,f'w{i}')
            else: p=tmp/f'w{i}'; init_identity(p)
            self.nodes.append(Witness(p))
        self.g=build_genesis(self.nodes,[pub(k) for k in self.wallets],start_unix=0); self.pin=H(self.g)
        for w in self.nodes: (w.path/'genesis.pin').write_text(self.pin)
        self.records=[]
    def close(self):
        for w in self.nodes: w.close()
    def restart(self,i):
        p=self.nodes[i].path; self.nodes[i].close(); self.nodes[i]=Witness(p); return self.nodes[i]
    def mint_body(self):
        state=next(x for x in Ledger(self.g,self.pin,self.records).unspent.values() if x['kind']=='mint'); return state,make_body(self.g,state,make_core(self.g,state,'mint'),self.nodes)
    def mint(self):
        s,b=self.mint_body(); self.records.append(finalize(self.g,self.records,b,self.nodes)); return s,b
    def spend(self,slot):
        s=next(x for x in Ledger(self.g,self.pin,self.records).unspent.values() if x.get('owner')==pub(self.wallets[0]))
        b=make_body(self.g,s,make_core(self.g,s,'spend',[{'owner':pub(self.wallets[slot]),'units':s['units']}]),self.nodes,self.wallets[0]); return s,b
    def cc(self,b):
        a={}
        for w in self.nodes:
            r=w.prepare(self.g,self.pin,self.records,b,0,{},0); a[r['slot']]=r['sig']
        pc=qc('prepare',0,decision(b),a); a={}
        for w in self.nodes:
            r=w.commit(self.g,self.pin,self.records,b,pc,0); a[r['slot']]=r['sig']
        return qc('commit',0,decision(b),a)


@pytest.mark.parametrize('point,occurrence',[(x,1) for x in ['before_stage','anchor_pending','anchor_db_committed','anchor_finalized','after_stage','vault_after_overwrite','vault_after_unlink','after_wipe','after_release']]+[(x,2) for x in ['anchor_pending','anchor_db_committed','anchor_finalized']])
def test_real_exit_during_seal_and_anchor(tmp_path,point,occurrence):
    n=Net(tmp_path); w=n.nodes[0]; p=w.path; a=tmp_path/'w0-anchor'
    try:
        s,b=n.mint_body(); cc=n.cc(b); pubkey=s['seals'][0]; k=a/'vault'/(pubkey+'.wrap'); assert k.exists(); w.close()
        crash(p,tmp_path,'seal',[n.g,n.pin,n.records,b,cc,0],point,occurrence)
        w=n.restart(0); sig=w.seal(n.g,n.pin,n.records,b,cc,0); assert verify(pubkey,seal_msg(n.pin,s['id'],decision(b)),sig['sig'])
        assert w.seal(n.g,n.pin,n.records,b,cc,0)==sig and w._row(s['id'])['released'] and not k.exists()
        assert w.db.execute('SELECT capsule FROM durable_keys WHERE id=?',(s['id'],)).fetchone() is None
        w=n.restart(0); assert w.seal(n.g,n.pin,n.records,b,cc,0)==sig and w.recover(n.g,n.pin,n.records,s['id'])['commit']==cc
        with pytest.raises(Reject): w.enroll(H(n.g['base']),s['id'])
        r=complete(n.g,n.records,b,cc,n.nodes); assert Ledger(n.g,n.pin,[r]).total==INITIAL
    finally: n.close()


def test_all_seven_restart_and_continue_mint_and_pay(tmp_path):
    n=Net(tmp_path,durable=7)
    try:
        n.mint(); s,b=n.spend(1); old=list(n.records)
        keys=[w.enroll(n.pin,s['id'])['key'] for w in n.nodes]
        for i in range(7): n.restart(i)
        assert [w.enroll(n.pin,s['id'])['key'] for w in n.nodes]==keys
        assert fresh(n.g,n.records,s['id'],n.nodes)['state']=='QUORUM_RESPONDED'
        r=finalize(n.g,n.records,b,n.nodes[:5]); n.records.append(r)
        for i in range(7): n.restart(i)
        assert Ledger(n.g,n.pin,n.records).total==INITIAL
        assert fresh(n.g,old,s['id'],n.nodes[:5])['state']=='VERIFIED_PREFIX'
    finally: n.close()


def test_prepare_vote_and_view_survive_restart(tmp_path):
    n=Net(tmp_path)
    try:
        n.mint(); s,a=n.spend(1); _,b=n.spend(2); w=n.nodes[0]
        vote=w.prepare(n.g,n.pin,n.records,a,0,{},0); w=n.restart(0)
        assert w.prepare(n.g,n.pin,n.records,a,0,{},0)==vote
        with pytest.raises(Reject): w.prepare(n.g,n.pin,n.records,b,0,{},0)
        ch=w.change(n.g,n.pin,n.records,s['id'],1); w=n.restart(0)
        assert w.change(n.g,n.pin,n.records,s['id'],1)==ch
        with pytest.raises(Reject): w.prepare(n.g,n.pin,n.records,a,0,{},0)
    finally: n.close()


def test_retired_wrapping_file_restored_alone_is_removed(tmp_path):
    n=Net(tmp_path); w=n.nodes[0]
    try:
        s,b=n.mint_body(); f=tmp_path/'w0-anchor'/'vault'/(s['seals'][0]+'.wrap'); copied=f.read_bytes()
        n.records.append(finalize(n.g,n.records,b,n.nodes)); w.close(); assert not f.exists()
        f.write_bytes(copied); f.chmod(0o600); w=n.restart(0); assert not f.exists()
        with pytest.raises(Reject): w.enroll(H(n.g['base']),s['id'])
    finally: n.close()


def test_negative_joint_rollback_three_seats_creates_conflicting_receipts(tmp_path):
    """Expected counterexample: rolling back anchor AND DB AND vault breaks model."""
    n=Net(tmp_path,durable=3)
    try:
        n.mint(); s,a=n.spend(1); _,b=n.spend(2); old=list(n.records)
        for i in range(3):
            backup(n.nodes[i],tmp_path/f'snap{i}.sqlite3'); shutil.copytree(tmp_path/f'w{i}-anchor',tmp_path/f'snap{i}-anchor')
        ra=finalize(n.g,old,a,n.nodes[:5]); assert Ledger(n.g,n.pin,old+[ra]).total==INITIAL
        for i in range(3):
            w=n.nodes[i]; p=w.path; w.close(); restore_db(p,tmp_path/f'snap{i}.sqlite3')
            anchor=tmp_path/f'w{i}-anchor'; shutil.rmtree(anchor); shutil.copytree(tmp_path/f'snap{i}-anchor',anchor); n.restart(i)
        rb=finalize(n.g,old,b,n.nodes[:3]+n.nodes[5:]); assert Ledger(n.g,n.pin,old+[rb]).total==INITIAL
        assert decision(ra['body'])!=decision(rb['body'])
        with pytest.raises(Reject): Ledger(n.g,n.pin,old+[ra,rb])
    finally: n.close()


def test_old_coin_database_and_wrapping_key_after_seal_rejected(tmp_path):
    n=Net(tmp_path); w=n.nodes[0]; p=w.path; a=tmp_path/'w0-anchor'
    try:
        s,b=n.mint_body(); snap=tmp_path/'before-seal.sqlite3'; backup(w,snap)
        file=a/'vault'/(s['seals'][0]+'.wrap'); copied=file.read_bytes()
        n.records.append(finalize(n.g,n.records,b,n.nodes)); seq=w.anchor.load()['seq']; w.close()
        assert not file.exists(); restore_db(p,snap); file.write_bytes(copied); file.chmod(0o600)
        # Do not silently erase the restored key or write an anchor on a mismatched DB.
        with pytest.raises(Reject,match='STATE_ROLLBACK'): Witness(p)
        from omunta_legacy.codec import decode
        assert decode((a/ANCHOR).read_bytes())['seq']==seq
    finally: n.close()


def test_unknown_digest_with_pending_anchor_is_rejected(tmp_path):
    p,a=new(tmp_path); crash(p,tmp_path,'enroll',[H('s'),H('o')],'anchor_pending')
    with sqlite3.connect(p/'state.sqlite3') as db: db.execute("INSERT INTO meta VALUES('unexpected','write')")
    with pytest.raises(Reject,match='STATE_ROLLBACK'): Witness(p)


def test_negative_copied_wrap_and_capsule_can_sign_outside_witness(tmp_path):
    """Expected counterexample: software keys are not hardware-non-exportable."""
    from omunta_legacy.continuity import SoftwareVault
    n=Net(tmp_path); w=n.nodes[0]; a=tmp_path/'w0-anchor'
    try:
        s,b=n.mint_body(); obj=s['id']; key=s['seals'][0]
        scope,cap=w.db.execute('SELECT scope,capsule FROM enrolled JOIN durable_keys USING(id) WHERE id=?',(obj,)).fetchone()
        copied=tmp_path/'forbidden-copy'; shutil.copytree(a/'vault',copied)
        aid=w.anchor.anchor_id
        n.records.append(finalize(n.g,n.records,b,n.nodes))
        assert not (a/'vault'/(key+'.wrap')).exists()
        # The genuine anchor remains current. A forbidden copy of both secret and
        # ciphertext can bypass the software signer entirely. Do not claim HSM security.
        recovered=SoftwareVault(copied,aid).load(scope,obj,key,cap)
        try:
            m=seal_msg(n.pin,obj,H('different historical decision'))
            assert verify(key,m,recovered.sign(m))
        finally: recovered.destroy()
    finally: n.close()
