"""Integer monetary policy. No market-price oracle, no pre-mine."""
from .codec import integer, require
ATOMS=100_000_000
INITIAL=20*ATOMS
HALVING=420_420
ROUND_SECONDS=300

def reward(epoch,initial=INITIAL,halving=HALVING):
    require(integer(epoch) and integer(initial,1) and integer(halving,1),'bad monetary parameters')
    return initial >> min(epoch//halving,initial.bit_length())

def cap(initial=INITIAL,halving=HALVING):
    require(integer(initial,1) and integer(halving,1),'bad monetary parameters')
    n=halving*sum(initial>>k for k in range(initial.bit_length()))
    require(integer(n),'supply exceeds int64'); return n

def allocation(epoch,initial=INITIAL,halving=HALVING):
    base,rem=divmod(reward(epoch,initial,halving),7)
    return [base+int((i-epoch)%7<rem) for i in range(7)]
