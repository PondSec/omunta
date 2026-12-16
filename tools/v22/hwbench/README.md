# Hardware benchmark package (v0.22)

Reproducible measurements for Raspberry Pi Zero 2 W, Raspberry Pi 4, Raspberry
Pi 5, Intel i5-9500 and any Linux ARM64 or AMD64 machine.

Every report states **what kind of machine produced it**: `physical`,
`virtual-machine`, `container` or `emulated`. The detection is automatic
(systemd-detect-virt, /.dockerenv, cgroup, cpuinfo) and can only be made
*more* conservative by hand (`--kind`). A container or emulator result is
never a hardware result.

```sh
# on the target, inside a checkout of this repository
sh tools/v22/hwbench/install.sh            # venv + package, offline if ./wheels exists
. .venv-bench/bin/activate
python tools/v22/hwbench/bench.py --minutes 10 --output hw-$(hostname).json
python tools/v22/hwbench/bench.py --quick --output quick.json   # ~2 minutes, Pi Zero 2 W friendly
```

Measured: platform and kernel, CPU model and count, RAM, free disk, Python
and OpenSSL provider, the exact imported omunta version plus a SHA3 over its
source files, ML-DSA-65 sign and verify rates, SHA3 throughput, SQLite
durable-commit latency (synchronous=FULL, the signer's mode), compact storage
codec speed, and a local 4 guardian + 1 Full Node network: steps reached,
per-process RSS and CPU, disk growth and kernel write bytes, plus the time a
fresh Full Node needs to synchronise the history produced so far.

The package never installs system packages, never opens router ports and
never touches existing data directories. It writes only to a new temporary
directory and the report file.
