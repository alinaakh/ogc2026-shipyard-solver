# OGC 2026 Shipyard Solver

This is our solver for the Optimization Grand Challenge 2026, organized by LG CNS and the Korean Institute of Industrial Engineers (KIIE). Our team, Issyk Cool, won 3rd place.

The full write-up is in the [technical report](report/OGC2026_TechReport.pdf).

## The problem

The competition problem comes from shipbuilding. A ship is built from large structural blocks, and each block is assembled inside a rectangular workspace called a bay. Blocks have irregular 3D shapes, made of several stacked polygon layers, and several blocks share the same bay at the same time.

For every block we have to decide which bay it goes to, how it is rotated, where exactly it sits, and on which days it enters and leaves. A solution is only valid if:

- blocks that are in the same bay on the same day do not overlap on any layer (touching edges is allowed)
- the crane can lower each block in and lift it out vertically without hitting anything, which means the order of moves within a day matters
- each block enters after its release date and stays at least its processing time

The objective is a weighted sum of three things: total tardiness against due dates, workload imbalance between bays, and how far blocks are from their preferred bays:

$$
\min \; w_1 Z_1 + w_2 Z_2 + w_3 Z_3
$$

$$
Z_1 = \sum_{i \in N} \max\left(0,\ \mathrm{EXIT}_i - D_i\right), \qquad
Z_2 = \left\lceil \max_{j_1 \neq j_2} \left| u_{j_1} \sum_{i \in N(j_1)} L_i \;-\; u_{j_2} \sum_{i \in N(j_2)} L_i \right| \right\rceil, \qquad
Z_3 = \sum_{j \in M} \sum_{i \in N(j)} \left( S_i^{\max} - S_{ij} \right)
$$

Here $D_i$ is the due date of block $i$, $L_i$ its workload, $S_{ij}$ its preference score for bay $j$, $N(j)$ the set of blocks assigned to bay $j$, and $u_j$ is the average bay area divided by the area of bay $j$.

Instances have 100 to 250 blocks and 2 to 4 bays. The solver gets 4 CPU cores and a time limit between 1 and 15 minutes, and a crash or an infeasible answer scores worse than any valid one.

## How the solver works

<p align="center"><img src="assets/architecture.png" width="820" alt="Solver architecture"></p>

At the core is a single search engine: a greedy construction followed by a ruin-and-recreate large neighbourhood search (LNS). Everything else is built around it.

1. First, the solver looks at two cheap statistics of the instance (how crowded the bays get over time and the median processing time) and uses them to set the engine's parameters. We found this worked better than keeping several separate solvers and picking one.
2. Next, it solves a few geometry-free models with CP-SAT: one for bay assignment and one for entry days. These don't decide anything directly. They only guide which moves the search tries. The assignment model also gives a proven lower bound for schedules with zero tardiness, which told us how much room for improvement each instance had.
3. Four search islands then run in parallel, one per core. They share the same engine but use different acceptance rules and guidance, and two of them use a genetic algorithm (BRKGA) to search over the order in which blocks are placed during construction.
4. After the search, the best solution's positions are frozen and CP-SAT re-optimizes the entry days bay by bay. A change is kept only if it passes exact re-checking.
5. Finally, the result is verified by the official checker and by our own independent checker. If something fails, the solver repairs it or falls back to a simple solution that is always feasible. In the final round all 8 instances came back valid.

### Main ideas

**Failure-aware LNS.** When we profiled the search, we found that about two out of three repair attempts failed, usually around 70% of the way through reinserting the removed blocks. All the work done before the failure was wasted. We fixed this in two ways. First, we reinsert the blocks most likely to fail first, so a bad repair fails early and cheaply. "Likely to fail" is tracked by counting how often each block recently caused a failure, plus simple signals like how few bays it fits in and how tight its time window is. Second, instead of picking the number of removed blocks from a fixed range, the solver learns which sizes tend to lead to accepted moves.

Together these cut the average work done before a failure from 10.6 to 3.6 insertions, gave about 1.8 times more LNS iterations in the same budget, and improved the objective by 13.31% (better on 44 of 48 paired runs).

<p align="center"><img src="assets/failure_aware_lns.png" width="760" alt="Failure-aware LNS results"></p>

**Fast and exact geometry.** Positions are integers and the bays are small, so we work on a grid. Each polygon layer is stored as two sets of cells: cells it touches at all, and cells it covers completely. With these, most placement checks can be answered by grid lookups alone: the spot is clearly free, or clearly blocked. Only the few unclear cases near polygon edges go to an exact triangle overlap test. In our measurements 96.6% of checks never needed the exact test. Since coordinates have at most four decimals, the exact test runs on scaled integers, so there are no floating point rounding issues. The heavy code is compiled with Numba.

<p align="center"><img src="assets/raster_geometry.png" width="560" alt="Grid-based geometry check"></p>

**Careful experiments.** The search adjusts itself based on elapsed time, so comparing two versions by wall-clock time gave misleading results whenever the machine was busy. We switched to a fixed budget of insertions and always ran a control arm that should show no change. With this setup, five ideas that had looked like improvements turned out to do nothing. The report lists all the ideas we tried and dropped, with their measured effect.

## Results

Final round, 8 hidden instances, scores returned by the evaluation server (lower is better):

| | P1 | P2 | P3 | P4 | P5 | P6 | P7 | P8 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| objective | 1,966,305 | 17,559,653 | 4,573,577 | 4,138,332 | 5,804,441 | 880,404 | 15,810,170 | 15,759,177 |

The 6 hidden instances from the preliminary round were published afterwards, so we could rerun them locally at their official time limits. The table shows the average of 3 runs, without and with the failure-aware LNS:

| # | blocks | bays | time limit | without | with | change |
|---|---:|---:|---:|---:|---:|---:|
| 1 | 100 | 3 | 60 s | 11,280 | 11,280 | same |
| 2 | 150 | 2 | 120 s | 31,368 | 31,368 | same |
| 3 | 200 | 3 | 240 s | 77,657 | 75,087 | -3.31% |
| 4 | 150 | 3 | 480 s | 2,266,156 | 1,885,472 | -16.80% |
| 5 | 200 | 4 | 600 s | 9,695,290 | 8,353,875 | -13.84% |
| 6 | 250 | 3 | 900 s | 27,101,669 | 25,022,290 | -7.67% |
| total | | | | 39,183,420 | 35,379,372 | -9.71% |

## Running the code

You need Python 3.12 (the version used on the evaluation server).

```bash
pip install -r requirements.txt
python run.py path/to/instance.json --timelimit 60 --out solution.json
```

`run.py` calls the competition entry point `algorithm(prob_info, timelimit)`, then checks the solution with the official checker and prints the objective. The competition instances belong to the organizers, so they are not included here.

## Code structure

```
myalgorithm.py          competition entry point
run.py                  runs one instance and checks the result
_ogc/
  driver.py             instance profiling, parameter presets, time budget, safety checks
  ogc_search.py         greedy construction and LNS
  ogc_kernels.py        Numba grid and placement kernels
  geo.py, feas.py       exact geometry and our own feasibility checker
  crane.py              crane move ordering
  ogc_state.py          solution state with fast insert and remove
  ogc_brkga.py          genetic algorithm over construction order
  ogc_assign.py, ogc_guide.py, ogc_dayguide.py, ogc_globalguide.py
                        CP-SAT and MIP guidance models, assignment lower bound
  ogc_retime.py         CP-SAT re-timing with fixed positions
  ogc_solve.py          parallel islands
  ogc_fallback.py       always-feasible fallback
  official_checker.py   feasibility checker provided by the organizers
report/                 technical report
```

The code is about 10,000 lines of Python and only uses packages available in the competition environment.

## Credits

Team Issyk Cool. The problem statement and the official checker were provided by the OGC 2026 organizing committee. All rights to the solver code are reserved by the authors.
