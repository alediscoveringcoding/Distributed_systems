"""Experiment 4: the demo scenario over many seeds, plus a sweep of the cost of copying a key.

Part A (averages): every act, left (modulo) vs consistent (1 vnode) vs consistent (100 vnodes),
    mean and standard deviation over SEEDS runs. This is the table to report, not one run.
Part B (cost sweep): the same, but with `copy_cost` varied. copy_cost 0 means moving a key is free.
    Shows where the advantage of consistent hashing comes from.

    python -m experiments.exp4_study                 (about 2 minutes on 2 cores)
    python -m experiments.exp4_study --seeds 3       (quick check)

Writes results/exp4_study.json and results/exp4_cost_sweep.png
"""
import argparse
import json
import statistics as st
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

from sim.run import simulate
from sim.scenario import Config

RESULTS = Path("results")
SEEDS = 10
BASE_COST = Config().copy_cost
COSTS = (0, 10, BASE_COST, 50, 100)
KINDS = ("consistent", "consistent_vnodes")


def one(args: tuple) -> dict:
    kind, seed, cost = args
    cfg = Config.for_seed(seed, copy_cost=cost)
    res = simulate(kind, cfg)
    return {"kind": kind, "seed": seed, "cost": cost, "summary": res["summary"]}


def _stats(values: list[float]) -> dict:
    return {"mean": st.mean(values), "std": st.pstdev(values)}


def aggregate(runs: list[dict], side: str) -> list[dict]:
    """Per act: success, failed, waits, hot share and keys moved, averaged over runs."""
    n_acts = len(runs[0]["summary"])
    rows = []
    for a in range(n_acts):
        cells = [r["summary"][a] for r in runs]
        row = {"act": cells[0]["act"]}
        for field in ("success", "failed", "wait_hot_ms", "wait_other_ms", "hot_share"):
            row[field] = _stats([c[side][field] for c in cells])
        moved = [c["keys_moved"][side] for c in cells if c["keys_moved"]]
        row["keys_moved"] = _stats(moved) if moved else None
        rows.append(row)
    return rows


def representative_seed(per_seed: dict) -> int:
    """The seed whose acts 2 to 5 are closest to the average, for all three platforms.

    Chosen by this rule (not by looking at the picture), so the live replay is typical.
    """
    seeds = list(per_seed["modulo"])
    means = {k: [st.mean(per_seed[k][s][i] for s in seeds) for i in range(1, 5)] for k in per_seed}
    def distance(seed):
        return sum(abs(per_seed[k][seed][i + 1] - means[k][i]) for k in per_seed for i in range(4))
    return min(seeds, key=distance)


def run_study(seeds: int = SEEDS, costs: tuple = COSTS, workers: int = 2) -> dict:
    seed_list = list(range(1, seeds + 1))
    tasks = [("consistent", s, BASE_COST) for s in seed_list]
    tasks += [("consistent_vnodes", s, c) for c in costs for s in seed_list]
    with ProcessPoolExecutor(max_workers=workers) as pool:
        done = list(pool.map(one, tasks))

    def pick(kind, cost):
        return [d for d in done if d["kind"] == kind and d["cost"] == cost]

    base_v = pick("consistent_vnodes", BASE_COST)
    base_c = pick("consistent", BASE_COST)
    per_seed = {
        "modulo": {d["seed"]: [r["left"]["success"] for r in d["summary"]] for d in base_v},
        "consistent": {d["seed"]: [r["right"]["success"] for r in d["summary"]] for d in base_c},
        "consistent_vnodes": {d["seed"]: [r["right"]["success"] for r in d["summary"]] for d in base_v},
    }
    out = {
        "representative_seed": representative_seed(per_seed),
        "seeds": seeds,
        "acts": [r["act"] for r in base_v[0]["summary"]],
        "averages": {
            "modulo": aggregate(base_v, "left"),
            "consistent": aggregate(base_c, "right"),
            "consistent_vnodes": aggregate(base_v, "right"),
        },
        "sweep": [],
    }
    for c in costs:
        runs = pick("consistent_vnodes", c)
        out["sweep"].append({
            "copy_cost": c,
            "modulo": aggregate(runs, "left"),
            "consistent_vnodes": aggregate(runs, "right"),
        })
    return out


def print_tables(study: dict) -> None:
    print(f"\nRepresentative seed (closest to the average): {study['representative_seed']}")
    print(f"Averages over {study['seeds']} runs (success, mean +/- std)")
    print(f"{'act':<18}{'modulo':>16}{'consistent 1v':>16}{'consistent 100v':>17}")
    for i, act in enumerate(study["acts"]):
        cells = [study["averages"][k][i]["success"] for k in ("modulo", "consistent", "consistent_vnodes")]
        print(f"{act:<18}" + "".join(f"{c['mean'] * 100:>9.1f} +/-{c['std'] * 100:>4.1f}" for c in cells))
    print("\nCost sweep, success in act 3 (scale out) and act 5 (crash): modulo vs consistent 100v")
    for entry in study["sweep"]:
        m, v = entry["modulo"], entry["consistent_vnodes"]
        print(f"copy_cost {entry['copy_cost']:>3}:  "
              f"act3 {m[2]['success']['mean'] * 100:5.1f}% vs {v[2]['success']['mean'] * 100:5.1f}%   "
              f"act5 {m[4]['success']['mean'] * 100:5.1f}% vs {v[4]['success']['mean'] * 100:5.1f}%")


def plot_sweep(study: dict) -> None:
    costs = [e["copy_cost"] for e in study["sweep"]]
    fig, axes = plt.subplots(1, 2, figsize=(11, 4))
    for ax, act, title in ((axes[0], 2, "Act 3: add a server"), (axes[1], 4, "Act 5: a server crashes")):
        for key, label in (("modulo", "modulo"), ("consistent_vnodes", "consistent + 100 vnodes")):
            ys = [e[key][act]["success"]["mean"] * 100 for e in study["sweep"]]
            es = [e[key][act]["success"]["std"] * 100 for e in study["sweep"]]
            ax.errorbar(costs, ys, yerr=es, marker="o", capsize=3, label=label)
        ax.set_xlabel("cost of copying one key (capacity units)")
        ax.set_ylabel("successful purchases (%)")
        ax.set_title(title)
        ax.legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(RESULTS / "exp4_cost_sweep.png", dpi=150)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--seeds", type=int, default=SEEDS)
    parser.add_argument("--workers", type=int, default=2)
    args = parser.parse_args()
    RESULTS.mkdir(exist_ok=True)
    study = run_study(args.seeds, workers=args.workers)
    (RESULTS / "exp4_study.json").write_text(json.dumps(study, separators=(",", ":")))
    print_tables(study)
    plot_sweep(study)
    print("\nWrote results/exp4_study.json and exp4_cost_sweep.png")


if __name__ == "__main__":
    main()
