---- MODULE MC_4_byz1_nojournal ----
EXTENDS DualFloorCommit
MCSeats == {"r0g0", "r0g1", "r0g2", "r0g3"}
MCRegions == {"r0"}
MCRegion == [s \in MCSeats |-> CASE "r0g0" = s -> "r0" [] "r0g1" = s -> "r0" [] "r0g2" = s -> "r0" [] "r0g3" = s -> "r0"]
MCLocal == [r \in MCRegions |-> CASE "r0" = r -> 3]
MCByz == {"r0g3"}
====
