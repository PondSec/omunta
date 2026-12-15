# Wallet and payouts

The node starts without a wallet. `guardian.key`, `payout.key` and `p2p.key` remain separate. A checksummed receiving address is authorized in a local signed policy bound to chain, operator, destination and monotonic policy nonce. Editing TOML cannot install a policy. `c3t payout sign-policy` requires an explicit matching fingerprint. `c3t payout install-policy` uses the private local admin socket. The existing manual `c3t guardian claim` supports an explicit operator ID for registered Full Nodes.

Use the following defaults.

```toml
[rewards]
payout_address = ""
auto_claim = false
minimum_payout = "10.00000000"
payout_interval_hours = 24
claim_on_maturity = false
```

A local SQLite journal stores the exact signed pending claim before transmission. The node checks the certified nonce before retry, records the certified registry step and distinguishes a competing confirmed claim. With simultaneous schedule and maturity triggers it creates a single claim. Changing the pinned destination waits for pending reconciliation. The local claim schedule uses wall time for initiation, while consensus alone decides finality. A compromised online payout key can authorize manual spends of available credit. An offline operator can keep the payout key out of the node and use manual claims. Fully integrated offline signing and operator management in the browser remain open.

The wallet verifies exact Refund Coin owner, amount, ID and input context. It deduplicates rows, distinguishes stale and inconsistent data and keeps verified spend knowledge across restarts. QR imports populate the recipient field locally and remain subject to the same payment confirmation. Wallet session tokens are read from their protected files. They are kept out of startup logs.
