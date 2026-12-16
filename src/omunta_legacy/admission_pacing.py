"""Research-only bounded membership churn and admission-only delay model.

An authenticated finalized emission counter is an EXTERNAL input. This is not
an authorization method, a wall-clock, or protection against copied old keys.
No changes to the existing v12 ledger or hybrid signed transition format.
"""
from dataclasses import dataclass
from . import regional_quorum as arq
from .codec import integer, require


@dataclass(frozen=True)
class Pace:
    spacing_rounds: int = 288
    max_changes: int = 1
    def __post_init__(self):
        require(integer(self.spacing_rounds,1,1_000_000) and integer(self.max_changes,1,arq.MAX_KEYS),'pace limits')


def _index(p):
    require(type(p) is arq.Policy,'authenticated policy required')
    return {k:name for k,(name,pk) in p.index.items()}


def audit_transition(current,successor,*,last_certified_round,verified_round,pace=Pace()):
    """Advisory pace gate; counters MUST come from a verified monetary history.

    New keys, removals and reassignment to other region labels consume the
    same finite budget. Replacements count once. Unused budgets do not accrue.
    No exception based on a claimed failure/timeout. Threshold-only proposals
    need a separate explicit governance/security review, not a bypass here.
    """
    require(type(pace) is Pace and integer(last_certified_round) and integer(verified_round),'pace context')
    a,b=_index(current),_index(successor)
    require(successor.epoch==current.epoch+1,'successor epoch')
    added=set(b)-set(a); removed=set(a)-set(b); moved={k for k in a.keys()&b.keys() if a[k]!=b[k]}
    cost=max(len(added),len(removed))+len(moved)
    reasons=[]
    if verified_round<last_certified_round+pace.spacing_rounds:reasons.append('cooldown not elapsed on authenticated emission counter')
    if not 0<cost<=pace.max_changes:reasons.append('zero changes or churn budget exceeded')
    if successor.faults!=(len(successor.regions)-1)//3 or any(r.faults!=(len(r.keys)-1)//3 for r in successor.regions):
        reasons.append('noncanonical threshold: separate policy review required')
    return {'meets_pacing_gate':not reasons,'reasons':reasons,'added':len(added),'removed':len(removed),'moved':len(moved),'charged_changes':cost,
            'admission_authorized':False,'authenticated_counter_required':True}


def entry_only_delay(target_bad_keys,already_bad_keys,pace=Pace()):
    """Earliest permitted progress from last change, for a FIXED policy shape.

    Assumes no current-key compromise, no bribery, no compromised historical
    signatures, no threshold/region change, and every new entry malicious.
    Counts finalized rounds, not guaranteed elapsed real time. If current
    authorized keys are compromised, the delay for that attack can be zero.
    """
    require(type(pace) is Pace and integer(target_bad_keys,1,100_000) and integer(already_bad_keys,0,100_000),'entry counts')
    need=max(0,target_bad_keys-already_bad_keys)
    windows=(need+pace.max_changes-1)//pace.max_changes
    return {'new_bad_keys_needed':need,'minimum_cooldown_windows':windows,
            'minimum_finalized_rounds':windows*pace.spacing_rounds,
            'conditional_entry_only':True,'existing_key_compromise_delay_guaranteed':False}
