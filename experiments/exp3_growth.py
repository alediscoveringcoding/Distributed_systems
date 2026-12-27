"""Experiment 3: grow the cluster from 3 to 8 servers, one server at a time.

At every step we count which fraction of the keys changes owner. Adding up the steps gives
"how many times the whole dataset gets copied around" while the cluster grows.

    python -m experiments.exp3_growth

Writes results/exp3_growth.csv and results/exp3_growth.png
"""
import csv
import statistics as st
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

from core.consistent import ConsistentHashRing
from core.metrics import keys_moved, ownership
from core.modulo import ModuloPartitioner

RUNS = 50
N_KEYS = 10_000
START, END = 3, 8                      # servers
RESULTS = Path("results")

CONFIGS = {
    "modulo": lambda names: ModuloPartitioner(names),
    "consistent (1 vnode)": lambda names: ConsistentHashRing(names, vnodes=1),
    "consistent (100 vnodes)": lambda names: ConsistentHashRing(names, vnodes=100),
}


def grow_once(label: str, run: int, start: int = START, end: int = END, n_keys: int = N_KEYS) -> list[float]:
    """Fraction of keys moved at each step start->start+1, ..., end-1->end."""
    keys = [f"run{run}_concert_{i}" for i in range(n_keys)]
    names = [f"S{i + 1}-run{run}" for i in range(end)]
    p = CONFIGS[label](names[:start])
    before = ownership(p, keys)
    steps = []
    for n in range(start, end):
        p.add_server(names[n])
        after = ownership(p, keys)
        steps.append(keys_moved(before, after))
        before = after
    return steps


def collect(runs: int = RUNS, n_keys: int = N_KEYS) -> dict:
    """{label: {"steps": [mean per step], "step_std": [...], "total": mean, "total_std": std}}."""
    out = {}
    for label in CONFIGS:
        per_run = [grow_once(label, r, n_keys=n_keys) for r in range(runs)]
        cols = list(zip(*per_run))
        totals = [sum(r) for r in per_run]
        out[label] = {
            "steps": [st.mean(c) for c in cols],
            "step_std": [st.pstdev(c) for c in cols],
            "total": st.mean(totals),
            "total_std": st.pstdev(totals),
        }
    return out


def main() -> None:
    RESULTS.mkdir(exist_ok=True)
    data = collect()
    labels = list(data)
    steps = [f"{n}->{n + 1}" for n in range(START, END)]

    with open(RESULTS / "exp3_growth.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["partitioner", "step", "moved_mean", "moved_std"])
        for label, d in data.items():
            for s, m, sd in zip(steps, d["steps"], d["step_std"]):
                w.writerow([label, s, round(m, 4), round(sd, 4)])
            w.writerow([label, "total", round(d["total"], 4), round(d["total_std"], 4)])

    print(f"{'config':<26}" + "".join(f"{s:>9}" for s in steps) + f"{'total':>16}")
    for label, d in data.items():
        print(f"{label:<26}" + "".join(f"{m * 100:>8.0f}%" for m in d["steps"])
              + f"{d['total']:>10.2f} +/- {d['total_std']:.2f}")

    fig, axes = plt.subplots(1, 2, figsize=(11, 4.2))
    x = range(len(steps))
    width = 0.27
    for k, label in enumerate(labels):
        axes[0].bar([i + (k - 1) * width for i in x], [m * 100 for m in data[label]["steps"]],
                    width, yerr=[s * 100 for s in data[label]["step_std"]], capsize=2, label=label)
    axes[0].set_xticks(list(x))
    axes[0].set_xticklabels(steps)
    axes[0].set_xlabel("servers")
    axes[0].set_ylabel("% of keys that change owner")
    axes[0].set_title("Keys moved at each step")
    axes[0].legend(fontsize=8)

    cum_x = list(range(START, END + 1))
    for label in labels:
        cum = [0.0]
        for m in data[label]["steps"]:
            cum.append(cum[-1] + m)
        axes[1].plot(cum_x, cum, marker="o", label=label)
    axes[1].set_xlabel("servers")
    axes[1].set_ylabel("times the whole dataset was copied")
    axes[1].set_title(f"Growing from {START} to {END} servers")
    axes[1].legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(RESULTS / "exp3_growth.png", dpi=150)
    print(f"\nWrote results/exp3_growth.csv and exp3_growth.png ({RUNS} runs, {N_KEYS} keys)")


if __name__ == "__main__":
    main()
