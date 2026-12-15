---- MODULE MC_34_byz5 ----
EXTENDS DualFloorCommit
MCSeats == {"r0g0", "r0g1", "r0g2", "r1g0", "r1g1", "r1g2", "r1g3"}
MCRegions == {"r0", "r1"}
MCRegion == [s \in MCSeats |-> CASE "r0g0" = s -> "r0" [] "r0g1" = s -> "r0" [] "r0g2" = s -> "r0" [] "r1g0" = s -> "r1" [] "r1g1" = s -> "r1" [] "r1g2" = s -> "r1" [] "r1g3" = s -> "r1"]
MCLocal == [r \in MCRegions |-> CASE "r0" = r -> 3 [] "r1" = r -> 3]
MCByz == {"r0g0", "r0g1", "r0g2", "r1g2", "r1g3"}
====
