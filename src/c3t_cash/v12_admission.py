"""C3T v12: opt-in, publicly verifiable, rate-limited mint roster admission.
Direct signed endorsements are the length-one special case of TAP. They count
fixed roster seats, not keys supplied by applicants or P2P connectivity.
This does NOT prove independent human operators or permissionless membership.
"""
from .codec import fields, require, integer, hexstr
from . import pq

NETWORK = 'research-v12-admission'
# One replacement per 288 finalized emission rounds (nominally one day).
# This is a progress counter, not a trusted wall-clock assertion.
COOLDOWN = 288


def _ledger():
    from . import v11_ledger as L
    return L


def genesis(roster, payouts, **kwargs):
    L = _ledger()
    g = L.genesis(roster, payouts, **kwargs)
    g['network'] = NETWORK
    L.validate_genesis(g, L.digest(g))
    return g


def unsigned(core):
    return {k: v for k, v in core.items() if k != 'admission'}


def application_message(core, role):
    L = _ledger()
    return L.dm('v12-admission-application', role, L.digest(unsigned(core)))


def sponsor_message(core, application, slot):
    L = _ledger()
    # Bind the exact candidate and payout proofs to the requested parent and seat.
    return L.dm('v12-admission-sponsor', L.digest(unsigned(core)),
                L.digest(application), slot)


def key_tag(key):
    return _ledger().digest(_ledger().dm('v12-ever-authorized-key', key))


def initial_key_tags(config):
    return sorted(key_tag(k) for k in config['roster'] + config['payouts'])


def next_key_tags(state, core):
    i = replacement(state, core)
    return sorted(state['used_key_tags'] + [key_tag(core['next'][k][i]) for k in ('roster','payouts')])


def replacement(state, core):
    """Returns a single replaced slot; all other seat/payout pairs stay unchanged."""
    L = _ledger()
    old = state['config']; new = core['next']; n = len(old['roster'])
    require(L.config_ok(new, 'mint') and len(new['roster']) == n,
            'v12 fixed roster size')
    diff = [i for i in range(n) if old['roster'][i] != new['roster'][i]]
    require(len(diff) == 1, 'v12 exactly one seat replacement')
    i = diff[0]
    require(new['roster'][i] not in old['roster'] and
            new['roster'][i] not in old['payouts'] and
            new['payouts'][i] not in old['payouts'] and
            new['payouts'][i] not in old['roster'], 'v12 fresh seat and payout keys')
    require(not {key_tag(new['roster'][i]), key_tag(new['payouts'][i])} & set(state['used_key_tags']),
            'v12 previously authorized key reuse')
    require(all(new['payouts'][j] == old['payouts'][j] for j in range(n) if j != i),
            'v12 unchanged seats retain payouts')
    return i


def make_application(pin, state, slot, candidate, payout, *, salt=None):
    """Anybody can construct an application locally; no sponsor required here."""
    L = _ledger()
    require(state['kind'] == 'mint' and integer(slot, 0, len(state['config']['roster'])-1),
            'v12 application seat')
    cfg = {k: list(v) for k, v in state['config'].items()}
    cfg['roster'][slot] = candidate; cfg['payouts'][slot] = payout
    core = L.make_core(pin, state, 'rotate', next_config=cfg, salt=salt)
    replacement(state, core)
    return core


def prove_application(core, candidate_secret, payout_secret):
    return {'candidate': pq.sign(candidate_secret, application_message(core, 'candidate')),
            'payout': pq.sign(payout_secret, application_message(core, 'payout'))}


def endorse(core, application, slot, sponsor_secret):
    """An endorsement is a voluntary trust assertion, not a proof of independence."""
    return pq.sign(sponsor_secret, sponsor_message(core, application, slot))


def attach(core, application, sponsors):
    return {**unsigned(core), 'admission': {'application': dict(application), 'sponsors': dict(sponsors)}}


def verify(state, core):
    L = _ledger()
    require(state['kind'] == 'mint', 'v12 mint admission only')
    require(integer(state.get('last_rotation_epoch')) and
            state['epoch'] - state['last_rotation_epoch'] >= COOLDOWN,
            'v12 rotation cooldown')
    i = replacement(state, core)
    a = core.get('admission'); require(fields(a, 'application sponsors'), 'v12 admission proof required')
    app = a['application']; require(fields(app, 'candidate payout'), 'v12 application proof')
    require(pq.verify(core['next']['roster'][i], application_message(core, 'candidate'), app['candidate']),
            'v12 candidate possession proof')
    require(pq.verify(core['next']['payouts'][i], application_message(core, 'payout'), app['payout']),
            'v12 payout possession proof')
    roots = state['config']['roster']; sponsors = a['sponsors']; slots = {str(j) for j in range(len(roots))}
    require(type(sponsors) is dict and L.quorum(len(roots)) <= len(sponsors) <= len(roots) and set(sponsors) <= slots,
            'v12 sponsor quorum')
    f = L.fault_budget(len(roots))
    mature = sum(state['seat_since'][int(j)] == 0 or state['epoch'] - state['seat_since'][int(j)] >= 2 * f * COOLDOWN for j in sponsors)
    require(mature >= f + 1, 'v12 insufficient mature sponsors')
    for j, sig in sponsors.items():
        require(pq.verify(roots[int(j)], sponsor_message(core, app, j), sig), 'v12 invalid sponsor')
    return True


def make_migration(ledger, state, registry_ref, *, salt=None):
    """Migrate an old coin to an already certified, newer mint roster.

    This is not a new admission or an ownerless administrative transfer.
    The old coin roster, owner, and destination readiness still authorize it.
    """
    L = _ledger()
    require(is_enabled(ledger.g) and state['kind'] == 'coin', 'v12 migration scope')
    require(registry_ref in ledger.registry, 'v12 unknown registry reference')
    r = ledger.registry[registry_ref]
    core = L.make_core(ledger.pin, state, 'rotate', next_config={k:list(v) for k,v in r['config'].items()}, salt=salt)
    core['registry_ref'] = registry_ref
    verify_migration(state, core, ledger.registry)
    return core


def verify_migration(state, core, registry):
    ref = core.get('registry_ref')
    require(state['kind'] == 'coin' and hexstr(ref,64) and registry is not None and ref in registry,
            'v12 unknown registry reference')
    target = registry[ref]
    require(target['version'] > state['registry_version'], 'v12 registry rollback or repeat')
    require(core['next'] == target['config'], 'v12 migration target differs from authorized roster')
    return target


def is_enabled(g):
    return g.get('network') == NETWORK
