# The Grand Shipyard Puzzle: OGC 2026 Solver

**🥉 3rd Place, Optimization Grand Challenge 2026**, organized by **LG CNS** and the **Korean Institute of Industrial Engineers (KIIE)**. Team *Issyk Cool*.

This solver handles the spatial block-scheduling problem posed by the competition. Each instance comes from a real shipyard. For every ship block, the solver picks a bay, an orientation, an integer position, and the days the block enters and leaves. It does this for 100–250 irregular, multi-layer blocks under a hard wall-clock limit (60–900 s on 4 cores).

📄 **[Technical report (PDF)](report/OGC2026_TechReport.pdf)**

---

## The problem

Ship blocks are 3-D objects built from stacked, non-convex polygonal layers. They must be packed into rectangular bays over time:

- **Geometry.** Blocks present in the same bay on the same day may not overlap at any shared layer level. Boundaries may touch.
- **Crane access.** Every entry and exit is a vertical lift. A block's layer *l* must clear every other block's layers at level ≥ *l*, so the **order** of same-day operations matters.
- **Time.** Each block has a release date, a processing time, and a due date. A block may need to stay past its processing time if other blocks are in the way.

The objective to minimize is

$$\min\; w_1 \underbrace{\textstyle\sum_i \max(0,\ \text{EXIT}_i - D_i)}_{\text{tardiness}} \;+\; w_2 \underbrace{\max_{j_1\neq j_2}\Big|u_{j_1}\!\!\sum_{i\in j_1}\!L_i - u_{j_2}\!\!\sum_{i\in j_2}\!L_i\Big|}_{\text{workload imbalance}} \;+\; w_3 \underbrace{\textstyle\sum_i (S_i^{\max}-S_{i,\text{bay}(i)})}_{\text{preference loss}}$$

Results are scored on hidden instances. An infeasible or timed-out run scores worse than any feasible one.

## Approach

<p align="center"><img src="assets/architecture.png" width="820" alt="Solver architecture"></p>

The solver is one geometric search engine, wrapped in layers that steer it but can never make the result worse:

1. **Profile → knob vector.** A millisecond classifier maps two instance statistics (peak space-time utilization, median processing time) to a *parameter vector* for a single engine, instead of choosing between engines. Knob vectors compose; engine indices do not.
2. **Relaxations that steer.** CP-SAT bay-assignment and day-level relaxations, plus an optional global MIP, bias which moves get proposed. A CP-SAT assignment model also gives a **certified lower bound** on any zero-tardiness schedule.
3. **Four-island search.** Each core runs greedy construction followed by ruin-and-recreate LNS (simulated annealing / LAHC acceptance, ten destroy operators). Two islands use a **BRKGA** to search over the construction order.
4. **Exact polish.** With geometry frozen, CP-SAT re-times entry days one bay at a time. A change is committed only after exact re-verification.
5. **Certification.** The output is checked twice, by the official checker and by an independent exact-integer oracle. If either check fails, a bounded repair runs, then a guaranteed-feasible fallback. Every run in the final round returned a valid solution.

### Key ideas

**Failure-aware LNS (the main contribution).** Profiling showed that 2 of 3 repair attempts aborted, on average ~70 % of the way through reinsertion, so most of the work was thrown away. We added two bookkeeping mechanisms:
- **Fail-fast repair order.** Removed blocks are reinserted most-critical first. Criticality is an online, decaying count of the aborts each block caused. It is backed by cheap proxies: how many bays admit the block, how much slack its time window has, and how much space it blocks.
- **Learned ruin size.** Multiplicative weights over destroy sizes replace a hand-picked range.

Together, these cut the insertions built before an abort from 10.6 to 3.6, gave **1.8× more LNS iterations** at the same insertion budget, and improved the objective by **−13.31 %** (44 wins / 3 losses over 48 paired runs).

<p align="center"><img src="assets/failure_aware_lns.png" width="760" alt="Failure-aware LNS ablation"></p>

**Three-valued conservative raster geometry.** Each layer polygon is clipped to two cell sets: *outer* cells (touched) and *inner* cells (fully covered). A placement probe is then *certainly free*, *certainly blocked*, or *uncertain*. Only the uncertain cases go to an exact triangle test on scaled integers, and they are rare: **96.6 %** of probes are settled by integer grid arithmetic alone. Every uncertain case resolves toward "blocked", so the shortcut never admits an infeasible placement. All hot paths are Numba-compiled bit-grid kernels with no floating-point comparisons on the decision path.

<p align="center"><img src="assets/raster_geometry.png" width="560" alt="Three-valued raster"></p>

**Deterministic experimental methodology.** The search reads the wall clock in three places, so a timed A/B test is *biased* by machine load, not merely noisy. We replaced the wall clock with a deterministic insertion budget and ran a provably-null arm in every experiment. This brought the noise floor to exactly 0.00 % and showed that **five mechanisms** a timed A/B had "confirmed" did nothing. The report documents every negative result in full, with measured effects.

## Results

**Final round (hidden instances, evaluation server).** All 8 instances returned valid solutions:

| | P1 | P2 | P3 | P4 | P5 | P6 | P7 | P8 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| objective | 1,966,305 | 17,559,653 | 4,573,577 | 4,138,332 | 5,804,441 | 880,404 | 15,810,170 | 15,759,177 |

**Preliminary hidden instances** were released after that round. Each row runs at the official time limit on 4 cores and shows the mean of 3 paired runs, with and without failure-aware LNS:

| # | blocks | bays | limit | without | with | Δ |
|---|---:|---:|---:|---:|---:|---:|
| 1 | 100 | 3 | 60 s | 11,280 | 11,280 | tie |
| 2 | 150 | 2 | 120 s | 31,368 | 31,368 | tie |
| 3 | 200 | 3 | 240 s | 77,657 | 75,087 | −3.31 % |
| 4 | 150 | 3 | 480 s | 2,266,156 | 1,885,472 | −16.80 % |
| 5 | 200 | 4 | 600 s | 9,695,290 | 8,353,875 | −13.84 % |
| 6 | 250 | 3 | 900 s | 27,101,669 | 25,022,290 | −7.67 % |
| | | | | **39,183,420** | **35,379,372** | **−9.71 %** |

## Running it

Requires Python 3.12, the same version as the evaluation server.

```bash
pip install -r requirements.txt
python run.py path/to/instance.json --timelimit 60 --out solution.json
```

`run.py` calls the competition entry point `algorithm(prob_info, timelimit)` and checks the returned solution with the official feasibility checker. Competition instances are not redistributed here.

## Repository layout

```
myalgorithm.py          competition entry point
run.py                  command-line runner and checker
_ogc/
  driver.py             classifier, knob presets, time budgeting, safety tail
  ogc_search.py         greedy construction and failure-aware LNS
  ogc_kernels.py        Numba raster / bit-grid placement kernels
  geo.py, feas.py       exact integer geometry and independent feasibility oracle
  crane.py              crane-order constraint as a partial order
  ogc_state.py          incremental solution state (O(1) insert/remove)
  ogc_brkga.py          BRKGA over construction order
  ogc_assign.py, ogc_guide.py, ogc_dayguide.py, ogc_globalguide.py
                        CP-SAT / MIP relaxations and certified assignment bound
  ogc_retime.py         CP-SAT retiming at frozen geometry
  ogc_solve.py          multi-process island orchestration
  ogc_fallback.py       guaranteed-feasible fallback
  official_checker.py   organizers' feasibility checker (utils.py)
report/                 technical report
```

About 10k lines of Python. The solver uses no dependencies beyond the competition's evaluation environment.

---

Team *Issyk Cool*. Problem and checker © OGC 2026 Organizing Committee. Source code © the authors, all rights reserved.
