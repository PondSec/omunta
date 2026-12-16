"""Post-emission economics across every halving epoch (model).

Fixed facts (core/params.py): 20 OMT per 300 s slot initially, halving every
420,420 slots (about 4.0 years), 8 decimals, maximum supply
16,816,799.94534540 OMT, no premine, no burning. The last non-zero reward
is in epoch 30; from epoch 31 on emission is exactly zero.

What the model answers: how large is the operating budget emission provides
in each epoch, and how much has to come from *transfers of existing coins*
(transaction fees, customer-funded services, data recovery, availability
contracts, recycling of confiscated reserves) to keep the same nominal OMT
budget, without any new issuance. No fiat price is assumed or promised;
costs in fiat appear only as an explicit, replaceable input in
``break_even`` and are always reported as assumptions.
"""
from __future__ import annotations

from ..core import params as P, rewards

YEAR = 365.25 * 86400
SLOTS_PER_YEAR = YEAR / P.ROUND_SECONDS


def epoch_rows(guardians: int = 16, tasks: int = 4, model: str = "weighted", weight: int = 20, floor: int = 40,
               fee_share_full_percent: int = 0) -> list:
    rows, supply = [], 0
    for k in range(P.INITIAL_REWARD.bit_length() + 1):
        per_slot = P.reward(k * P.HALVING_INTERVAL)
        g, f = (rewards.budgets(per_slot, guardians, tasks, model, weight, floor) if per_slot else (0, 0))
        supply += per_slot * P.HALVING_INTERVAL
        rows.append({"epoch": k, "start_year": round(k * P.HALVING_INTERVAL / SLOTS_PER_YEAR, 2),
                     "reward_per_slot_atoms": per_slot, "guardian_per_slot_atoms": g, "full_per_slot_atoms": f,
                     "emission_per_year_omt": round(per_slot * SLOTS_PER_YEAR / P.ATOMS, 2),
                     "cumulative_supply_atoms": supply})
    assert supply == P.MAX_SUPPLY_ATOMS
    return rows


def replacement(budget_per_year_omt: float, fee_per_tx_omt: float) -> dict:
    """Transactions per day whose fees transfer the same nominal budget."""
    per_day = budget_per_year_omt / 365.25
    return {"budget_per_year_omt": round(budget_per_year_omt, 2), "fee_per_tx_omt": fee_per_tx_omt,
            "tx_per_day": round(per_day / fee_per_tx_omt), "share_of_max_supply_per_year":
            round(budget_per_year_omt / (P.MAX_SUPPLY_ATOMS / P.ATOMS), 6)}


def operate(epoch: int, *, guardians: int, full_nodes: int, tasks: int, tx_per_day: float, fee_per_tx: float,
            service_omunta_per_day: float, recycle_pool_omt: float, fee_share_full_percent: int = 0) -> dict:
    """Yearly OMT income per guardian and per Full Node in one epoch.

    Fees: today all absorbed fees go to guardian seats. ``fee_share_full_percent``
    models an experimental profile that routes part of the fees to Full Nodes
    that delivered assigned work (not in any runtime profile).
    Services: customer-funded contracts pay the providers that delivered.
    Recycling: capped at 20 OMT per round and limited to the confiscated pool;
    a pool of zero contributes nothing (penalties are not a business model)."""
    per_slot = P.reward(epoch * P.HALVING_INTERVAL)
    g, f = rewards.budgets(per_slot, guardians, tasks, "weighted", 20, 40) if per_slot else (0, 0)
    fees = tx_per_day * fee_per_tx * 365.25
    fee_full = fees * fee_share_full_percent / 100
    recycle = min(recycle_pool_omt, P.RECYCLE_CAP_PER_ROUND / P.ATOMS * SLOTS_PER_YEAR)
    guardian_year = (g * SLOTS_PER_YEAR / P.ATOMS + fees - fee_full + recycle) / guardians
    full_year = (f * SLOTS_PER_YEAR / P.ATOMS + fee_full + service_omunta_per_day * 365.25) / max(1, full_nodes)
    return {"epoch": epoch, "emission": per_slot > 0, "guardian_omunta_per_year": round(guardian_year, 4),
            "full_node_omunta_per_year": round(full_year, 4), "fees_omunta_per_year": round(fees, 2),
            "recycled_omunta_per_year": round(recycle, 2), "new_issuance": per_slot > 0}


def break_even(cost_per_node_year_fiat: float, price_fiat_per_omt: float, nodes: int, fee_per_tx: float) -> dict:
    """ASSUMPTION-DRIVEN: transactions per day that cover a stated fiat cost at a stated price."""
    need_omt = cost_per_node_year_fiat * nodes / price_fiat_per_omt
    return {"assumed_cost_per_node_year": cost_per_node_year_fiat, "assumed_price": price_fiat_per_omt,
            "nodes": nodes, "required_omunta_per_year": round(need_omt, 2),
            "tx_per_day_at_fee": round(need_omt / 365.25 / fee_per_tx), "fee_per_tx": fee_per_tx,
            "note": "inputs are assumptions, not forecasts or price expectations"}
