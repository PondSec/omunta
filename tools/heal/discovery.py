"""Model only. Independent links, no queue interaction. Seed fixed."""

import itertools, json, random, statistics
from omunta.heal.routes import shortest

rng = random.Random(137)
for mismatch in [0, 0.25, 1]:
    result = {name: [] for name in ["serial", "parallel", "parallel_spf", "race_both"]}
    for lost in itertools.combinations(range(7), 2):
        for run in range(100):
            graph = {"local": {}}
            times = {}
            for r in range(7):
                if r in lost:
                    continue
                region = str(r)
                base = rng.randint(10, 110)
                graph["local"][region] = base
                graph[region] = {}
                delays = rng.sample(range(3, 121), 2)
                hints = delays[::-1] if rng.random() < mismatch else delays
                for j in [0, 1]:
                    target = (r, j)
                    # integer labels also for ties in Dijkstra
                    node = f"{r}/{j}"
                    graph[region][node] = hints[j]
                    times[target] = base + delays[j] + rng.randint(0, 8)
            costs = shortest(graph, "local")
            first = [times[r, 0] for r in range(7) if r not in lost]
            bycost = [
                times[r, min([0, 1], key=lambda j: costs[f"{r}/{j}"])]
                for r in range(7)
                if r not in lost
            ]
            race = [min(times[r, 0], times[r, 1]) for r in range(7) if r not in lost]
            result["serial"].append(sum(first))
            result["parallel"].append(max(first))
            result["parallel_spf"].append(max(bycost))
            result["race_both"].append(max(race))
    for mode, x in result.items():
        print(
            json.dumps(
                dict(
                    mode=mode,
                    inverted=mismatch,
                    cases=len(x),
                    median_ms=statistics.median(x),
                    p95_ms=sorted(x)[1994],
                    reads=10 if mode == "race_both" else 5,
                )
            )
        )
