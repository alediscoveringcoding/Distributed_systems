# TicketRush

A simulated ticketing platform (think Ticketmaster) that sells tickets nonstop to users from all over the world.
A small concert goes on sale, then a huge tour is announced. We watch what breaks, and which mechanisms fix it.

Course project for Distributed Systems, topic 19: Partitioning (consistent hashing, rebalancing, hot keys).

## The demo: split screen

Same traffic, same random seed, two platforms side by side.

- Left: the platform with nothing. Modulo hashing, 3 servers.
- Right: the same platform, with one mechanism switched on per replay: baseline, then consistent hashing, then virtual nodes.

Users buy tickets constantly from every region (EU, NA, SA, Asia, Oceania). Each side shows per server: load, queue, rejected purchases. Plus tickets sold, success rate, P95 wait, keys moved.

### The story (acts)

| Act | What happens | What to watch |
|---|---|---|
| 1. Small concert | One show on sale, light traffic | Both sides fine |
| 2. Tour announced | 40 shows on sale, traffic jumps about 10x, opening night gets half of it | Hot server saturates, purchases start failing |
| 3. Scale out | Ops adds a 4th server mid-sale | Modulo moves about 75% of keys, consistent about 25%. Copying the moved keys eats capacity on the servers involved, so the left dips hard |
| 4. Sale continues | Opening night is still hammered | Right balances everything else, but the hot server still saturates |
| 5. A server crashes | Ops removes a server (the crashed one loses its queue) | Modulo remaps about 75% of keys again, consistent only the dead server's keys (about 25%) |

### What each mechanism fixes (and what it does not)

| Replay (right side) | Fixes | Honest side effect |
|---|---|---|
| Baseline (same as left) | nothing | Both sides identical |
| + Consistent hashing | Scale out disrupts far fewer keys | With 1 point per server, balance can look worse than modulo |
| + Virtual nodes | Balance evens out | Does nothing for the hot show |

The last row is the main result. Placement fixes do not fix popularity. The usual fixes (replication, caching, key migration) are future work and out of scope.

## Scope

In scope: modulo hashing, consistent hashing, virtual nodes (a parameter), simulated servers with limited capacity, a minimal purchase request, traffic with a hot key, adding and removing servers with keys moved counted.

Out of scope: replication, bounded loads, weighted partitioning, real data migration, payments, seat maps, gateway service.

A purchase is one request routed to the show's owner server, which decrements a ticket counter. One owner per show means no distributed locking is needed.

## Mapping to the slides

Everything we build comes from the "Our proposed solution" slide. The professor asked us to drop replication and keep rebalancing simplified.

| Slide | What we do |
|---|---|
| 1. Data partitioning: modulo vs consistent hashing, 3 servers | `ModuloPartitioner`, `ConsistentHashRing`, 3 servers |
| 2. Traffic simulation: thousands of requests, one popular concert | Acts 1 and 2, hot show gets 50% of traffic |
| 3. Load balancing: virtual nodes | `vnodes` parameter, 1 to 1000 (Exp 2) |
| 3. Load balancing: replication | Dropped (professor). Named as future work |
| 4. Rebalancing: add or remove servers, measure keys moved | Acts 3 and 5, keys moved counted (Exp 1) |
| Evaluation: server load, key movement, response time | Load bars, keys moved, P95 wait (demo and Exp 3) |

## Quick start

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
pytest

python -m sim.run --right modulo               # baseline, both sides identical
python -m sim.run --right consistent           # + consistent hashing
python -m sim.run --right consistent_vnodes    # + virtual nodes
```

Then open `demo/index.html` in a browser (double click works, no server needed).

`sim.run` plays the whole scenario in virtual time (a few seconds of CPU) and writes `demo/out/run.json`. The page replays it with play, pause and a scrubber.

Experiments:

```bash
python -m experiments.exp1_partitioning   # modulo vs consistent, keys moved 3 to 4
python -m experiments.exp2_vnodes         # 1, 10, 100, 1000 vnodes
python scripts/start_servers.py           # 3 real FastAPI nodes
python -m experiments.exp3_hotkeys        # real traffic, checks the simulator
```

## Structure

```
ticketrush/
├── core/
│   ├── hashing.py         # stable hash (md5), never Python's hash()
│   ├── modulo.py          # ModuloPartitioner
│   ├── consistent.py      # ConsistentHashRing(vnodes=...)
│   └── metrics.py         # imbalance, CV, percentile
├── sim/
│   ├── server.py          # SimServer: capacity, queue, timeout
│   ├── scenario.py        # the 4 acts, regions, traffic per tick
│   └── run.py             # runs both platforms, writes run.json
├── traffic/
│   └── generator.py       # uniform, hot key, zipf (optional)
├── server/
│   └── app.py             # real FastAPI node (used by exp3 only)
├── experiments/
├── demo/                  # static page that replays run.json
├── scripts/
├── results/
└── tests/
```

All partitioners expose `get_server(key)`, `add_server`, `remove_server`, so the simulator and experiments swap them freely.
Algorithms are plain Python with no FastAPI in them.

## Metrics

- Imbalance = max load / average load. 1.0 is perfect, 3.0 on 3 servers means one server takes everything.
- CV = standard deviation / mean of per-server load.
- Success rate = completed purchases / attempted purchases.
- P95 wait = 95th percentile of time from arrival to completion.
- Keys moved = % of keys whose owner changed after a server was added or removed.

Experiments repeat 30 to 50 runs (different server names or seeds) and report mean and spread.

## Simulation assumptions (we state these in the report)

- Each simulated server has fixed capacity per tick and a bounded queue. Requests over the queue limit are rejected, requests waiting too long time out. This is what makes a server "fail".
- After a server is added, every key that changes owner has to be copied. Each copy costs 25 capacity units on the old owner and on the new owner, spread over 10 seconds. This is our model of data movement, not a measurement.
- Regions are only shown on the page (requests per second by region). Routing is client side by key, so region never decides the server and adds no delay.
- Parameters (capacity, queue size, request rates) are tuned so the story is visible and are listed in `sim/scenario.py`.
- The demo plays one run (seed 7, server names salted with `-7`). We picked it because it is the one closest to the average of 10 runs for both consistent hashing variants. The report uses the averages over 10 runs, not this single run, because where the hot show lands on the ring changes the result by several points. Try `python -m sim.run --right consistent_vnodes --seed 3` to see another run.
- A crashed server loses its queue. The dead server cannot send data, so only the servers that receive moved keys pay the copy cost.
- md5 instead of `hash()`: Python randomizes `hash()` per process, so results would change on every run.
- Exp 3 runs against real FastAPI nodes with `asyncio.sleep` and a semaphore, to check that the simulator behaves like real servers do.

## References

1. Karger et al., Consistent Hashing and Random Trees, STOC 1997
2. DeCandia et al., Dynamo: Amazon's Highly Available Key-value Store, SOSP 2007
3. Mirrokni et al., Consistent Hashing with Bounded Loads, arXiv:1608.01350
4. Leu, Fast Consistent Hashing in Constant Time, arXiv:2307.12448, 2023
5. Coluzzi et al., A survey and comparison of consistent hashing algorithms, ISPASS 2023
6. Makris et al., Load balancing for minimizing the average response time of get operations in distributed key-value stores, ICNSC 2017
