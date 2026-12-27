"""Build the demo replay.

    python -m scripts.make_demo             uses results/exp4_study.json if it exists
    python -m scripts.make_demo --study     (re)runs the 10-seed study first (about 3 minutes)

The replay is the seed closest to the 10-run average (rule in experiments/exp4_study.py).
Writes demo/out/run.js. Then open demo/index.html.
"""
import argparse
import json
from pathlib import Path

from experiments import exp4_study as e4
from sim.run import simulate
from sim.scenario import Config

OUT = Path("demo/out")
STUDY = Path("results/exp4_study.json")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--study", action="store_true", help="run the 10-seed study again")
    args = parser.parse_args()

    if args.study or not STUDY.exists():
        STUDY.parent.mkdir(exist_ok=True)
        study = e4.run_study()
        STUDY.write_text(json.dumps(study, separators=(",", ":")))
        e4.print_tables(study)
    seed = json.loads(STUDY.read_text())["representative_seed"]

    OUT.mkdir(parents=True, exist_ok=True)
    run = simulate("consistent_vnodes", Config.for_seed(seed))
    run["meta"]["seed"] = seed
    payload = json.dumps(run, separators=(",", ":"))
    (OUT / "run.json").write_text(payload)
    (OUT / "run.js").write_text(f"window.RUN = {payload};\n")
    print(f"Replay written (seed {seed}). Open demo/index.html")


if __name__ == "__main__":
    main()
