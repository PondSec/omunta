"""Offline ARQ calculator; never performs admission or monetary actions."""
import argparse
import json
from . import regional_quorum as A


def counts(value):
    try: return [int(x) for x in value.split(',')]
    except ValueError as exc: raise argparse.ArgumentTypeError('comma-separated integers required') from exc


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--sizes',type=counts,default=[90,4,3,3])
    p.add_argument('--compromised',type=counts,default=[90,0,0,0])
    p.add_argument('--offline',type=counts)
    p.add_argument('--local-faults',type=counts)
    p.add_argument('--region-faults',type=int)
    p.add_argument('--path-costs',type=counts)
    p.add_argument('--bad-roots',type=int,default=0)
    p.add_argument('--ingress-edges',type=int,default=0)
    args=p.parse_args()
    fs=args.local_faults if args.local_faults is not None else [(n-1)//3 for n in args.sizes]
    F=args.region_faults if args.region_faults is not None else (len(args.sizes)-1)//3
    try:
        plan=A.threshold_plan(args.sizes,fs,F)
        result={'plan':plan,'audit':A.audit_counts(args.sizes,plan['local_thresholds'],plan['regional_threshold'],args.compromised,args.offline),
                'warning':'Assumed disjoint regions, authenticated membership and non-equivocating honest keys; capacity is not consensus liveness.'}
        if args.path_costs is not None: result['cut']=A.cut_budget(plan,args.path_costs,args.bad_roots,args.ingress_edges)
    except ValueError as exc: p.error(str(exc))
    print(json.dumps(result,indent=2,sort_keys=True))


if __name__=='__main__': main()
