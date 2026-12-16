"""Offline RIOC audit; never accepts credentials as real Guardian authority."""
import argparse
import json
from pathlib import Path
from . import pq, rioc as R
from .codec import require, fields, Reject, hexstr

MAX_FILE=96*1024*1024


def read(path):
    def pairs(xs):
        d={}
        for k,v in xs:
            require(k not in d,'duplicate JSON field'); d[k]=v
        return d
    def reject_number(_): raise Reject('noninteger JSON number')
    with open(path,'rb') as f: data=f.read(MAX_FILE+1)
    require(len(data)<=MAX_FILE,'RIOC file too large')
    try: return json.loads(data,object_pairs_hook=pairs,parse_float=reject_number,parse_constant=reject_number)
    except (ValueError,UnicodeError,RecursionError) as e: raise Reject('invalid RIOC JSON') from e


def audit(local,proposal,certificate=None):
    require(fields(local,'context expected_snapshot policy'),'RIOC trusted local configuration')
    require(fields(proposal,'snapshot roster'),'RIOC untrusted proposal fields')
    ctx=local['context']; require(fields(ctx,'chain epoch checkpoint'),'RIOC context fields')
    ctx=R.context(ctx['chain'],ctx['epoch'],ctx['checkpoint'])
    require(hexstr(local['expected_snapshot'],32),'explicit snapshot pin required')
    s=R.verify_snapshot(ctx,proposal['snapshot'],expected=local['expected_snapshot'])
    cfg=local['policy']; require(fields(cfg,'roots seats k bad_roots attack_edges'),'RIOC policy fields')
    p=R.policy(s,cfg['roots'],cfg['seats'],cfg['k'],bad_roots=cfg['bad_roots'],attack_edges=cfg['attack_edges'])
    c=R.build(s,p,proposal['roster']) if certificate is None else certificate
    return {'report':R.verify(s,p,proposal['roster'],c),'certificate':c}


def demo():
    ctx=R.context('a1'*32,1,'b2'*32)
    pairs=[pq.keypair() for _ in range(12)]; ids=[R.node_id(pk) for pk,_ in pairs]
    snapshot={'nodes':{i:pk for i,(pk,_) in zip(ids,pairs)},
              'edges':[R.edge(ctx,pairs[i][1],ids[8+i//2]) for i in range(8)],
              'candidates':[R.candidate(ctx,sk) for _,sk in pairs[8:]]}
    s=R.verify_snapshot(ctx,snapshot)
    return ({'context':dict(zip(('chain','epoch','checkpoint'),ctx)),
             'expected_snapshot':s.digest,'policy':{'roots':ids[:8],'seats':4,'k':2,'bad_roots':0,'attack_edges':2}},
            {'snapshot':snapshot,'roster':ids[8:]})


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__); sub=p.add_subparsers(dest='command',required=True)
    d=sub.add_parser('demo'); d.add_argument('--write-demo-dir')
    a=sub.add_parser('audit'); a.add_argument('proposal'); a.add_argument('--policy',required=True,help='Independently selected and authenticated local policy; NEVER take from a candidate'); a.add_argument('--certificate'); a.add_argument('--write-certificate')
    args=p.parse_args(argv)
    try:
        local,proposal=demo() if args.command=='demo' else (read(args.policy),read(args.proposal))
        c=read(args.certificate) if args.command=='audit' and args.certificate else None
        result=audit(local,proposal,c)
        if args.command=='demo':
            result['synthetic_demo_only']=True
            if args.write_demo_dir:
                d=Path(args.write_demo_dir); d.mkdir(parents=True,exist_ok=False)
                (d/'LOCAL-DEMO-POLICY.json').write_text(json.dumps(local,indent=2)+'\n')
                (d/'proposal.json').write_text(json.dumps(proposal,indent=2)+'\n')
        if args.command=='audit' and args.write_certificate: Path(args.write_certificate).write_text(json.dumps(result['certificate'],indent=2)+'\n')
        print(json.dumps(result,indent=2)); return 0
    except (Reject,OSError) as exc: p.exit(2,f'RIOC rejected: {exc}\n')

if __name__=='__main__': raise SystemExit(main())
