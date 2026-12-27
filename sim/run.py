"""Run the whole scenario on two platforms with identical traffic.

    python -m sim.run --right modulo
    python -m sim.run --right consistent          (Stage 1)
    python -m sim.run --right consistent_vnodes   (Stage 2)

Writes demo/out/run.js (open demo/index.html) and demo/out/run.json.
"""
import argparse
import json
import random
from pathlib import Path

from core.base import Partitioner
from core.metrics import percentile
from core.modulo import ModuloPartitioner
from sim.platform import Platform
from sim.scenario import ALL_KEYS, REGIONS, Config, act_index, requests_for_tick

RIGHT_LABELS = {
    "modulo": "Baseline (same as left)",
    "consistent": "+ Consistent hashing",
    "consistent_vnodes": "+ Consistent hashing + virtual nodes",
}


def build_partitioner(kind: str, names: list[str]) -> Partitioner:
    if kind == "modulo":
        return ModuloPartitioner(names)
    from core.consistent import ConsistentHashRing
    if kind == "consistent":
        return ConsistentHashRing(names, vnodes=1)
    if kind == "consistent_vnodes":
        return ConsistentHashRing(names, vnodes=100)
    raise ValueError(f"unknown partitioner {kind}")


def make_platform(label: str, kind: str, cfg: Config) -> Platform:
    names = [n + cfg.name_suffix for n in cfg.servers]
    return Platform(label, build_partitioner(kind, names), cfg.capacity,
                    cfg.queue_limit, cfg.timeout_ticks, cfg.copy_cost, cfg.migration_ticks)


def _acc() -> dict:
    return {"servers": {}, "waits": []}


def _add(acc: dict, frame: dict) -> None:
    for name, s in frame["servers"].items():
        a = acc["servers"].setdefault(
            name, {"arrived": 0, "served": 0, "rejected": 0, "timed_out": 0, "used": 0})
        for k in ("arrived", "served", "rejected", "timed_out", "used"):
            a[k] += s[k]
        a["queue"] = s["queue"]
    acc["waits"].extend(frame["waits"])


def _emit(acc: dict, platform: Platform, cfg: Config) -> dict:
    secs = cfg.window * cfg.tick_ms / 1000
    servers = []
    served = failed = 0
    for name, a in acc["servers"].items():
        served += a["served"]
        failed += a["rejected"] + a["timed_out"]
        servers.append({
            "name": name.removesuffix(cfg.name_suffix),
            "arrived_rps": round(a["arrived"] / secs),
            "served_rps": round(a["served"] / secs),
            "failed_rps": round((a["rejected"] + a["timed_out"]) / secs),
            "util": round(a["used"] / (cfg.capacity * cfg.window), 3),
            "queue": a["queue"],
        })
    done = served + failed
    return {
        "servers": servers,
        "sold": platform.sold,
        "failed": platform.failed,
        "success": round(served / done, 3) if done else 1.0,
        "p95_ms": percentile(acc["waits"], 95) * cfg.tick_ms,
        "keys_moved": platform.keys_moved,
    }


def simulate(right_kind: str, cfg: Config | None = None) -> dict:
    cfg = cfg or Config()
    rng = random.Random(cfg.seed)
    left = make_platform("Without anything", "modulo", cfg)
    right = make_platform(RIGHT_LABELS[right_kind], right_kind, cfg)

    frames = []
    acc_l, acc_r = _acc(), _acc()
    region_counts = {r: 0 for r in REGIONS}
    per_act = [{p: {"served": 0, "failed": 0, "waits": []} for p in ("left", "right")}
               for _ in cfg.acts]
    moved_log: dict[int, dict] = {}

    for tick in range(cfg.total_ticks):
        a = act_index(cfg, tick)
        if tick == cfg.scale_out_tick:
            left.add_server(tick, cfg.new_server + cfg.name_suffix, ALL_KEYS)
            right.add_server(tick, cfg.new_server + cfg.name_suffix, ALL_KEYS)
            moved_log[a] = {"left": left.keys_moved, "right": right.keys_moved}
        if tick == cfg.crash_tick:
            crashed = cfg.crash_server + cfg.name_suffix
            per_act[a]["left"]["failed"] += left.remove_server(tick, crashed, ALL_KEYS)
            per_act[a]["right"]["failed"] += right.remove_server(tick, crashed, ALL_KEYS)
            moved_log[a] = {"left": left.keys_moved, "right": right.keys_moved}

        reqs = requests_for_tick(cfg, tick, rng)
        for _, region in reqs:
            region_counts[region] += 1

        fl = left.step(tick, reqs)
        fr = right.step(tick, reqs)
        _add(acc_l, fl)
        _add(acc_r, fr)

        for side, frame in (("left", fl), ("right", fr)):
            bucket = per_act[a][side]
            for s in frame["servers"].values():
                bucket["served"] += s["served"]
                bucket["failed"] += s["rejected"] + s["timed_out"]
            bucket["waits"].extend(frame["waits"])

        if (tick + 1) % cfg.window == 0:
            secs = cfg.window * cfg.tick_ms / 1000
            frame = {
                "tick": tick + 1,
                "act": a,
                "region_rps": {r: round(c / secs) for r, c in region_counts.items()},
                "left": _emit(acc_l, left, cfg),
                "right": _emit(acc_r, right, cfg),
            }
            for side, plat in (("left", left), ("right", right)):
                b = per_act[a][side]
                done = b["served"] + b["failed"]
                frame[side]["act_success"] = round(b["served"] / done, 3) if done else 1.0
                frame[side]["act_failed"] = b["failed"]
                frame[side]["migration"] = (None if plat.keys_moved is None
                                            else round(1 - plat.migration_left / cfg.migration_ticks, 3))
            frames.append(frame)
            acc_l, acc_r = _acc(), _acc()
            region_counts = {r: 0 for r in REGIONS}

    summary = []
    for i, (act, buckets) in enumerate(zip(cfg.acts, per_act)):
        row = {"act": act.name, "keys_moved": moved_log.get(i)}
        for side in ("left", "right"):
            b = buckets[side]
            done = b["served"] + b["failed"]
            row[side] = {
                "success": round(b["served"] / done, 3) if done else 1.0,
                "failed": b["failed"],
                "p95_ms": percentile(b["waits"], 95) * cfg.tick_ms,
            }
        summary.append(row)

    return {
        "meta": {
            "right_label": right.label,
            "left_label": left.label,
            "tick_ms": cfg.tick_ms,
            "window": cfg.window,
            "capacity_rps": cfg.capacity * 1000 // cfg.tick_ms,
            "queue_limit": cfg.queue_limit,
            "acts": [{"name": a.name, "start": a.start // cfg.window, "end": a.end // cfg.window,
                      "rps": a.rps} for a in cfg.acts],
            "regions": list(REGIONS),
        },
        "frames": frames,
        "summary": summary,
    }


def print_summary(result: dict) -> None:
    print(f"\nLeft: {result['meta']['left_label']}   Right: {result['meta']['right_label']}\n")
    print(f"{'Act':<18}{'side':<7}{'success':>9}{'failed':>10}{'p95 wait':>11}")
    for row in result["summary"]:
        for side in ("left", "right"):
            s = row[side]
            name = row["act"] if side == "left" else ""
            print(f"{name:<18}{side:<7}{s['success']*100:>8.1f}%{s['failed']:>10}{s['p95_ms']:>9.0f}ms")
    print()
    for row in result["summary"]:
        km = row["keys_moved"]
        if km:
            print(f"Keys moved in '{row['act']}': left {km['left']*100:.0f}%, right {km['right']*100:.0f}%")
    last = result["frames"][-1]
    print(f"Tickets sold: left {last['left']['sold']}, right {last['right']['sold']}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--right", choices=list(RIGHT_LABELS), default="modulo")
    parser.add_argument("--out", default="demo/out")
    parser.add_argument("--seed", type=int, default=None, help="traffic seed and server-name salt")
    args = parser.parse_args()

    cfg = Config()
    if args.seed is not None:
        cfg = Config(seed=args.seed, name_suffix=f"-{args.seed}")
    result = simulate(args.right, cfg)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(result, separators=(",", ":"))
    (out / "run.json").write_text(payload)
    (out / "run.js").write_text(f"window.RUN = {payload};\n")
    print_summary(result)
    print(f"\nWrote {out / 'run.js'}. Open demo/index.html in a browser.")


if __name__ == "__main__":
    main()
