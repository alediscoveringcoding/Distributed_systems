# TicketRush

A simulated ticketing platform (think Ticketmaster) that sells tickets nonstop to users from all over the world.
A small concert goes on sale, then a huge tour is announced. We watch what breaks, and which mechanisms fix it.

Course project for Distributed Systems, topic 19: Partitioning (consistent hashing, rebalancing, hot keys).

## The demo: split screen

Same traffic, same random seed, two platforms side by side.

- Left: the platform with nothing. Modulo hashing, 3 servers.
- Right: the same platform, with one mechanism switched on per replay: baseline, then consistent hashing, then virtual nodes.

Users buy tickets constantly from every region (EU, NA, SA, Asia, Oceania). Each side shows per server: load, queue, rejected purchases, and which server holds the opening night. Plus tickets sold, success rate, P95 wait (opening night and other shows), keys moved.

The page is only the replay and a summary table per act. The averaged results, charts and trade-offs are in [Results](#results) below.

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

## Results

All numbers below are simulated. They are averages over 10 independent runs (each run has its own traffic, server names and key names), mean ± standard deviation. Regenerate them with `python -m experiments.exp4_study`, `exp3_growth`, `exp1_partitioning` and `exp2_vnodes`. Charts are in `results/`.

### The scenario, averaged (success rate of purchases)

| Act | Modulo | Consistent, 1 vnode | Consistent, 100 vnodes | Keys moved (modulo / consistent) |
|---|---|---|---|---|
| 1. Small concert | 100.0% ± 0.0 | 100.0% ± 0.0 | 100.0% ± 0.0 | - |
| 2. Tour announced | 74.1% ± 2.4 | 72.1% ± 11.3 | 75.4% ± 1.7 | - |
| 3. Scale out | 68.9% ± 1.7 | 73.9% ± 7.0 | 76.6% ± 2.5 | 76% / 24% |
| 4. Sale continues | 79.6% ± 2.0 | 76.0% ± 7.2 | 79.1% ± 2.4 | - |
| 5. A server crashes | 68.1% ± 2.2 | 72.5% ± 8.7 | 73.8% ± 3.6 | 74% / 25% |

- Acts 2 and 4 (cluster does not change): the three platforms are within noise. One hot key overloads one server whatever the scheme.
- Acts 3 and 5 (a server is added or lost): consistent hashing with 100 vnodes sells 7.7 and 5.7 points more purchases and moves about 3 times fewer keys.
- With 1 vnode the average looks similar but is unpredictable: ± 7 points between runs in act 3, against ± 2 with 100 vnodes.

### Response time (P95 wait of purchases that succeeded)

| Act | Opening night, modulo | Opening night, consistent + vnodes | Other shows, modulo | Other shows, consistent + vnodes |
|---|---|---|---|---|
| 1. Small concert | 1 ms | 1 ms | 1 ms | 1 ms |
| 2. Tour announced | 238 ms | 237 ms | 230 ms | 229 ms |
| 3. Scale out | 276 ms | 467 ms | 274 ms | 233 ms |
| 4. Sale continues | 234 ms | 234 ms | 223 ms | 224 ms |
| 5. A server crashes | 239 ms | 296 ms | 232 ms | 232 ms |

- In the overloaded acts everyone on the opening-night server waits about the same, even buyers of unrelated shows that live on that server.
- Honest trade-off: after a server is added the new server receives all the moved keys. When the opening night lives there, its wait grows during the 10 seconds of copying (act 3, large spread between runs). Over a crash the same happens to the servers that receive the dead server's keys.

### Rebalancing: growing from 3 to 8 servers (50 runs, 10,000 keys)

| Step | Modulo | 1 vnode | 100 vnodes |
|---|---|---|---|
| 3 to 4 | 75% | 26% | 25% |
| 4 to 5 | 80% | 18% | 20% |
| 5 to 6 | 83% | 18% | 17% |
| 6 to 7 | 86% | 15% | 14% |
| 7 to 8 | 87% | 13% | 12% |
| Total (times the whole dataset is copied) | 4.12x | 0.89x | 0.88x |

Modulo copies the whole dataset about 4.1 times while the cluster grows, consistent hashing about 0.9 times (4.7x less). Chart: `results/exp3_growth.png`.

### Where the advantage comes from: cost of copying one key

Same scenario, with the copy cost varied (default 25 capacity units).

| Copy cost per key | Act 3 modulo | Act 3 consistent + vnodes | Act 5 modulo | Act 5 consistent + vnodes |
|---|---|---|---|---|
| 0 | 79.8% | 79.3% | 74.0% | 74.5% |
| 10 | 77.1% | 78.3% | 72.6% | 74.2% |
| 25 | 68.9% | 76.6% | 68.1% | 73.8% |
| 50 | 66.9% | 73.8% | 68.0% | 73.0% |
| 100 | 66.9% | 70.4% | 68.0% | 70.4% |

With free copying there is no difference. The gap appears as moving data gets expensive and shrinks again when both sides are swamped by copying. The benefit of consistent hashing is the data it does not have to move. The cost is a model assumption, so we show the sweep. Chart: `results/exp4_cost_sweep.png`.

### Load balancing: virtual nodes (3 servers, 50 runs)

| | Modulo | Consistent, 1 vnode | Consistent, 100 vnodes |
|---|---|---|---|
| Imbalance (max / average keys, 1.0 is perfect) | 1.01 ± 0.01 | 1.86 ± 0.43 | 1.09 ± 0.06 |

A fixed cluster is already well balanced by modulo. With one point per server the ring is lopsided. 100 virtual nodes bring it back close to 1.0 and make results repeatable. More in `results/exp2_vnodes.png`.

### The hot key

Share of all failed purchases that happen on the one server holding the opening night:

| Act | Modulo | Consistent + vnodes |
|---|---|---|
| 2. Tour announced | 100% | 100% |
| 3. Scale out | 86% | 100% |
| 4. Sale continues | 100% | 100% |
| 5. A server crashes | 92% | 100% |

It gets about 1,200 purchases per second and can do 1,000. No way of placing keys fixes a key that is bigger than a server. Replication or a cache in front of that key would help; they are outside this project, whose topic is partitioning.

### What each mechanism fixes

| Problem | Mechanism | What we measured |
|---|---|---|
| Adding or losing a server reshuffles almost everything | Consistent hashing | Keys moved 76% to 24% (add), 74% to 25% (crash). Growing 3 to 8: 4.1x to 0.9x of the data copied |
| Few points on the ring: uneven and unpredictable | Virtual nodes | Imbalance 1.86 to 1.09. Spread of results in act 3: ± 7 to ± 2 points |
| Purchases lost while the cluster changes | Both together | Success in act 3: 68.9% to 76.6%. Act 5: 68.1% to 73.8% |
| One show bigger than a server | None of these (needs replication or a cache) | 100% of failures on one server in act 2, with or without the mechanisms |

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
| Evaluation: server load, key movement, response time | Load bars, keys moved, P95 wait split into opening night and other shows (demo, Results). Exp 5 checks response time on real servers |

## Quick start

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
pytest

python -m scripts.make_demo                   # builds the replay (reuses results/exp4_study.json, about 20 seconds)
python -m scripts.make_demo --study           # also reruns the 10-run study first (about 3 minutes)
```

Then open `demo/index.html` in a browser (double click works, no server needed).

`make_demo` plays the scenario in virtual time and writes `demo/out/run.js`. The page replays it with play, pause and a scrubber. The replay is the run closest to the 10-run average (a fixed rule, see assumptions).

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
| 1 to 5 | Demo: press Play, pause at acts 2, 3, 5 | Act 2: one server saturates on both sides. Act 3: copying the moved keys eats the left side's capacity. Act 5: same when a server dies |
| 5 to 6 | Slide: averages table (Results) | Averages of 10 runs: no difference in acts 2 and 4, a clear one in 3 and 5 |
| 6 to 8 | Slides: growth 3 to 8 chart and copy-cost sweep | Modulo copies the data 4 times while growing, consistent hashing less than once. With free copying the advantage disappears |
| 8 to 9 | Slide: 1 vs 100 vnodes, hot key share | 1 virtual node is lopsided and unpredictable. 100% of failures are on one server: placement cannot fix a hot key |
| 9 to 10 | Slide: problem, mechanism, measured effect | Limits: simulation, one copy-cost model |

## References

1. Karger et al., Consistent Hashing and Random Trees, STOC 1997
2. DeCandia et al., Dynamo: Amazon's Highly Available Key-value Store, SOSP 2007
3. Mirrokni et al., Consistent Hashing with Bounded Loads, arXiv:1608.01350
4. Leu, Fast Consistent Hashing in Constant Time, arXiv:2307.12448, 2023
5. Coluzzi et al., A survey and comparison of consistent hashing algorithms, ISPASS 2023
6. Makris et al., Load balancing for minimizing the average response time of get operations in distributed key-value stores, ICNSC 2017
