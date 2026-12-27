# TicketRush: Implementation Plan

Build it in stages. Every stage runs, shows something new in the demo, and ends with a git tag (`stage-0` ... `stage-4`) so you can check out any tag and see what that mechanism adds.

## Key decision: simulator for the demo, real servers for validation

The demo needs 2 platforms x 4 servers, thousands of purchases per second and about 10 simulated minutes. Real HTTP servers would be heavy and non-deterministic.

So the demo uses an in-process simulator with virtual time (ticks of 100 ms). It is deterministic, fast, and left and right get identical arrivals from the same seed. Real FastAPI nodes are kept for Experiment 3, to check the simulator is realistic. If time runs short, cut the real servers and say the evaluation is simulation only.

The demo page does not talk to a backend. `sim.run` writes `run.json`, a static page replays it.

## Contract (together, 1 to 2 hours)

```python
class Partitioner:
    def get_server(self, key: str) -> str: ...
    def add_server(self, name: str) -> None: ...
    def remove_server(self, name: str) -> None: ...
    @property
    def servers(self) -> list[str]: ...
```

Keys: `concert_0` ... `concert_39`, plus background shows. Opening night is `concert_0`.

`run.json` per tick, per platform (`left`, `right`):

```
t, act, servers: [{name, arrived, served, rejected, queue, util}],
totals: {sold, failed}, region_rps: {EU, NA, SA, ASIA, OCE}, keys_moved (on act 3)
```

Experiment CSV columns:

```
exp,partitioner,vnodes,servers,traffic,run,server,keys,requests,imbalance,cv,avg_ms,p95_ms,throughput
```

`requirements.txt`: fastapi, uvicorn, httpx, matplotlib, pandas, numpy, pytest.

## Simulator spec (sim/)

- `SimServer`: capacity per tick (start: 100 = 1,000 req/s), queue limit (start: 300), timeout (start: 10 ticks). Each tick it serves up to capacity, rejects arrivals over the queue limit, fails requests that wait past the timeout.
- Migration cost: after `add_server`, every key that changes owner costs 25 capacity units on the old owner and on the new owner, spread over 100 ticks (10 s). Cost depends on how many keys move, not on which ones.
- `scenario.py` defines arrivals per tick for each act, region mix, and the key chosen per request (opening night gets 50% in acts 2 to 4). All numbers live in one config block.
- `run.py`: builds the left platform (always modulo) and the right one from `--right modulo|consistent|consistent_vnodes`, runs both with the same seed, writes `demo/out/run.json`.

Start parameters (tune until the story is visible, then freeze and report them):

| Act | Ticks | Total req/s | Shows on sale |
|---|---|---|---|
| 1 Small concert | 0 to 600 | about 300 | 1 plus background |
| 2 Tour announced | 600 to 1800 | about 2,400 | 40 |
| 3 Scale out (add 4th server at start) | 1800 to 2400 | about 2,400 | 40 |
| 4 Sale continues | 2400 to 3600 | about 2,400 | 40 |
| 5 A server crashes (S2 is removed at the start) | 3600 to 4800 | about 2,400 | 40 |

## Stage 0: baseline platform, full scenario, modulo on both sides

Status: DONE. `pytest` passes, `python -m sim.run --right modulo` writes `demo/out/run.js`, `demo/index.html` plays it. Modulo, average of 10 runs: success 100% in act 1, 74% in act 2, 69% in act 3, 80% in act 4, 68% in act 5; it moves 76% of keys at scale out and 74% when a server is removed.

Done when: `python -m sim.run --right modulo` writes `run.json`, the page plays all 4 acts, left and right are identical, and you can see purchases failing in acts 2 and 4.

- `core/hashing.py`: `stable_hash(key)` with md5. Test: same value in two separate processes.
- `core/modulo.py` with `add_server` and `remove_server`. Tests: deterministic, all servers get keys.
- `core/metrics.py`: `imbalance`, `cv`, `percentile`, `ownership(partitioner, keys)` and `keys_moved(before, after)` (compares two ownership snapshots).
- `traffic/generator.py`: uniform and hot key (share parameter).
- `sim/server.py`, `sim/scenario.py`, `sim/run.py` as specified above.
- `demo/index.html`: two panels, per server load and queue bars (red while rejecting), counters (sold, failed, success rate, P95 wait), act timeline, region mini bars, play/pause/scrubber.

Expect: modulo moves about 75% of keys at act 3. The hot server saturates from act 2 on.

Tag: `stage-0`

## Stage 1: consistent hashing on the right

Status: DONE. 29 tests pass. `exp1_partitioning` over 50 runs (10,000 keys): modulo imbalance 1.01, moves 75% of keys 3 to 4; consistent with 1 vnode imbalance 1.86 +/- 0.43, moves 25% +/- 18%; with 100 vnodes imbalance 1.09, moves 25% +/- 2%. Over 10 scenario runs (each with its own traffic, server names and key names), success in act 2 / 3 / 4 / 5: modulo 74.1 / 68.9 / 79.6 / 68.1%, consistent 1 vnode 72.1 / 73.9 / 76.0 / 72.5% (+/- 7 to 11), consistent 100 vnodes 75.4 / 76.6 / 79.1 / 73.8% (+/- 2 to 4). Keys moved: 76% vs 24% (add), 74% vs 25% (crash). The demo replays seed 5, the closest to those averages by a fixed rule. Report with averages, not with one run.

Done when: `--right consistent` plays, and the page shows the keys-moved number for both sides at act 3.

- `core/consistent.py`: sorted ring, `bisect` for lookup, wrap-around, 1 point per server.
- Tests: wraps correctly, deterministic, adding a server only moves keys to the new server.
- `experiments/exp1_partitioning.py`: 10,000 keys, 3 servers, modulo vs consistent, 50 runs, plus keys moved 3 to 4 and 4 to 3. CSV and plot.

Expect: act 3 on the right moves about 25% of keys, so the dip is much smaller. Balance can look worse than modulo with 1 point per server. Say so in the analysis.

Tag: `stage-1`

## Stage 2: virtual nodes on the right

Status: DONE. 32 tests pass. `exp2_vnodes` over 50 runs (3 servers, 10,000 keys), imbalance: 1 vnode 1.86 +/- 0.43, 10 vnodes 1.25 +/- 0.14, 100 vnodes 1.09 +/- 0.06, 1000 vnodes 1.03 +/- 0.02 (modulo 1.01). Keys moved 3 to 4 stays about 25% and its spread shrinks from +/- 18 points to +/- 0.7. The demo already plays `--right consistent_vnodes`.

Done when: `--right consistent_vnodes` plays, and the exp2 plot shows imbalance dropping with vnode count.

- Add `vnodes` to `ConsistentHashRing`, positions from `stable_hash(f"{name}#{i}")`. Demo uses 100.
- `experiments/exp2_vnodes.py`: vnodes in {1, 10, 100, 1000}, 50 runs, imbalance plot and keys per server bar chart.

Expect: balance evens out on the right, diminishing returns after about 100. The hot server still saturates in acts 2 and 4. That is the key result.

Tag: `stage-2`

## Stage 3: real servers, validate the simulator

Status: TODO. The experiment is named `exp5_hotkeys` because exp3 is the growth experiment and exp4 the 10-run study (both DONE, see Stage 4).

Done when: exp5 produces a CSV and a plot of requests per server next to keys per server, and the numbers agree in shape with the simulator.

- `server/app.py`: FastAPI node. `GET /concerts/{id}` and `POST /concerts/{id}/buy`, with `asyncio.sleep(0.005)` inside `asyncio.Semaphore(10)`. `/stats` and `/reset`.
- `scripts/start_servers.py`: 3 uvicorn processes on 8001 to 8003, clean shutdown.
- `experiments/exp5_hotkeys.py`: `httpx.AsyncClient`, bounded concurrency, routes with the partitioner, records latency. Configs: {modulo, consistent 1 vnode, consistent 100 vnodes} x {uniform, hot key 70%}, 20,000 requests, repeated 5 to 10 times.

Expect: with a hot key, one server gets at least 70% of requests in all three configs. Keys per server still look balanced.

Tag: `stage-3`

## Stage 4: polish and report

Status: mostly DONE (44 tests pass).

- DONE: the page has a per-act table, the averages over 10 runs (success, keys moved, response time), and sections for growth 3 to 8 servers (`exp3_growth`: modulo copies the data 4.1 times, consistent hashing 0.9 times), the cost-of-copying sweep (`exp4_study`: no benefit at cost 0, +7.7 points in act 3 and +5.7 in act 5 at the default 25), key balance, the hot key (about 100% of failures on one server) and a problem, mechanism, measured effect table.
- DONE: one command builds it all: `python -m scripts.make_demo --study`.
- DONE: latency split into opening night vs other shows (the overall P95 was identical on both sides, 200 ms, and said nothing).
- TODO: report and slides: results vs the "Expect" lines, assumptions list from the README, future work (replication, caching, key migration, bounded loads). The README has a 10 minute presentation flow.

Tag: `stage-4`

## Optional

- Zipf popularity instead of one hot show.
- A clearly marked extra: a tiny cache for the hot show, to show what does help. Replication stays out of scope.

## Who does what

| Phase | Student A | Student B |
|---|---|---|
| Contract | together | together |
| Stage 0 | hashing, modulo, metrics, tests | sim/, scenario, demo page |
| Stage 1 | consistent.py, exp1 | demo right-side config, keys-moved display |
| Stage 2 | vnodes, exp2 | tune scenario parameters |
| Stage 3 | partitioner wiring in exp3 | server, launcher, load client |
| Stage 4 | write up exp1 and 2 | write up exp3, summary screen |
| Report and demo | together | together |

## Working with Claude Code

Paste one stage at a time:

> Read README.md and IMPLEMENTATION_PLAN.md. Implement Stage 0 only, following the contract and simulator spec exactly. Write the tests first, run them, then run `python -m sim.run --right modulo` and show me the totals per act. Stop there.

Review, run, commit, tag, then the next stage.

## Checklist before presenting

- [ ] Results match the "Expect" lines. If not, find the bug before writing the report.
- [ ] Report lists the simulation assumptions and the frozen parameters.
- [ ] Report says 3 fixed servers do not show consistent hashing's advantage, only keys moved does (and the success gap in acts 3 and 5 comes from the cost of moving them).
- [ ] Report says the copy cost is an assumption and shows the sweep.
- [ ] Report says virtual nodes do not fix the hot show.
- [ ] Demo runs from a clean clone with the README commands.
