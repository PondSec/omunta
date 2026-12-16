"""Exact integer dust and fee experiments for constant, divisible task groups.

Steady state with no missed slots. Every assigned task delivers. Allocation
counts are computed per group using circular interval additions, including
the hypothetical 100000-node geometry beyond current runtime limits.
"""
import csv
import sys

from omunta.core.rewards import budgets


def distribution(n, tasks, rounds, full_budget, rule):
    assert n % tasks == 0 and rule in ('slot', 'cursor')
    groups = n // tasks
    base, dust = divmod(full_budget, tasks)
    result = []
    for group in range(groups):
        count = (rounds + groups - 1 - group) // groups
        if rule == 'cursor':
            # Next extra atom goes to the first person after the last extra.
            q, r = divmod(count*dust, tasks)
            result.extend(count*base + q + int(i < r) for i in range(tasks))
            continue
        diff = [0]*(tasks+1)
        if dust:
            for slot in range(group, rounds, groups):
                start = slot % tasks
                stop = start + dust
                diff[start] += 1
                diff[min(tasks, stop)] -= 1
                if stop > tasks:
                    diff[0] += 1
                    diff[stop-tasks] -= 1
        value = base*count
        for delta in diff[:-1]:
            value += delta
            result.append(value)
    assert len(result) == n and sum(result) == rounds*full_budget
    return result


def scenarios():
    rounds = 51840
    for g, n, tasks in [(4,28,4), (4,32,4), (1000,100000,4), (1000,100000,100000)]:
        for era in (0, 29, 30, 31):
            emission = 2_000_000_000 >> era
            fees = 10000 if not emission else 0
            for share in ([False, True] if fees else [False]):
                guardian, full = budgets(emission + (fees if share else 0), g, tasks, 'weighted', 20, 40)
                guardian += 0 if share else fees
                assert guardian + full == emission + fees
                for rule in ('slot', 'cursor'):
                    values = distribution(n, tasks, rounds, full, rule)
                    yield dict(guardians=g, full_nodes=n, tasks=tasks, era=era, fees=fees,
                               shared_fees=int(share), rule=rule, rounds=rounds, guardian_budget=guardian,
                               full_budget=full, minimum=min(values), maximum=max(values),
                               unpaid=values.count(0), locked_before_release=sum(v*46//100 for v in values))


if __name__ == '__main__':
    rows = list(scenarios())
    writer = csv.DictWriter(sys.stdout, fieldnames=rows[0], lineterminator='\n')
    writer.writeheader()
    writer.writerows(rows)
