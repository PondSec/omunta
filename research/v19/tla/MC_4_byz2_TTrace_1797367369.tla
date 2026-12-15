---- MODULE MC_4_byz2_TTrace_1797367369 ----
EXTENDS Sequences, TLCExt, MC_4_byz2_TEConstants, Toolbox, Naturals, TLC, MC_4_byz2

_expression ==
    LET MC_4_byz2_TEExpression == INSTANCE MC_4_byz2_TEExpression
    IN MC_4_byz2_TEExpression!expression
----

_trace ==
    LET MC_4_byz2_TETrace == INSTANCE MC_4_byz2_TETrace
    IN MC_4_byz2_TETrace!trace
----

_inv ==
    ~(
        TLCGet("level") = Len(_TETrace)
        /\
        votes = ({<<"r0g0", 0, "prepare", va>>, <<"r0g0", 0, "commit", vb>>, <<"r0g1", 0, "prepare", vb>>, <<"r0g1", 0, "commit", va>>})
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
    \*         IN J!JsonSerialize("MC_4_byz2_TTrace_1797367369.json", _TETrace)

=============================================================================

 Note that you can extract this module `MC_4_byz2_TEExpression`
  to a dedicated file to reuse `expression` (the module in the 
  dedicated `MC_4_byz2_TEExpression.tla` file takes precedence 
  over the module `MC_4_byz2_TEExpression` below).

---- MODULE MC_4_byz2_TEExpression ----
EXTENDS Sequences, TLCExt, MC_4_byz2_TEConstants, Toolbox, Naturals, TLC, MC_4_byz2

expression == 
    [
        \* To hide variables of the `MC_4_byz2` spec from the error trace,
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
\*---- MODULE MC_4_byz2_TETrace ----
\*EXTENDS IOUtils, MC_4_byz2_TEConstants, TLC, MC_4_byz2
\*
\*trace == IODeserialize("MC_4_byz2_TTrace_1797367369.bin", TRUE)
\*
\*=============================================================================
\*

---- MODULE MC_4_byz2_TETrace ----
EXTENDS MC_4_byz2_TEConstants, TLC, MC_4_byz2

trace == 
    <<
    ([votes |-> {}]),
    ([votes |-> {<<"r0g0", 0, "prepare", va>>}]),
    ([votes |-> {<<"r0g0", 0, "prepare", va>>, <<"r0g1", 0, "commit", va>>}]),
    ([votes |-> {<<"r0g0", 0, "prepare", va>>, <<"r0g1", 0, "prepare", vb>>, <<"r0g1", 0, "commit", va>>}]),
    ([votes |-> {<<"r0g0", 0, "prepare", va>>, <<"r0g0", 0, "commit", vb>>, <<"r0g1", 0, "prepare", vb>>, <<"r0g1", 0, "commit", va>>}])
    >>
----


=============================================================================

---- MODULE MC_4_byz2_TEConstants ----
EXTENDS MC_4_byz2

CONSTANTS va, vb

=============================================================================

---- CONFIG MC_4_byz2_TTrace_1797367369 ----
CONSTANTS
    Seats <- MCSeats
    Regions <- MCRegions
    Region <- MCRegion
    Local <- MCLocal
    Byz <- MCByz
    Flat = 3
    RegionFloor = 1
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
\* Generated on Tue Dec 15 20:42:49 UTC 2026