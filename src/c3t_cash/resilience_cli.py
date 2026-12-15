"""Local research audit CLI. Never accepts remote trust or signing requests."""
import argparse
import json
from pathlib import Path
from . import resilience as R
from .codec import decode, fields, require


def load(path):
    with open(path,'rb') as f: raw=f.read(2*1024*1024+1)
    x=decode(raw)
    require(fields(x,'shape safety_actions blocking_actions'),'scenario fields')
    p=x['shape'];require(fields(p,'sizes local regional flat'),'shape fields')
    require(type(p['sizes']) is list and type(p['local']) is list,'shape lists')
    s=R.Shape(tuple(p['sizes']),tuple(p['local']),p['regional'],p['flat'])
    def actions(v):
        require(type(v) is list,'action list');result=[]
        for a in v:
            require(fields(a,'name keys cost kind') and type(a['keys']) is list,'action fields')
            result.append(R.Action(a['name'],tuple(a['keys']),a['cost'],a['kind']))
        return result
    return s,actions(x['safety_actions']),actions(x['blocking_actions'])


def audit(p,sa,ba,seconds):
    return {'shape':p.wire(),'key_bounds':R.independent_bounds(p),'certificate_budget':R.certificate_budget(p),
            'key_minimum':R.independent_minimum(p,seconds),
            'safety':R.minimum_attack(p,sa,'safety',seconds),
            'blocking':R.minimum_attack(p,ba,'blocking',seconds),
            'units':'hypothetical user-supplied comparable costs, NOT currency estimates',
            'operator_independence_proven':False,'admission_authorized':False}


def demo(seconds):
    rows=[]
    for mode in ('regional','flat','hybrid'):
        p=R.shape([31]*7,mode)
        owners=[R.Action('operator'+str(i),tuple(g),1,'operator') for i,g in enumerate(p.groups)]
        single=[R.Action('shared-owner',tuple(range(p.n)),1,'operator')]
        rows.append({'mode':mode,'keys':R.independent_bounds(p),'exact_key_minimum':R.independent_minimum(p,seconds)['minimum'],
                     'seven_owners':{g:R.minimum_attack(p,owners,g,seconds)['minimum'] for g in ('safety','blocking')},
                     'one_owner':{g:R.minimum_attack(p,single,g,seconds)['minimum'] for g in ('safety','blocking')},
                     'honest_capacity_112_concentrated_faults':p.capacity([k for i,g in enumerate(p.groups) for k in list(g)[:31 if i<2 else 10]])})
    return {'results':rows,'assumptions_only':True,'admission_authorized':False}


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--seconds',type=float,default=10,help='time limit for each solver invocation (not whole command)')
    sub=parser.add_subparsers(dest='command',required=True)
    sub.add_parser('demo')
    a=sub.add_parser('audit');a.add_argument('scenario',type=Path)
    g=sub.add_parser('gate');g.add_argument('old',type=Path);g.add_argument('new',type=Path);g.add_argument('--safety-floor',type=int,required=True);g.add_argument('--blocking-floor',type=int,required=True)
    args=parser.parse_args(argv);R._time(args.seconds)
    if args.command=='demo': result=demo(args.seconds)
    elif args.command=='audit': result=audit(*load(args.scenario),args.seconds)
    else:
        p,sa,ba=load(args.old);q,sb,bb=load(args.new)
        result=R.growth_gate(p,q,sa,sb,ba,bb,safety_floor=args.safety_floor,blocking_floor=args.blocking_floor,seconds=args.seconds)
    print(json.dumps(result,indent=2,sort_keys=True))

if __name__=='__main__':main()
