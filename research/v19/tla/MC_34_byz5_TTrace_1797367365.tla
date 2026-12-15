---- MODULE MC_34_byz5_TTrace_1797367365 ----
EXTENDS Sequences, MC_34_byz5_TEConstants, TLCExt, MC_34_byz5, Toolbox, Naturals, TLC

_expression ==
    LET MC_34_byz5_TEExpression == INSTANCE MC_34_byz5_TEExpression
    IN MC_34_byz5_TEExpression!expression
----

_trace ==
    LET MC_34_byz5_TETrace == INSTANCE MC_34_byz5_TETrace
    IN MC_34_byz5_TETrace!trace
----

_inv ==
    ~(
        TLCGet("level") = Len(_TETrace)
        /\
        votes = ({<<"r1g0", 0, "prepare", va>>, <<"r1g0", 0, "commit", va>>, <<"r1g1", 0, "prepare", vb>>, <<"r1g1", 0, "commit", vb>>})
    )
----

_init ==
    /\ votes = _TETrace[1].votes
----

_next ==
    /\ \E i,j \in DOMAIN _TETrace:
        /\ \/ /\ j = i + 1
              /\ i = TLCGet("level")
        /\ votes  = _TETrace[i].votes
        /\ votes' = _TETrace[j].votes

\* Uncomment the ASSUME below to write the states of the error trace
\* to the given file in Json format. Note that you can pass any tuple
\* to `JsonSerialize`. For example, a sub-sequence of _TETrace.
    \* ASSUME
    \*     LET J == INSTANCE Json
    \*         IN J!JsonSerialize("MC_34_byz5_TTrace_1797367365.json", _TETrace)

=============================================================================

 Note that you can extract this module `MC_34_byz5_TEExpression`
  to a dedicated file to reuse `expression` (the module in the 
  dedicated `MC_34_byz5_TEExpression.tla` file takes precedence 
  over the module `MC_34_byz5_TEExpression` below).

---- MODULE MC_34_byz5_TEExpression ----
EXTENDS Sequences, MC_34_byz5_TEConstants, TLCExt, MC_34_byz5, Toolbox, Naturals, TLC

expression == 
    [
        \* To hide variables of the `MC_34_byz5` spec from the error trace,
        \* remove the variables below.  The trace will be written in the order
        \* of the fields of this record.
        votes |-> votes
        
        \* Put additional constant-, state-, and action-level expressions here:
        \* ,_stateNumber |-> _TEPosition
        \* ,_votesUnchanged |-> votes = votes'
        
        \* Format the `votes` variable as Json value.
        \* ,_votesJson |->
        \*     LET J == INSTANCE Json
        \*     IN J!ToJson(votes)
        
        \* Lastly, you may build expressions over arbitrary sets of states by
        \* leveraging the _TETrace operator.  For example, this is how to
        \* count the number of times a spec variable changed up to the current
        \* state in the trace.
        \* ,_votesModCount |->
        \*     LET F[s \in DOMAIN _TETrace] ==
        \*         IF s = 1 THEN 0
        \*         ELSE IF _TETrace[s].votes # _TETrace[s-1].votes
        \*             THEN 1 + F[s-1] ELSE F[s-1]
        \*     IN F[_TEPosition - 1]
    ]

=============================================================================



Parsing and semantic processing can take forever if the trace below is long.
 In this case, it is advised to uncomment the module below to deserialize the
 trace from a generated binary file.

\*
\*---- MODULE MC_34_byz5_TETrace ----
\*EXTENDS IOUtils, MC_34_byz5_TEConstants, MC_34_byz5, TLC
\*
\*trace == IODeserialize("MC_34_byz5_TTrace_1797367365.bin", TRUE)
\*
\*=============================================================================
\*

---- MODULE MC_34_byz5_TETrace ----
EXTENDS MC_34_byz5_TEConstants, MC_34_byz5, TLC

trace == 
    <<
    ([votes |-> {}]),
    ([votes |-> {<<"r1g0", 0, "prepare", va>>}]),
    ([votes |-> {<<"r1g0", 0, "prepare", va>>, <<"r1g0", 0, "commit", va>>}]),
    ([votes |-> {<<"r1g0", 0, "prepare", va>>, <<"r1g0", 0, "commit", va>>, <<"r1g1", 0, "prepare", vb>>}]),
    ([votes |-> {<<"r1g0", 0, "prepare", va>>, <<"r1g0", 0, "commit", va>>, <<"r1g1", 0, "prepare", vb>>, <<"r1g1", 0, "commit", vb>>}])
    >>
----


=============================================================================

---- MODULE MC_34_byz5_TEConstants ----
EXTENDS MC_34_byz5

CONSTANTS va, vb

=============================================================================

---- CONFIG MC_34_byz5_TTrace_1797367365 ----
CONSTANTS
    Seats <- MCSeats
    Regions <- MCRegions
    Region <- MCRegion
    Local <- MCLocal
    Byz <- MCByz
    Flat = 5
    RegionFloor = 2
    Values = { va , vb }
    Views = { 0 , 1 }
    CommitOnce = TRUE
    vb = vb
    va = va

INVARIANT
    _inv

CHECK_DEADLOCK
    \* CHECK_DEADLOCK off because of PROPERTY or INVARIANT above.
    FALSE

INIT
    _init

NEXT
    _next

CONSTANT
    _TETrace <- _trace

ALIAS
    _expression
=============================================================================
\* Generated on Tue Dec 15 20:42:46 UTC 2026