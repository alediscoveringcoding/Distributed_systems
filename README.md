# TicketRush

A simulated ticketing platform (think Ticketmaster) that sells tickets nonstop to users from all over the world.
A small concert goes on sale, then a huge tour is announced. We watch what breaks, and which mechanisms fix it.

Course project for Distributed Systems, topic 19: Partitioning (consistent hashing, rebalancing, hot keys).

## The demo: split screen

Same traffic, same random seed, two platforms side by side.

- Left: the platform with nothing. Modulo hashing, 3 servers.
- Right: the same platform, with one mechanism switched on per replay: baseline, then consistent hashing, then virtual nodes.

Users buy tickets constantly from every region (EU, NA, SA, Asia, Oceania). Each side shows per server: load, queue, rejected purchases, and which server holds the opening night. Plus tickets sold, success rate, P95 wait (opening night and other shows), keys moved.

Under the live replay the same page has the evidence, in this order:

1. Live replay of one run (what a buyer sees).
2. The same story averaged over 10 independent runs, plus response time.
3. Rebalancing: growing the cluster from 3 to 8 servers (how much data gets copied).
4. Where the advantage comes from: success vs the cost of copying one key.
5. Load balancing: key balance and run-to-run spread, with 1 vs 100 virtual nodes.
6. The hot key: share of failures on the one server that holds the opening night.
7. A table "problem, mechanism, what we measured".

### What the numbers say (10 runs, default settings)

- Acts 2 and 4 (cluster does not change): modulo and consistent hashing are within noise, because one hot key overloads one server whatever the scheme. About 100% of all failures happen on that one server.
- Acts 3 and 5 (a server is added or lost): consistent hashing with 100 virtual nodes sells about 7 points more purchases and moves about 3 times fewer keys (24% vs 76% when adding, 25% vs 74% when a server crashes).
- Growing 3 to 8 servers one at a time: modulo copies the whole dataset about 4.1 times, consistent hashing about 0.9 times.
- With free copying (cost 0) there is no difference in success. The benefit is exactly the data that does not have to move.
- 1 virtual node is lopsided (imbalance 1.86) and unpredictable (plus or minus 7 points between runs in act 3). 100 virtual nodes give 1.09 and plus or minus 2.5.
- Honest trade-off: the new server receives all the moved keys, so when the opening night lives there its P95 wait is longer during the 10 seconds of copying.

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
| Evaluation: server load, key movement, response time | Load bars, keys moved, P95 wait split into opening night and other shows (demo, Exp 3 and Exp 4). Exp 5 checks response time on real servers |

## Quick start

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
pytest

python -m scripts.make_demo --study           # builds everything the page shows (about 3 minutes)
python -m scripts.make_demo                   # later: reuses results/exp4_study.json (about 20 seconds)
```

Then open `demo/index.html` in a browser (double click works, no server needed).

`make_demo` plays the scenario in virtual time, runs the 10-run study, and writes `demo/out/run.js` (the replay) and `demo/out/extras.js` (averages and charts). The page replays with play, pause and a scrubber.

To look at a single run from the command line:

```bash
python -m sim.run --right modulo               # baseline, both sides identical
python -m sim.run --right consistent           # + consistent hashing
python -m sim.run --right consistent_vnodes    # + virtual nodes
```

Experiments:

```bash
python -m experiments.exp1_partitioning   # modulo vs consistent, keys moved 3 to 4
python -m experiments.exp2_vnodes         # 1, 10, 100, 1000 vnodes
python -m experiments.exp3_growth         # grow 3 to 8 servers, data copied
python -m experiments.exp4_study          # 10 seeds + cost-of-copying sweep (about 3 minutes)
python scripts/start_servers.py           # 3 real FastAPI nodes (Stage 3)
python -m experiments.exp5_hotkeys        # real traffic, checks the simulator (Stage 3)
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
│   ├── platform.py        # one platform: partitioner + servers + rebalancing cost
│   ├── scenario.py        # the 5 acts, regions, traffic per tick, key names
│   └── run.py             # runs both platforms, writes run.json
├── traffic/
│   └── generator.py       # uniform, hot key, zipf (optional)
├── server/
│   └── app.py             # real FastAPI node (used by exp3 only)
├── experiments/           # exp1 partitioning, exp2 vnodes, exp3 growth, exp4 study (exp5 real servers: Stage 3)
├── demo/                  # static page: replay + averages + charts
├── scripts/               # make_demo.py (one command), start_servers.py (Stage 3)
├── results/
└── tests/
```

All partitioners expose `get_server(key)`, `add_server`, `remove_server`, so the simulator and experiments swap them freely.
Algorithms are plain Python with no FastAPI in them.

## Metrics

- Imbalance = max load / average load. 1.0 is perfect, 3.0 on 3 servers means one server takes everything.
- CV = standard deviation / mean of per-server load.
- Success rate = completed purchases / attempted purchases.
- P95 wait = 95th percentile of time from arrival to completion, for purchases that succeeded. Reported separately for the opening night and for all other shows, because the opening night dominates the overall number.
- Hot share = share of all failed purchases that happen on the server that holds the opening night.
- Keys moved = % of keys whose owner changed after a server was added or removed.

Experiments repeat 30 to 50 runs (different server names or seeds) and report mean and spread.

## Simulation assumptions (we state these in the report)

- Each simulated server has fixed capacity per tick and a bounded queue. Requests over the queue limit are rejected, requests waiting too long time out. This is what makes a server "fail".
- After a server is added, every key that changes owner has to be copied. Each copy costs 25 capacity units on the old owner and on the new owner, spread over 10 seconds. This is our model of data movement, not a measurement.
- Regions are only shown on the page (requests per second by region). Routing is client side by key, so region never decides the server and adds no delay.
- Parameters (capacity, queue size, request rates) are tuned so the story is visible and are listed in `sim/scenario.py`.
- Every run (seed) has its own traffic, its own server names and its own key names. Without the key names, modulo would always be the same single draw and its average would mean nothing. The report uses the averages over 10 runs, not one run.
- The demo replays one run (seed 5). It is picked by a fixed rule in `experiments/exp4_study.py`: the seed whose acts 2 to 5 are closest to the average for all three platforms. Try `python -m sim.run --right consistent_vnodes --seed 3` to see another run.
- Wait times are inside a tick too: a request waits for the queue ahead of it plus its own handling time (1 ms at 1,000 purchases per second), never less. Failed purchases are not in the wait numbers.
- The copy cost (25 units per key) is an assumption, and the result depends on it. That is why the page shows a sweep from 0 to 100: with 0 there is no benefit, with very high cost both sides are swamped.
- A crashed server loses its queue. The dead server cannot send data, so only the servers that receive moved keys pay the copy cost.
- md5 instead of `hash()`: Python randomizes `hash()` per process, so results would change on every run.
- Exp 5 (Stage 3) runs against real FastAPI nodes with `asyncio.sleep` and a semaphore, to check that the simulator behaves like real servers do.

## Presenting it (10 minutes)

| Minutes | Show | Say |
|---|---|---|
| 0 to 1 | Slide: topic and the problem | A ticket sale goes from one small concert to a huge tour. Where does each purchase go? |
| 1 to 4 | Page, section 1: press Play, pause at acts 2, 3, 5 | Act 2: one server saturates on both sides. Act 3: copying the moved keys eats the left side's capacity. Act 5: same when a server dies |
| 4 to 5 | Section 2 | These are averages of 10 runs: no difference in acts 2 and 4, a clear difference in 3 and 5 |
| 5 to 7 | Sections 3 and 4 | Modulo copies the data 4 times while growing, consistent hashing less than once. With free copying the advantage disappears |
| 7 to 8 | Section 5 | 1 virtual node is lopsided and unpredictable, 100 fix it |
| 8 to 9 | Section 6 | 100% of failures are on one server. Placement cannot fix a hot key. Replication or a cache would |
| 9 to 10 | Section 7 | One table: problem, mechanism, measured effect. Limits: simulation, one copy-cost model |

## References

1. Karger et al., Consistent Hashing and Random Trees, STOC 1997
2. DeCandia et al., Dynamo: Amazon's Highly Available Key-value Store, SOSP 2007
3. Mirrokni et al., Consistent Hashing with Bounded Loads, arXiv:1608.01350
4. Leu, Fast Consistent Hashing in Constant Time, arXiv:2307.12448, 2023
5. Coluzzi et al., A survey and comparison of consistent hashing algorithms, ISPASS 2023
6. Makris et al., Load balancing for minimizing the average response time of get operations in distributed key-value stores, ICNSC 2017
