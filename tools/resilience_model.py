"""Reproducible, independent brute-force and seeded correlated-risk experiments."""
import argparse,itertools,json,random,time
from collections import Counter
from pathlib import Path
from omunta_legacy import resilience as R, policy


def oracle(p, actions):
    # Independent bit-mask predicate, not Shape.quorum or the MILP constraints.
    regions=[];off=0
    for n,q in zip(p.sizes,p.local):
        regions.append((((1<<n)-1)<<off,q));off+=n
    n=p.n; full=(1<<n)-1
    def valid(mask):return mask.bit_count()>=p.flat and sum((mask&m).bit_count()>=q for m,q in regions)>=p.regional
    quorums=[x for x in range(1<<n) if valid(x)]
    minimal=[q for q in quorums if not any(valid(q^(1<<k)) for k in range(n) if q>>k&1)]
    inter={a&b for a in minimal for b in minimal}
    best={'safety':None,'blocking':None}; subsets=0
    for mask in range(1<<len(actions)):
        costs=0;bad=0;subsets+=1
        for i,a in enumerate(actions):
            if mask>>i&1:
                costs+=a.cost
                for k in a.keys:bad|=1<<k
        for key,condition in (('safety',any((bad&c)==c for c in inter)),('blocking',not valid(full^bad))):
            if condition and (best[key] is None or costs<best[key]):best[key]=costs
    return best,subsets,len(minimal),len(inter)


def singles(n,cost=1):return [R.Action(f'key{i}',(i,),cost,'key') for i in range(n)]


def run():
    rng=random.Random(161616);counts=Counter();started=time.monotonic()
    # All small positive region shapes with <=8 keys, three policy modes.
    for m in range(1,5):
        for sizes in itertools.product(range(1,5),repeat=m):
            if sum(sizes)>8 or tuple(sorted(sizes))!=sizes:continue
            for mode in ('flat','regional','hybrid'):
                p=R.shape(sizes,mode);expected,sub,qu,inter=oracle(p,singles(p.n));counts['independent_shapes']+=1
                counts['exhaustive_action_subsets']+=sub;counts['minimal_quorums']+=qu;counts['distinct_intersections']+=inter
                b=R.independent_bounds(p);actual=R.independent_minimum(p)
                assert actual['status']=='solver_optimal' and actual['minimum']==expected['safety']
                assert b['blocking_exact_keys']==expected['blocking'] and b['safety_lower_keys']<=expected['safety']
                if b['safety_bound_exact']:assert b['safety_lower_keys']==expected['safety']
                counts['hybrid_bound_not_tight']+=int(b['safety_lower_keys']!=expected['safety'])
    # Overlapping, unequal action costs and incomplete coverage. This is not a
    # random attack rate: each small action-subset search is exhaustive.
    for i in range(500):
        sizes=[rng.randrange(1,4) for _ in range(rng.randrange(1,4))];p=R.shape(sizes,('flat','regional','hybrid')[i%3]);actions=[]
        if i%2:
            p=R.Shape(tuple(sizes),tuple(rng.randrange(n//2+1,n+1) for n in sizes),rng.randrange(len(sizes)//2+1,len(sizes)+1) if p.regional else 0,rng.randrange(p.n//2+1,p.n+1) if p.flat else 0)
        for j in range(rng.randrange(1,9)):
            probability=rng.uniform(.1,.8)
            keys=tuple(k for k in range(p.n) if rng.random()<probability)
            if keys:actions.append(R.Action(f'domain{j}',keys,rng.randrange(1,20),'overlap'))
        expected,sub,qu,inter=oracle(p,actions);counts['correlated_scenarios']+=1;counts['exhaustive_action_subsets']+=sub;counts['minimal_quorums']+=qu;counts['distinct_intersections']+=inter
        for g in ('safety','blocking'):
            a=R.minimum_attack(p,actions,g);assert a['minimum']==expected[g]
            assert a['status']==('solver_optimal' if expected[g] is not None else 'model_infeasible')
            counts['solver_oracle_goal_comparisons']+=1;counts['infeasible_within_declared_actions']+=int(expected[g] is None)
    # Scaling by *authorized* keys, not raw relay count. Integer formulation
    # for the smaller shapes, analytically certified lower bounds for big ones.
    scaling=[]
    for regions,size in [(4,7),(7,31),(16,61),(31,100),(100,301),(301,301)]:
        row={'regions':regions,'keys_per_region':size,'total':regions*size,'modes':{}}
        for mode in ('regional','flat','hybrid'):
            p=R.shape([size]*regions,mode);b=R.independent_bounds(p);b.update(R.certificate_budget(p))
            if regions<=31:
                a=R.independent_minimum(p,5);b['solver_status']=a['status'];b['solver_minimum']=a['minimum']
            row['modes'][mode]=b
        scaling.append(row)
    # Deliberately hypothetical cost units. Costs describe modeled capabilities,
    # not a financial valuation or observation.
    cases=[]
    for mode in ('regional','flat','hybrid'):
        p=R.shape([31]*7,mode)
        byregion=[R.Action('owner'+str(i),tuple(g),1,'operator') for i,g in enumerate(p.groups)]
        providers=[R.Action('provider'+str(j),tuple(k for k in range(p.n) if k%4==j),1,'correlated dependency') for j in range(4)]
        scenarios={
            'each_key_independent':singles(p.n,1),
            'one_operator_per_region':byregion,
            'one_operator_all_regions':[R.Action('one-owner',tuple(range(p.n)),1,'operator')],
            'seven_operators_plus_shared_provider':byregion+[R.Action('common-provider',tuple(range(p.n)),1,'provider')],
            'four_cross_region_dependencies':providers,
            'key_attack_cost_10_or_common_dependency_cost_50':singles(p.n,10)+[R.Action('common-domain',tuple(range(p.n)),50,'correlated dependency')],
        }
        for name,acts in scenarios.items():
            result={g:R.minimum_attack(p,acts,g,15) for g in ('safety','blocking')}
            assert all(x['status']=='solver_optimal' for x in result.values()),(name,mode,result)
            cases.append({'mode':mode,'scenario':name,**result})
    rewards=[]
    for n in (31,217,3100,30100,90601):
        for start in (0,policy.HALVING,10*policy.HALVING):
            rewards.append({'seats':n,'start_round':start,'horizon_rounds':288*30,**R.reward_exposure(start,288*30,n,0,5000,5000)})
    return {'seed':161616,'counts':dict(counts),'scaling':scaling,'correlated_cases':cases,'reward_scenarios':rewards,'elapsed_seconds':round(time.monotonic()-started,3),
            'note':'Synthetic and conditional; no real cost estimate or independence proof. Oracle enumerates action subsets and independent bit-mask quorums.'}


def main():
    a=argparse.ArgumentParser();a.add_argument('--output',type=Path);args=a.parse_args();out=run()
    if args.output:args.output.write_text(json.dumps(out,indent=2,sort_keys=True)+'\n')
    print(json.dumps({'counts':out['counts'],'elapsed_seconds':out['elapsed_seconds'],'scaling':out['scaling'],'correlated_minima':[{'mode':x['mode'],'scenario':x['scenario'],'safety':x['safety']['minimum'],'blocking':x['blocking']['minimum']} for x in out['correlated_cases']]},indent=2))
if __name__=='__main__':main()
