"""Conditional election-risk calculator; does not enroll Guardians."""
import argparse, json
from fractions import Fraction
from .resource_election import failure_probability, union_bound, quorum, minimum_committee

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--total',type=int,required=True,help='hypothetical equal-capacity tickets')
    p.add_argument('--bad',type=int,required=True,help='assumed adversarial tickets, NOT nodes')
    p.add_argument('--seats',type=int,default=31)
    p.add_argument('--epochs',type=int,default=10000)
    p.add_argument('--seed-choices',type=int,default=1)
    p.add_argument('--budget',type=Fraction,default=Fraction('1e-9'))
    p.add_argument('--ceiling',type=int,default=601)
    a=p.parse_args(); prob=failure_probability(a.total,a.bad,a.seats); f,q=quorum(a.seats)
    n=minimum_committee(a.total,a.bad,a.epochs,a.budget,a.seed_choices,a.ceiling)
    print(json.dumps({'mode':'MODEL ONLY: authenticated fixed population and bounded unbiased draws assumed; no enrollment or resource proof', 'total':a.total,'bad':a.bad,'seats':a.seats,'tolerated_faults':f,'quorum':q,'per_draw_threshold_violation':float(prob),'union_bound':float(union_bound(prob,a.epochs,a.seed_choices)),'risk_budget':str(a.budget),'minimum_committee_within_ceiling':n},indent=2))

if __name__=='__main__': main()
