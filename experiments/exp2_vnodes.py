"""Experiment 2: how many virtual nodes per server? (pure Python, no servers)

Same setup as experiment 1 (3 servers, 10,000 keys, 50 runs), consistent hashing with
1, 10, 100 and 1000 virtual nodes per server. Modulo is drawn as a reference line.

    python -m experiments.exp2_vnodes

Writes results/exp2_vnodes.csv and results/exp2_vnodes.png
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
VNODE_COUNTS = [1, 10, 100, 1000]
RESULTS = Path("results")


def run_once(vnodes: int, run: int) -> dict:
    keys = [f"run{run}_concert_{i}" for i in range(N_KEYS)]
    names = [f"S{i + 1}-run{run}" for i in range(4)]
    ring = ConsistentHashRing(names[:3], vnodes=vnodes)
    own3 = ownership(ring, keys)
    per_server = {n: 0 for n in names[:3]}
    for owner in own3.values():
        per_server[owner] += 1
    loads = list(per_server.values())
    ring.add_server(names[3])
    return {
        "per_server": per_server,
        "imbalance": imbalance(loads),
        "cv": cv(loads),
        "moved_3to4": keys_moved(own3, ownership(ring, keys)),
    }


def modulo_reference() -> float:
    vals = []
    for run in range(RUNS):
        keys = [f"run{run}_concert_{i}" for i in range(N_KEYS)]
        p = ModuloPartitioner([f"S{i + 1}-run{run}" for i in range(3)])
        c = {s: 0 for s in p.servers}
        for k in keys:
            c[p.get_server(k)] += 1
        vals.append(imbalance(c.values()))
    return st.mean(vals)


def main() -> None:
    RESULTS.mkdir(exist_ok=True)
    rows = []
    summary = {}
    first_run_counts = {}
    for vnodes in VNODE_COUNTS:
        imb, cvs, moved = [], [], []
        for run in range(RUNS):
            r = run_once(vnodes, run)
            for server, count in r["per_server"].items():
                rows.append({
                    "exp": "exp2", "partitioner": "consistent", "vnodes": vnodes,
                    "servers": 3, "traffic": "", "run": run, "server": server,
                    "keys": count, "requests": "", "imbalance": round(r["imbalance"], 4),
                    "cv": round(r["cv"], 4), "avg_ms": "", "p95_ms": "", "throughput": "",
                })
            imb.append(r["imbalance"])
            cvs.append(r["cv"])
            moved.append(r["moved_3to4"])
            if run == 0:
                first_run_counts[vnodes] = list(r["per_server"].values())
        summary[vnodes] = {"imbalance": imb, "cv": cvs, "moved": moved}

    with open(RESULTS / "exp2_vnodes.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)

    mod = modulo_reference()
    print(f"{'vnodes':<8}{'imbalance':>20}{'CV':>20}{'keys moved 3to4':>22}")
    for v, s in summary.items():
        f = lambda x: f"{st.mean(x):.3f} +/- {st.pstdev(x):.3f}"
        print(f"{v:<8}{f(s['imbalance']):>20}{f(s['cv']):>20}{f(s['moved']):>22}")
    print(f"modulo reference imbalance: {mod:.3f}")

    fig, axes = plt.subplots(1, 3, figsize=(15, 4.2))
    xs = VNODE_COUNTS
    for ax, key, title, ylabel in (
        (axes[0], "imbalance", "Imbalance vs virtual nodes", "max keys / average keys"),
        (axes[1], "cv", "Spread (CV) vs virtual nodes", "std / mean of keys per server"),
    ):
        means = [st.mean(summary[v][key]) for v in xs]
        errs = [st.pstdev(summary[v][key]) for v in xs]
        ax.errorbar(xs, means, yerr=errs, marker="o", capsize=4)
        ax.set_xscale("log")
        ax.set_xticks(xs)
        ax.set_xticklabels([str(v) for v in xs])
        ax.set_xlabel("virtual nodes per server")
        ax.set_ylabel(ylabel)
        ax.set_title(title)
    axes[0].axhline(mod, color="gray", linestyle="--", linewidth=0.9, label="modulo")
    axes[0].axhline(1.0, color="gray", linestyle=":", linewidth=0.8)
    axes[0].legend()
    width = 0.2
    for i, v in enumerate(xs):
        axes[2].bar([j + (i - 1.5) * width for j in range(3)], first_run_counts[v], width,
                    label=f"{v} vnodes")
    axes[2].axhline(N_KEYS / 3, color="gray", linestyle="--", linewidth=0.9)
    axes[2].set_xticks(range(3))
    axes[2].set_xticklabels(["S1", "S2", "S3"])
    axes[2].set_ylabel("keys on the server")
    axes[2].set_title("Keys per server (run 0, dashed = perfect)")
    axes[2].legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(RESULTS / "exp2_vnodes.png", dpi=150)
    print("\nWrote results/exp2_vnodes.csv and results/exp2_vnodes.png")


if __name__ == "__main__":
    main()
