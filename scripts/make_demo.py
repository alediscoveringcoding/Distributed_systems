"""One command to build everything the demo page shows.

    python -m scripts.make_demo             uses results/exp4_study.json if it exists
    python -m scripts.make_demo --study     (re)runs the 10-seed study first (about 2 minutes)

Writes demo/out/run.js (the live replay) and demo/out/extras.js (charts and averages).
Then open demo/index.html.
"""
import argparse
import json
import statistics as st
from pathlib import Path

from experiments import exp1_partitioning as e1
from experiments import exp3_growth as e3
from experiments import exp4_study as e4
from sim.run import simulate
from sim.scenario import Config

OUT = Path("demo/out")
STUDY = Path("results/exp4_study.json")


def balance() -> dict:
    """Key balance on 3 servers (max keys / average keys), mean and std over 50 runs."""
    out = {}
    for label in e1.CONFIGS:
        imb = [e1.run_once(label, r)["imbalance"] for r in range(e1.RUNS)]
        out[label] = {"mean": st.mean(imb), "std": st.pstdev(imb)}
    return out


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--study", action="store_true", help="run the 10-seed study again")
    args = parser.parse_args()

    OUT.mkdir(parents=True, exist_ok=True)

    if args.study or not STUDY.exists():
        STUDY.parent.mkdir(exist_ok=True)
        study = e4.run_study()
        STUDY.write_text(json.dumps(study, separators=(",", ":")))
        e4.print_tables(study)
    study = json.loads(STUDY.read_text())

    seed = study["representative_seed"]               # the run closest to the average (see README)
    run = simulate("consistent_vnodes", Config.for_seed(seed))
    run["meta"]["seed"] = seed
    payload = json.dumps(run, separators=(",", ":"))
    (OUT / "run.json").write_text(payload)
    (OUT / "run.js").write_text(f"window.RUN = {payload};\n")
    print(f"replay written (seed {seed})")

    extras = {
        "growth": {"start": e3.START, "end": e3.END, "data": e3.collect(), "runs": e3.RUNS},
        "balance": balance(),
        "study": study,
    }
    (OUT / "extras.js").write_text("window.EXTRAS = " + json.dumps(extras, separators=(",", ":")) + ";\n")
    print("extras written. Open demo/index.html")


if __name__ == "__main__":
    main()
