"""Objective same-view equivocation evidence; never a proof of operator independence.

Does not slash funds or silently modify historical committees. Evidence can inform a
future quorum-certified replacement. A vote in a different view is not by itself fraud.
"""
from . import pq
from .codec import fields, integer, hexstr, require
from .v11_ledger import PHASES, MAX_VIEW, vote_msg, digest, dm, qc_ok, value

def verify_equivocation(pin, state, evidence):
    require(fields(evidence,'slot phase view first second'),'evidence fields')
    keys=state['config']['roster']; slot=evidence['slot']; phase=evidence['phase']; view=evidence['view']
    require(integer(slot,0,len(keys)-1) and phase in PHASES and integer(view,0,MAX_VIEW),'evidence context')
    a,b=evidence['first'],evidence['second']
    for x in (a,b):
        require(fields(x,'value sig') and hexstr(x['value'],64) and pq.verify(keys[slot],vote_msg(pin,state['id'],phase,view,x['value']),x['sig']),'invalid evidence signature')
    require(a['value']!=b['value'],'not equivocation')
    return digest(dm('equivocation',pin,state['id'],slot,phase,view,*sorted([a['value'],b['value']])))


def participation(pin,state,record):
    # A verified signer contributed a valid signature. Missing from this
    # particular certificate does NOT prove absence, offline state or fraud.
    b=record['body']; require(b['core']['input']==state['id'] and qc_ok(record['commit'],state,pin,'commit',value(b['core'])),'invalid participation receipt')
    slots=set(record['commit']['sigs']); n=len(state['config']['roster'])
    return {'verified_slots':[i for i in range(n) if str(i) in slots],'unobserved_slots':[i for i in range(n) if str(i) not in slots]}
