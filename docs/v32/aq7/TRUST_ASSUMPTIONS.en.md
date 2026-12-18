# Trust assumptions

*English version of [TRUST_ASSUMPTIONS.md](TRUST_ASSUMPTIONS.md). If the two differ, the German file is the reference.*

| No. | Assumption | Needed for | Verifiable? |
|---|---|---|---|
| A1 | Fewer than 2T − N seats are Byzantine | safety (no contradictory finality) | no; in the 30-year model only with a probability |
| A2 | The seven regions are independent (operators, network, jurisdiction) | usefulness of the regional overlap | only partially (self-declaration, measurements) |
| A3 | Failures per seat are at most weakly correlated (ρ ≲ 0.001 at 25 %) | sizing | no; at ρ = 0.01 no size suffices |
| A4 | Partial synchrony of the network | liveness | lab yes, WAN no |
| A5 | ML-DSA-65 and ML-KEM-768 are secure, the implementation (OpenSSL) is correct | everything | external |
| A6 | The verifiers of a bandwidth probe are mostly honest | PoCC bandwidth | no |
| A7 | The beacon for the lottery is unpredictable and cannot be influenced | seat allocation | partially |
| A8 | An attacker does not own a large part of the qualified capacity | economic security | no (lower bound €0) |
| A9 | Guardians keep their sign-once journal on durable storage | no double signing after a crash | tested locally |

There is no central identity check, no permanent founder rights, no vote weight from OMT and
no emergency authority. The 46 % reserve is deferred compensation and never stake.
