"""Independent demand, reserve and identity sensitivity. No price assumption."""
from csv import DictWriter
from pathlib import Path
from itertools import product

ROOT = Path(__file__).parent
SIZES = [(4,28),(7,28),(10,28),(16,28),(25,100),(64,1000),(181,10000),(1000,100000)]


def save(name, rows):
    with (ROOT/name).open('w',newline='') as f:
        writer = None
        for row in rows:
            if writer is None:
                writer = DictWriter(f, fieldnames=row)
                writer.writeheader()
            writer.writerow(row)


def economic():
    policies = [('fixed',0,0)] + list(product(['tasks','roster','capped'],[5,10,20,30,50],range(0,61,10)))
    for (g,f), era in product(SIZES,[0,1,8,20,31]):
        emission = 2_000_000_000 >> era
        fees = 10000 if era == 31 else 0
        for demand in sorted({0,1,4,f//2,f}):
            for policy,w,floor in policies:
                mass = g*w
                base = f if policy == 'roster' else demand
                if policy == 'fixed':
                    guardian = emission*7//10
                else:
                    guardian = max((emission*floor+99)//100,emission*mass//(mass+base))
                    if policy == 'capped':
                        guardian = min(guardian, emission*80//100)
                full = emission-guardian if demand else 0
                earned = full*51840//f
                reserve = earned*46//100
                gpay = guardian+fees
                total = full+gpay
                assert 0 <= guardian+full <= emission
                yield dict(guardians=g,registered=f,tasks=demand,era=era,model=policy,weight=w,floor=floor,
                           emission=emission,fees=fees,guardian=gpay,full=full,unissued=emission-full-guardian,
                           guardian_mean=gpay//g,full_rotation_mean=full//f,per_task=full//max(1,demand),
                           hhi_ppm=((gpay*gpay*1000000//g+full*full*1000000//f)//max(1,total*total)),
                           reserve_projection=reserve,observations_min=51840*demand//f,
                           attainable=int(reserve>=100000000 and 51840*demand//f>=100))


def identities():
    for honest,extra in product([1,10,100,1000,10000],[1,10,100,1500,10000]):
        for case in ('cache','extra_hardware','nat','residential','hosting','unknown_alias'):
            units = extra if case == 'extra_hardware' else 0
            naive = extra/(honest+extra)
            grouped = honest//2 if case in ('nat','hosting') else 0
            for rule in ('keys','conserved','capacity','fallible_roster'):
                rights = {'keys':extra,'conserved':0,'capacity':units,
                          'fallible_roster':extra if case=='unknown_alias' else units}[rule]
                share = rights/(honest+rights)
                yield dict(honest=honest,extra=extra,case=case,rule=rule,extra_units=units,
                           naive_share=naive,incremental_share=share,per_key=share/extra,
                           per_unit=share/units if units else '',honest_relative_loss=share,
                           extra_service_histories=rights,automatic_votes=0,
                           hypothetical_key_election_share=naive,ip_merge_false_positives=max(0,grouped-1),
                           shared_failure_fraction=grouped/honest,extra_machine_cost_units=units)


if __name__ == '__main__':
    save('economics.csv',economic())
    save('identities.csv',identities())
