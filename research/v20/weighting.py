#!/usr/bin/env python3
"""Independent comparison of reward weights, in protocol atoms."""
import argparse
import json
from fractions import Fraction
from pathlib import Path

START = 2_000_000_000
POPULATIONS = ((4, 28), (7, 93), (16, 984), (64, 5000), (250, 25_000), (1000, 100_000))
WEIGHTS = (5, 10, 20, 30, 50)
FLOORS = (0, 25, 40, 50, 60)


def projection(guardians, full, weight, floor, epoch, paired=True):
    atoms = START >> epoch
    guardian_ratio = Fraction(7, 10) if weight is None else max(
        Fraction(guardians * weight, guardians * weight + full), Fraction(floor, 100))
    g_pool = atoms * guardian_ratio.numerator // guardian_ratio.denominator
    f_pool = atoms - g_pool
    g, f = Fraction(g_pool, guardians), Fraction(f_pool, full)
    ratio = g / f if f else None
    if paired:
        authorized = projection(guardians, full, weight, floor, epoch, False)
        aliased = projection(guardians, full + 1500, weight, floor, epoch, False)
        sybil = {'unregistered_virtual_nodes': 1500, 'extra_reward_on_pinned_roster': 0,
                 'naive_registered_alias_reward_atoms_per_slot': aliased['mean_full_atoms_per_slot'] * 1501,
                 'one_operator_reward_atoms_per_slot': authorized['mean_full_atoms_per_slot']}
    else:
        sybil = None
    return {'guardian_count': guardians, 'full_count': full, 'weight': weight, 'guardian_floor_percent': floor,
            'halvings': epoch, 'nominal_slot_atoms': atoms, 'guardian_share': float(guardian_ratio),
            'guardian_pool_atoms': g_pool, 'full_pool_atoms': f_pool, 'mean_guardian_atoms_per_slot': float(g),
            'mean_full_atoms_per_slot': float(f), 'guardian_to_full_mean_ratio': float(ratio) if ratio else None,
            'full_180_days_reserve_atoms_best_case': int(f * 51_840 * Fraction(46, 100)),
            'full_per_300s_slot_atoms_liquid': float(f * Fraction(54, 100)),
            'all_distinct_reward_hhi': float(guardian_ratio**2 / guardians + (1 - guardian_ratio)**2 / full),
            'alias_case': sybil}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    scenarios = [projection(g, f, w, floor, epoch) for g, f in POPULATIONS
                 for w in (None, *WEIGHTS) for floor in ((0,) if w is None else FLOORS)
                 for epoch in (0, 1, 5, 30, 31)]
    demand = [projection(1000, assigned, 20, 40, 0) for assigned in (1, 8, 1000, 100_000)]
    result = {'units': 'integer transaction accounting; fractional means over a complete rotation',
              'assumptions': ['all assigned participants deliver unless a scenario explicitly withholds',
                              'fixed roster authorizes an operator once', 'zero fees and no market-price assumption'],
              'scenarios': scenarios, 'demand_sensitivity': demand}
    args.output.write_text(json.dumps(result, indent=2, sort_keys=True) + '\n')
    print(f'{len(scenarios)} scenarios and {len(demand)} explicit demand cases')


if __name__ == '__main__':
    main()
