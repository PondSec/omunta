"""Offline, explicit operator admission workflow. No automatic trust decisions.

Each participant keeps its own secret keys. JSONL history consists of one
canonical finalized receipt per line. This tool creates and verifies proposals;
BFT old/new quorum handoff is a separate step, never a unilateral CLI action.
"""
import argparse
import json
from pathlib import Path
from . import pq, v11_ledger as L, v12_admission as A
from .codec import decode, encode, fields, require, integer, hexstr, MAX_WIRE, Reject
from .v11_lab import write


def read_file(path):
    with open(path,'rb') as f: b=f.read(MAX_WIRE+1)
    require(len(b)<=MAX_WIRE,'file exceeds wire bound'); return decode(b)


def read_history(path):
    records=[]
    with open(path,'rb') as f:
        while True:
            line=f.readline(MAX_WIRE+2)
            if not line: break
            require(len(line)<=MAX_WIRE+1 and line.strip() and len(records)<L.MAX_RECORDS,'history line/count bound')
            records.append(decode(line.rstrip(b'\n')))
    return records


def load(genesis,pin,history):
    g=read_file(genesis); require(A.is_enabled(g),'v12 genesis required')
    return L.Ledger(g,pin,read_history(history))


def mint_state(l):
    states=[x for x in l.unspent.values() if x['kind']=='mint']
    require(len(states)==1,'no active mint object'); return states[0]


def candidate_init(path):
    p=Path(path); p.mkdir(mode=0o700,parents=True,exist_ok=False)
    c,cs=pq.keypair(); w,ws=pq.keypair()
    write(p/'candidate.key',cs); write(p/'payout.key',ws)
    data={'candidate':c,'payout':w}; write(p/'public.json',encode(data),0o644)
    return data


def load_secret(path):
    p=Path(path); require(p.is_file() and not p.is_symlink() and (p.stat().st_mode&0o077)==0,'insecure or missing secret file')
    with p.open('rb') as f: s=f.read(4033)
    require(len(s)==4032,'secret size'); return s


def validate_application(l,envelope):
    require(fields(envelope,'core application'),'application envelope')
    s=mint_state(l); c=envelope['core']; app=envelope['application']
    require(fields(c,'chain input kind nonce outputs next fee') and c['chain']==l.pin and c['input']==s['id'] and c['kind']=='rotate' and c['outputs']==[] and type(c['fee']) is int and c['fee']==0 and hexstr(c['nonce'],32),'application scope')
    require(s['epoch']-s['last_rotation_epoch']>=A.COOLDOWN,'rotation cooldown')
    i=A.replacement(s,c); require(fields(app,'candidate payout'),'application proofs')
    require(pq.verify(c['next']['roster'][i],A.application_message(c,'candidate'),app['candidate']),'candidate proof')
    require(pq.verify(c['next']['payouts'][i],A.application_message(c,'payout'),app['payout']),'payout proof')
    return s,i,c,app


def application(l,slot,path):
    p=Path(path); cs=load_secret(p/'candidate.key'); ws=load_secret(p/'payout.key')
    s=mint_state(l); c=A.make_application(l.pin,s,slot,pq.public_key(cs),pq.public_key(ws)); env={'core':c,'application':A.prove_application(c,cs,ws)}
    validate_application(l,env); return env


def endorsement(l,env,guardian_key):
    s,_,c,app=validate_application(l,env); k=load_secret(guardian_key); public=pq.public_key(k)
    require(public in s['config']['roster'],'only current mint seat may sponsor'); slot=str(s['config']['roster'].index(public))
    return {'request':L.digest(env),'slot':slot,'sig':A.endorse(c,app,slot,k)}


def assemble(l,env,endorsements):
    _,_,c,app=validate_application(l,env); d={}; h=L.digest(env)
    for e in endorsements:
        require(fields(e,'request slot sig') and e['request']==h and type(e['slot']) is str and e['slot'] not in d,'duplicate or mismatched endorsement'); d[e['slot']]=e['sig']
    full=A.attach(c,app,d); L.check_core(l.g,l.pin,mint_state(l),full,registry=l.registry); return full


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__); subs=p.add_subparsers(dest='command',required=True)
    a=subs.add_parser('candidate-init'); a.add_argument('--dir',required=True)
    for name in ('status','application','endorse','assemble','migration'):
        a=subs.add_parser(name); a.add_argument('--genesis',required=True); a.add_argument('--pin',required=True); a.add_argument('--history',required=True,help='verified JSONL receipts')
        if name!='status': a.add_argument('--out',required=True)
        if name=='application': a.add_argument('--slot',required=True,type=int); a.add_argument('--candidate-dir',required=True)
        if name in ('endorse','assemble'): a.add_argument('--application',required=True)
        if name=='endorse': a.add_argument('--guardian-key',required=True); a.add_argument('--confirm-independent-review',action='store_true',required=True,help='manual attestation; software cannot establish operator independence')
        if name=='assemble': a.add_argument('--endorsement',action='append',required=True)
        if name=='migration': a.add_argument('--coin',required=True); a.add_argument('--registry-ref',required=True)
    a=p.parse_args(argv)
    if a.command=='candidate-init': result=candidate_init(a.dir); print(json.dumps(result,indent=2)); return
    l=load(a.genesis,a.pin,a.history)
    if a.command=='status':
        s=mint_state(l); n=len(s['config']['roster']); f=L.fault_budget(n)
        print(json.dumps({'chain':l.pin,'state':'VERIFIED_PREFIX','emission_epoch':s['epoch'],'registry_version':s['registry_version'],'registry_ref':s['registry_ref'],'seats':n,'quorum':L.quorum(n),'mature_sponsor_min':f+1,'next_rotation_epoch':s['last_rotation_epoch']+A.COOLDOWN,'nominal_cooldown_rounds':A.COOLDOWN,'minted_atoms':l.total},indent=2)); return
    if a.command=='application': result=application(l,a.slot,a.candidate_dir)
    elif a.command=='endorse': result=endorsement(l,read_file(a.application),a.guardian_key)
    elif a.command=='assemble': result=assemble(l,read_file(a.application),[read_file(x) for x in a.endorsement])
    else:
        require(a.coin in l.unspent,'missing coin'); result=A.make_migration(l,l.unspent[a.coin],a.registry_ref)
    write(a.out,encode(result),0o644); print(json.dumps({'output':a.out,'digest':L.digest(result),'finalized':False},indent=2))

if __name__=='__main__': main()
