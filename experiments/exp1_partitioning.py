"""Experiment 1: modulo vs consistent hashing (pure Python, no servers).

For each of 50 runs (different server names and key prefix):
  - how many keys land on each of 3 servers (balance)
  - how many keys change owner going 3 to 4 servers and 4 to 3 servers (rebalancing)

    python -m experiments.exp1_partitioning

Writes results/exp1_partitioning.csv, results/exp1_remap.csv, results/exp1_partitioning.png
"""
import csv
import statistics as st
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

from core.consistent import ConsistentHashRing
from core.metrics import cv, imbalance, keys_moved, ownership
from core.modulo import ModuloPartitioner

RUNS = 50
N_KEYS = 10_000
RESULTS = Path("results")

CONFIGS = {
    "modulo": lambda names: ModuloPartitioner(names),
    "consistent (1 vnode)": lambda names: ConsistentHashRing(names, vnodes=1),
    "consistent (100 vnodes)": lambda names: ConsistentHashRing(names, vnodes=100),
}
VNODES = {"modulo": "", "consistent (1 vnode)": 1, "consistent (100 vnodes)": 100}


def run_once(label: str, run: int) -> dict:
    keys = [f"run{run}_concert_{i}" for i in range(N_KEYS)]
    names4 = [f"S{i + 1}-run{run}" for i in range(4)]
    names3 = names4[:3]

    p = CONFIGS[label](names3)
    own3 = ownership(p, keys)
    per_server = {n: 0 for n in names3}
    for owner in own3.values():
        per_server[owner] += 1
    loads = list(per_server.values())

    p.add_server(names4[3])
    own4 = ownership(p, keys)
    p.remove_server(names4[3])
    back3 = ownership(p, keys)
    return {
        "per_server": per_server,
        "imbalance": imbalance(loads),
        "cv": cv(loads),
        "moved_3to4": keys_moved(own3, own4),
        "moved_4to3": keys_moved(own4, back3),
    }


def main() -> None:
    RESULTS.mkdir(exist_ok=True)
    rows, remap_rows, summary = [], [], {}
    for label in CONFIGS:
        imb, moved_up, moved_down = [], [], []
        for run in range(RUNS):
            r = run_once(label, run)
            for server, count in r["per_server"].items():
                rows.append({
                    "exp": "exp1", "partitioner": label, "vnodes": VNODES[label],
                    "servers": 3, "traffic": "", "run": run, "server": server,
                    "keys": count, "requests": "", "imbalance": round(r["imbalance"], 4),
                    "cv": round(r["cv"], 4), "avg_ms": "", "p95_ms": "", "throughput": "",
                })
            for direction, value in (("3to4", r["moved_3to4"]), ("4to3", r["moved_4to3"])):
                remap_rows.append({"exp": "exp1", "partitioner": label, "vnodes": VNODES[label],
                                   "run": run, "direction": direction,
                                   "keys_moved": round(value, 4)})
            imb.append(r["imbalance"])
            moved_up.append(r["moved_3to4"])
            moved_down.append(r["moved_4to3"])
        summary[label] = {"imbalance": imb, "up": moved_up, "down": moved_down}

    for name, data in (("exp1_partitioning.csv", rows), ("exp1_remap.csv", remap_rows)):
        with open(RESULTS / name, "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(data[0]))
            w.writeheader()
            w.writerows(data)

    print(f"{'config':<26}{'imbalance':>18}{'moved 3to4':>18}{'moved 4to3':>18}")
    for label, s in summary.items():
        f = lambda v: f"{st.mean(v):.3f} +/- {st.pstdev(v):.3f}"
        print(f"{label:<26}{f(s['imbalance']):>18}{f(s['up']):>18}{f(s['down']):>18}")

    labels = list(summary)
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.2))
    axes[0].boxplot([summary[l]["imbalance"] for l in labels], tick_labels=labels, showmeans=True)
    axes[0].axhline(1.0, color="gray", linewidth=0.8, linestyle="--")
    axes[0].set_title("Key balance on 3 servers (1.0 is perfect)")
    axes[0].set_ylabel("max keys / average keys")
    x = range(len(labels))
    for off, key, name in ((-0.2, "up", "3 to 4 servers"), (0.2, "down", "4 to 3 servers")):
        means = [st.mean(summary[l][key]) * 100 for l in labels]
        errs = [st.pstdev(summary[l][key]) * 100 for l in labels]
        axes[1].bar([i + off for i in x], means, 0.4, yerr=errs, capsize=3, label=name)
    axes[1].set_xticks(list(x))
    axes[1].set_xticklabels(labels)
    axes[1].set_ylabel("% of keys that change owner")
    axes[1].set_title("Keys moved when the cluster changes")
    axes[1].legend()
    for ax in axes:
        ax.tick_params(axis="x", labelsize=8)
    fig.tight_layout()
    fig.savefig(RESULTS / "exp1_partitioning.png", dpi=150)
    print(f"\nWrote results/exp1_partitioning.csv, exp1_remap.csv, exp1_partitioning.png ({RUNS} runs, {N_KEYS} keys)")


if __name__ == "__main__":
    main()
