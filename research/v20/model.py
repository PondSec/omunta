#!/usr/bin/env python3
"""Independent, seeded economic and membership sensitivity model, in test atoms."""
import argparse
import json
from fractions import Fraction
from math import comb
from pathlib import Path
from random import Random

ATOMS = 100_000_000
INITIAL = 20 * ATOMS
HALVING = 420_420
LOCK = 51_840
POOL_ROUNDS = 105_120
SEED = 20_420_420
BUDGETS = (100, 90, 85, 80, 75, 70, 60)
RESERVES = (25, 35, 46, 50, 60)
HORIZONS = (30, 90, 180, 365)
SIZES = (4, 7, 10, 16, 25, 37, 55, 82, 121, 181)


def detection(n, k, samples):
    return 1 - Fraction(comb(n - k, samples), comb(n, samples))


def sampling(seed, trials):
    rng = Random(seed)
    results = []
    for wrong in (0, 1, 5, 10, 25):
        for samples in (3, 10, 20):
            hits = sum(any(i < wrong for i in rng.sample(range(100), samples)) for _ in range(trials))
            results.append({'size': 100, 'incorrect': wrong, 'samples': samples, 'trials': trials, 'hits': hits,
                            'expected': float(detection(100, wrong, samples)), 'observed': hits / trials})
    return results


def split(amount, weights, stride):
    total = sum(weights)
    base = [amount * w // total for w in weights]
    remainders = [amount * w % total for w in weights]
    order = sorted(range(len(base)), key=lambda i: (-remainders[i], (i - stride) % len(weights)))
    for i in order[:amount - sum(base)]:
        base[i] += 1
    return base


def reward(slot):
    epoch = slot // HALVING
    return INITIAL // (2 ** epoch) if epoch < 31 else 0


def reserve_credit(earned, credit, percent):
    locked = (earned + credit) * percent // 100 - earned * percent // 100
    return credit - locked, locked


def payout_model():
    eligible = 1001
    jobs = 100
    results = []
    for g in BUDGETS:
        for reserve in RESERVES:
            for days in HORIZONS:
                for slot in (0, HALVING, 30 * HALVING, 31 * HALVING):
                    ceiling = reward(slot)
                    guardian, full = split(ceiling, (g, 100 - g), slot)
                    credits = split(full, (1,) * jobs, slot)
                    earned_max = sum(credits[:80])
                    liquid, locked = reserve_credit(0, earned_max, reserve)
                    results.append({'guardian_percent': g, 'reserve_percent': reserve, 'lock_days': days,
                                    'slot': slot, 'slot_ceiling_atoms': ceiling, 'guardian_budget': guardian,
                                    'full_budget': full, 'served_full_jobs': 80, 'available_atoms': liquid,
                                    'locked_atoms': locked, 'unissued_atoms': full - earned_max,
                                    'full_jobs_per_operator': [jobs, eligible],
                                    'expected_51_840_round_full_reserve_atoms': str(Fraction(
                                        LOCK * earned_max * reserve, 100 * eligible))})
                    assert guardian + liquid + locked + full - earned_max == ceiling
    initial_70_30 = split(INITIAL, (70, 10, 10, 10), 0)
    previous, amount = 0, INITIAL * 3 + 7
    issued = 0
    for step in range(1, POOL_ROUNDS + 1):
        vested = amount * step // POOL_ROUNDS
        issued += vested - previous
        previous = vested
    assert issued == amount
    return {'scenarios': results, 'initial_guardian_vote_money_delivery_atoms': initial_70_30,
            'linear_recycle': {'rounds': POOL_ROUNDS, 'total': issued, 'first': amount // POOL_ROUNDS,
                               'undelivered_remains_in_pool': True}}


def sybil(seed):
    rng = Random(seed)
    result = []
    for aliases in (1, 10, 100, 1500, 10_000):
        # Capacity below means demonstrated unique demand. Grouped identities share one selection entry.
        for name, entries, capacity in [('shared_cache_hidden', aliases, 1), ('known_linkage', 1, 1),
                                        ('shared_wallet_alone', aliases, 1), ('parallel_maturity', aliases, 1),
                                        ('cooperating_controllers', aliases, 1),
                                        ('useful_extra_hardware', aliases, min(aliases, 100))]:
            total_draws, observed_awards, delivered = 0, 0, 0
            for _ in range(400):
                own = sum(i < entries for i in rng.sample(range(1000 + entries), 100))
                total_draws += own
                observed_awards += own  # clean guessed results can account for all observation receipts
                delivered += min(own, capacity)
            result.append({'aliases': aliases, 'strategy': name, 'eligible_entries_assumed': entries,
                           'verified_capacity_assumed': capacity, 'naive_share': aliases / (1000 + aliases),
                           'sampled_share': observed_awards / 40_000, 'selection_count': total_draws,
                           'useful_unique_deliveries': delivered, 'non_additional_assignments': total_draws - delivered,
                           'actual_audit_pay_atoms': 0, 'extra_guardian_seats_active_profile': 0})
    return result


def incentives():
    # Normalized test atoms per round. No market prices or assumed enforceable penalties.
    return [{'task_pay': pay, 'honest_cost': honest, 'reuse_cost': reuse,
             'proof_probability': p, 'effective_reserve_at_risk': 0,
             'enforceable_future_loss': 0,
             'reuse_advantage': (1 - p) * pay - reuse - (pay - honest)}
            for pay in (0, 100) for honest in (10, 100) for reuse in (0, 5)
            for p in (0.0, float(detection(100, 5, 10)), 1.0)]


def membership():
    models = []
    for old, new in zip(SIZES, SIZES[1:]):
        old_q = (2 * old) // 3 + 1
        new_q = (2 * new) // 3 + 1
        models.append({'before': old, 'after': new, 'old_flat': old_q, 'new_flat': new_q,
                       'min_flat_intersection_if_all_old_retained': max(0, old_q + new_q - new),
                       'automatic_activation': False, 'regional_geometry': 'requires certified evidence'})
    # Bounded transition abstraction. READY signs registry only; it sets no coin lock.
    # Each boolean switch denotes a durable transfer gate, not a purported implementation.
    cases = []
    for old_commits in (False, True):
        for barrier in (False, True):
            for import_decision in (False, True):
                for old_after_boundary in (False, True):
                    old_final = old_commits or old_after_boundary and not barrier
                    new_accepts_other = not (import_decision and old_commits)
                    cases.append({'old_commit_before_cut': old_commits, 'old_closed_at_cut': barrier,
                                  'new_imports_old_decisions': import_decision,
                                  'old_commit_attempt_after_cut': old_after_boundary,
                                  'conflict_possible': old_final and new_accepts_other})
    assert any(c['conflict_possible'] for c in cases)
    assert not any(c['conflict_possible'] for c in cases if c['old_closed_at_cut'] and c['new_imports_old_decisions'])
    return {'growth_every_certified_rounds': 8640, 'stages': models, 'bounded_coin_cases': cases}


def coverage(seed):
    rng = Random(seed)
    rows = list(range(1000))
    rng.shuffle(rows)
    groups = [rows[i:i + 100] for i in range(0, len(rows), 100)]
    anomalies = set(rng.sample(rows, 10))
    scenarios = []
    for ratio in (0, 5, 10, 20, 50):
        work = [g + groups[(i + 1) % len(groups)][:ratio] for i, g in enumerate(groups)]
        counts = {k: 0 for k in rows}
        for group in work:
            for k in group:
                counts[k] += 1
        scenarios.append({'target_percent': ratio, 'total_checks': sum(counts.values()),
                          'unique_rows': len(counts), 'redundant_checks': sum(c - 1 for c in counts.values()),
                          'independent_rechecks_of_fixture_errors': sum(counts[k] - 1 for k in anomalies)})
    return scenarios


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--seed', type=int, default=SEED)
    parser.add_argument('--trials', type=int, default=5000)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    result = {'seed': args.seed, 'sampling': sampling(args.seed, args.trials), 'coverage': coverage(args.seed),
              'economics': payout_model(), 'sybil': sybil(args.seed), 'incentives': incentives(),
              'membership': membership()}
    args.output.write_text(json.dumps(result, indent=2, sort_keys=True) + '\n')
    print(f'{len(result["economics"]["scenarios"])} economic scenarios, '
          f'{len(result["sybil"])} operator scenarios, {args.trials} trials per sampling case')


if __name__ == '__main__':
    main()
