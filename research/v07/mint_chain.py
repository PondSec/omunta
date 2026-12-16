#!/usr/bin/env python3
"""Zero-premine deterministic research emission chain, separate from payments.
Static seven role policy, fresh per-round keys, sealed certificates. No real-time
clock, enrollment engine, wallet or spendable production currency.
"""
import argparse, copy, json
from pathlib import Path
from experiment import N,Q,U,Instance,Witness,key,pub,H,cap,reward,allocation,round_qc,collect

VERSION='OMUNTA/testnet-mint/v07'

def valid_keys(x):
    return type(x) is list and len(x)==N and len(set(x))==N and all(type(k) is str and len(k)==64 and all(c in '0123456789abcdef' for c in k) for k in x)

def roster():
    a=[key() for _ in U]; b=[key() for _ in U]
    return a,b,[pub(k) for k in a],[pub(k) for k in b]

def manifest(phase,seal,wallets):
    return {'version':VERSION,'network':'isolated-research-testnet','initial_units':0,'initial_reward':64,'halving_interval':4,'phase':phase,'seal':seal,'reward_wallets':wallets}

def manifest_ok(g):
    try:
        return set(g)=={'version','network','initial_units','initial_reward','halving_interval','phase','seal','reward_wallets'} and g['version']==VERSION and g['network']=='isolated-research-testnet' and type(g['initial_units']) is int and g['initial_units']==0 and type(g['initial_reward']) is int and 0<g['initial_reward']<=2**63-1 and type(g['halving_interval']) is int and 0<g['halving_interval']<=10**7 and all(valid_keys(g[k]) for k in ('phase','seal','reward_wallets')) and len(set(g['phase']+g['seal']+g['reward_wallets']))==3*N
    except (ValueError,TypeError,KeyError): return False

def first(g): return H([VERSION,'genesis',H(g)])
def child(body): return H([VERSION,'next-emission-state',H(body)])
def payout_id(body,i): return H([VERSION,'reward-output',H(body),i])

def body_for(g,epoch,parent,phase,seal):
    amounts=allocation(g['initial_reward'],g['halving_interval'],epoch)
    return {'chain':H(g),'epoch':epoch,'parent':parent,'payouts':[{'owner':w,'units':a} for w,a in zip(g['reward_wallets'],amounts)],'next_phase':phase,'next_seal':seal}

def body_ok(g,b,epoch,parent,seen,max_epoch):
    try:
        if type(b) is not dict or set(b)!={'chain','epoch','parent','payouts','next_phase','next_seal'} or type(b['epoch']) is not int or b['epoch']!=epoch or epoch>max_epoch or reward(g['initial_reward'],g['halving_interval'],epoch)<=0: return False
        a,c=b['next_phase'],b['next_seal']
        if not valid_keys(a) or not valid_keys(c) or len(set(a+c))!=2*N or set(a+c)&seen: return False
        if type(b['payouts']) is not list or any(type(p['units']) is not int for p in b['payouts']): return False
        return b==body_for(g,epoch,parent,a,c)
    except (ValueError,TypeError,KeyError): return False

def verify_history(g,pinned,records,max_epoch):
    if not manifest_ok(g) or H(g)!=pinned or type(max_epoch) is not int or max_epoch<0: return None
    if type(records) is not list or len(records)>10000: return None # experimental bound
    parent=first(g); phase=g['phase']; seal=g['seal']; seen=set(phase+seal+g['reward_wallets']); outputs={}; total=0
    try:
        for epoch,r in enumerate(records):
            b=r['body']; d=H(b)
            if not body_ok(g,b,epoch,parent,seen,max_epoch): return None
            p=Instance(pinned,parent,phase,seal,lambda v:v==d)
            if r['commit']['value']!=d or not p.receipt(r['commit'],r['seals']): return None
            for i,out in enumerate(b['payouts']):
                if out['units']:
                    oid=payout_id(b,i)
                    if oid in outputs: return None
                    outputs[oid]=out; total+=out['units']
            if total>cap(g['initial_reward'],g['halving_interval']): return None
            parent=child(b); phase=b['next_phase']; seal=b['next_seal']; seen.update(phase+seal)
        return {'total_units':total,'next_epoch':len(records),'next_state':parent,'phase':phase,'seal':seal,'outputs':outputs}
    except (ValueError,TypeError,KeyError): return None

def run():
    a,b,phase,seal=roster(); g=manifest(phase,seal,[pub(key()) for _ in U]); pinned=H(g); parent=first(g); records=[]; max_epoch=1000
    seen=set(phase+seal+g['reward_wallets']); honest=list(range(5))
    for epoch in range(1000):
        if reward(g['initial_reward'],g['halving_interval'],epoch)==0: break
        na,nb,nphase,nseal=roster(); body=body_for(g,epoch,parent,nphase,nseal); d=H(body)
        assert body_ok(g,body,epoch,parent,seen,max_epoch)
        p=Instance(pinned,parent,phase,seal,lambda v:v==d); w=[Witness(p,i,a[i],b[i]) for i in U]
        pc,cc=round_qc(p,w,0,d,{},honest); ss=collect(honest,lambda i:w[i].seal(cc)); assert p.receipt(cc,ss)
        records.append({'body':body,'commit':cc,'seals':ss})
        a,b,phase,seal=na,nb,nphase,nseal; parent=child(body); seen.update(phase+seal)
    tests={}
    def check(n,v): assert v,n; tests[n]=True
    result=verify_history(g,pinned,records,max_epoch)
    check('full_chain_verifies_from_pinned_genesis',result is not None)
    check('zero_premine',verify_history(g,pinned,[],max_epoch)['total_units']==0)
    check('total_cap_exact',result['total_units']==cap(64,4)==508 and result['next_epoch']==28)
    check('valid_prefix_has_lower_supply_not_proof_of_freshness',verify_history(g,pinned,records[:1],max_epoch)['total_units']==64)
    check('duplicate_round_rejected',verify_history(g,pinned,records[:1]+records,max_epoch) is None)
    check('missing_round_rejected',verify_history(g,pinned,records[1:],max_epoch) is None)
    check('future_round_rejected_relative_to_local_bound',verify_history(g,pinned,records,26) is None)
    modified=copy.deepcopy(records); modified[0]['body']['payouts'][0]['units']+=1
    check('extra_units_rejected',verify_history(g,pinned,modified,max_epoch) is None)
    modified=copy.deepcopy(records); modified[0]['body']['payouts'][0]['owner']=pub(key())
    check('payout_redirect_rejected',verify_history(g,pinned,modified,max_epoch) is None)
    modified=copy.deepcopy(records); modified[0]['body']['next_phase']=g['phase']
    check('reused_historical_keys_rejected',verify_history(g,pinned,modified,max_epoch) is None)
    modified=copy.deepcopy(records); modified[1]['commit']=records[0]['commit']
    check('old_round_signature_replay_rejected',verify_history(g,pinned,modified,max_epoch) is None)
    modified=copy.deepcopy(records); modified[1]['seals']=records[0]['seals']
    check('old_round_seal_replay_rejected',verify_history(g,pinned,modified,max_epoch) is None)
    fake=dict(g,initial_reward=128)
    check('attacker_genesis_rejected_against_known_hash',verify_history(fake,pinned,[],max_epoch) is None)
    fake=dict(g,initial_units=1000)
    check('genesis_premine_rejected_by_rules',verify_history(fake,H(fake),[],max_epoch) is None)
    check('zero_reward_cannot_create_new_round',not body_ok(g,body_for(g,28,parent,*roster()[2:]),28,parent,seen,max_epoch))
    check('output_ids_unique_and_positive',len(result['outputs'])==sum(sum(1 for x in r['body']['payouts'] if x['units']) for r in records) and all(x['units']>0 for x in result['outputs'].values()))
    return {'tests':tests,'summary':{'assertions':len(tests),'certified_mint_rounds':len(records),'test_total_atomic_units':result['total_units'],'unique_reward_outputs':len(result['outputs']),'genesis_sha256':pinned},'limitations':['Toy parameter values only; not proposed real currency monetary policy.','Fresh keys are generated in memory, no secure erasure or persistent state; a retained seal key can break historical assumptions.','Static test payout addresses; no permissionless reward mechanism, dynamic admission, clock or anti-fast-forward beyond supplied max_epoch.','Each round uses one sealed decision; no global order of normal payments. The emission log is serial.','Records use integer map keys in memory; no production serialization, network or payment integration.','A valid prefix is not evidence that it is the latest history.']}

if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--output',type=Path,default=Path(__file__).with_name('mint_results.json'));a=ap.parse_args(); r=run();a.output.write_text(json.dumps(r,indent=2)+'\n');print(json.dumps(r['summary'],indent=2))
