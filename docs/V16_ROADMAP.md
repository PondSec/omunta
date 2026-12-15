# v0.16 research decisions and gates

Project constraints: ordinary PCs/servers, no mandatory PoW, PoS, reserved storage, HSM or TPM. No central license or identity server. Monetary rules unchanged. Optimize practical attack resistance; never claim universal security without assumptions.

| Gate | State | Next acceptance criterion |
|---|---|---|
| V16-001 certificate safety | Conditional theorem; signed dual-floor experiment | Keep explicit safety AND availability tradeoff. Integrate with full ledger and prove safe lock transfer/view change before use. |
| V16-002 correlated failure audit | Local optimizer and independent oracle tested | Produce empirically justified dependency scenarios, validate against hidden shared control and common software distribution; run pessimistic sensitivity analyses. Model cost is not actual cost. |
| V16-003 adaptive growth | Advisory model gate and bounded churn tested | Design canonical agreed registry, cap new seats and reassignment across authenticated emission rounds, integrate RIOC and both cost gates without candidate self-report. Avoid permanent incumbent cartel; independence assumption remains unresolved. |
| V16-004 accountability | Same-parent signed evidence verification | Distribute independently verifiable evidence, prove prospective removal and successor readiness under Byzantine faults; never lower thresholds or retroactively confiscate. Separate owner from stolen-key attacks. |
| V16-005 economic deterrence | Nominal reward exposure and comparison model | Justify cost estimates, fee model, participation/availability incentives, prospective exclusion efficacy and opportunity costs; show sustainable security budget against plausible gains and sabotage. No guaranteed attacker loss yet. |
| V16-006 network scalability | Certificate byte/roster bounds calculated | Design bounded proof exchange and scalable finality with ordinary hardware; test 100+ independently hosted nodes and adversarial WAN partitions. The 90601-key arithmetic case is not supported by the native signer. |
| V16-007 historical security | OPEN | Handle long-range compromise and offline clients with explicitly defined trust anchors/assumptions; prove safe recovery against full snapshot rollback. |
| V16-008 permissionless admission | OPEN | Meaningfully constrain new effective control domains without disguising an incumbent gate as objective independence; describe honest assumptions explicitly. |
| V16-009 quantum and privacy | OPEN end to end | Existing ML-DSA/ML-KEM are primitives. Audit all crypto, implement and independently verify private transaction validity and supply conservation. |
| V16-010 mainnet | BLOCKED | No real funds; complete protocol verification, multi-input atomicity, public network hardening, data availability, independent security review and reproducible adversarial testnets. |

Suggested next experiment: independently operated research nodes, documented control domains with permission to disclose them, multiple software implementations and isolation of admin, signing and networking privileges. Record fault domains separately for confidentiality/integrity vs availability. Don't collect private identity data unnecessarily. Simulate coordinated loss of each shared service and measure actual recovery, not just votes. The configured v12/v15 research genesis is not a public monetary launch. All code added in v16 is isolated and does not change the currency rules.
