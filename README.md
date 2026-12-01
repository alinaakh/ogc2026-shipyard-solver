# The Grand Shipyard Puzzle: OGC 2026 Solver

**3rd Place out of 958 teams, Optimization Grand Challenge 2026**

Organized by **LG CNS** and the **Korean Institute of Industrial Engineers (KIIE)** | Team *Issyk Cool*

This repository presents our optimization solver for a real-world shipyard scheduling and spatial packing problem introduced in the Optimization Grand Challenge 2026.

The solver jointly determines the bay assignment, orientation, spatial position, entry date, and exit date of each ship block. It handles instances containing 100 to 250 irregularly shaped, multi-layer blocks under strict computational time limits of 60 to 900 seconds on four CPU cores.

Our approach combines failure-aware Large Neighborhood Search (LNS), conservative raster-based geometry, evolutionary search, and mathematical optimization.

[**Technical Report (PDF)**](https://github.com/alinaakh/ogc2026-shipyard-solver/blob/main/report/OGC2026_TechReport.pdf)

## The Problem

Ship blocks are three-dimensional objects represented by multiple layers of non-convex polygons. The goal is to determine where and when each block should be placed within a set of rectangular assembly bays, subject to the following constraints:

- **Geometric feasibility.** Blocks occupying the same bay at the same time must not overlap at any shared layer. Contact along polygon boundaries is permitted.
- **Crane accessibility.** Blocks enter and leave bays through vertical crane movements. During insertion or removal, each layer of a block must clear the layers of surrounding blocks at or above its height. Consequently, the sequence of operations performed on the same day affects feasibility.
- **Temporal constraints.** Each block has a release date, a required processing duration, and a due date. A block may remain in a bay beyond its required processing time if surrounding blocks prevent its removal.

The objective is to minimize a weighted combination of three criteria:

- **Total tardiness:** cumulative delay beyond the blocks' due dates.
- **Workload imbalance:** the maximum difference in utilization-adjusted workloads between bays.
- **Preference loss:** the penalty associated with assigning blocks to less-preferred bays.

```math
\begin{aligned}
\min \quad
&\underbrace{w_1\sum_i\max(0,\mathrm{EXIT}_i-D_i)}_{\text{Total tardiness}}\\[8pt]
+&\underbrace{w_2\max_{j_1\neq j_2}
\left|u_{j_1}\sum_{i\in j_1}L_i-
u_{j_2}\sum_{i\in j_2}L_i\right|}_{\text{Workload imbalance}}\\[8pt]
+&\underbrace{w_3\sum_i
\left(S_i^{\max}-S_{i,\mathrm{bay}(i)}\right)}_{\text{Preference loss}}
\end{aligned}
```

A major challenge is the interdependence between spatial and temporal decisions. A placement that is geometrically feasible and locally optimal today may prevent other blocks from entering or leaving the bay later, resulting in cascading delays.

Solutions are evaluated on hidden instances under strict time limits. Infeasible solutions and runs exceeding the time limit are ranked below all feasible solutions.

## Solver Architecture

<p align="center"><img src="assets/architecture.png" width="820" alt="Solver architecture diagram"></p>

The solver integrates several complementary optimization techniques within a unified geometric search framework. Rather than switching between independent solvers, we adapt the search configuration to the characteristics of each instance.

### 1. Instance-adaptive parameter selection

A lightweight classifier characterizes each instance using two statistics: peak space-time utilization and median processing time.

These statistics determine the parameter configuration of the search engine, allowing it to adapt to different levels of congestion and scheduling complexity without requiring separate implementations.

### 2. Mathematical optimization for search guidance

CP-SAT models for bay assignment and day-level scheduling, together with an optional global Mixed-Integer Programming (MIP) relaxation, provide guidance for the heuristic search.

The resulting solutions inform candidate move selection without replacing exact geometric feasibility checks. The CP-SAT assignment model additionally provides a certified lower bound on the objective of any zero-tardiness schedule.

### 3. Parallel multi-island search

Four parallel search processes explore different regions of the solution space. Each starts with greedy construction, followed by iterative ruin-and-recreate LNS.

The search incorporates ten destroy operators and uses Simulated Annealing or Late Acceptance Hill Climbing (LAHC) as acceptance criteria. Two of the four islands additionally employ a Biased Random-Key Genetic Algorithm (BRKGA) to optimize the order in which blocks are placed during construction.

### 4. Schedule refinement

Once a promising spatial configuration has been identified, CP-SAT further optimizes entry dates while keeping block positions and orientations fixed.

This refinement is performed independently for each bay. A modified schedule is accepted only after exact feasibility verification.

### 5. Feasibility verification and recovery

Every final solution is validated using both the official competition checker and an independently implemented exact-integer feasibility checker.

If validation fails, the solver performs a time-bounded repair procedure, followed, if necessary, by a guaranteed-feasible fallback strategy.

All eight instances in the final competition round were solved successfully within the computational limits.

## Key Technical Contributions

### Failure-Aware Large Neighborhood Search

In conventional ruin-and-recreate LNS, a subset of blocks is removed from the current solution and subsequently reinserted to construct a potentially better configuration.

Our profiling revealed a significant computational bottleneck: approximately two-thirds of repair attempts failed, typically after completing around 70% of the reinsertion process. As a result, a substantial proportion of the computational budget was spent constructing partial solutions that were ultimately discarded.

To address this problem, we introduced two adaptive mechanisms that allow the solver to learn from previous repair failures.

**Failure-aware reinsertion ordering.** Rather than following a fixed reinsertion strategy, the solver prioritizes blocks that are most likely to cause repair failure. Each block is assigned a criticality score based on an exponentially decaying history of the repair failures it caused, supplemented by structural indicators such as:

- The number of bays in which the block can be placed.
- The available slack in its scheduling window.
- The amount of spatial capacity it occupies or obstructs.

By reinserting difficult blocks earlier, the solver can identify unsuccessful repair attempts before investing substantial computational effort in them.

**Adaptive neighborhood size selection.** Instead of sampling the number of removed blocks from a fixed, manually selected range, the solver maintains multiplicative weights over candidate neighborhood sizes, adapting the selection strategy based on search feedback.

Together, these mechanisms achieved:

- A reduction in the average number of insertions performed before an aborted repair from **10.6 to 3.6**.
- **1.8 times more LNS iterations** under the same insertion budget.
- A **13.31% improvement in objective value** across 48 paired experimental runs, with 44 wins, 3 losses, and 1 tie.

<p align="center"><img src="assets/failure_aware_lns.png" width="760" alt="Failure-aware LNS ablation results"></p>

### Three-Valued Conservative Raster Geometry

Repeated geometric feasibility checks are among the most computationally expensive operations in spatial packing, particularly when dealing with irregular, non-convex polygons.

To accelerate these checks without compromising feasibility, we developed a conservative raster representation that approximates each polygonal layer using two sets of grid cells:

- **Outer raster:** all cells intersected by the polygon.
- **Inner raster:** cells fully covered by the polygon.

Using these representations, a candidate placement is classified into one of three categories:

1. **Certainly feasible:** the raster representations establish that no collision occurs.
2. **Certainly infeasible:** the raster representations establish that a collision occurs.
3. **Uncertain:** the raster representations alone cannot determine whether the placement is feasible.

Only uncertain cases require an exact triangle-based intersection test using scaled integer coordinates.

This approach resolves **96.6% of placement feasibility checks using integer grid operations alone**, substantially reducing the need for expensive exact geometric computations.

The raster approximation is conservative: uncertain placements are not accepted without exact verification. Performance-critical operations are implemented using Numba-compiled bit-grid kernels, eliminating floating-point comparisons from the feasibility decision process.

<p align="center"><img src="assets/raster_geometry.png" width="560" alt="Three-valued raster geometry illustration"></p>

### Deterministic Experimental Methodology

Evaluating individual mechanisms within a time-limited stochastic optimization algorithm is challenging. Differences in execution time can change the number of search iterations, alter search trajectories, and confound comparisons between algorithmic variants.

Because our solver consults the wall clock at multiple stages of the search, conventional time-based A/B experiments were particularly sensitive to variations in machine load.

To isolate the effects of individual mechanisms, we replaced the wall-clock stopping criterion with a deterministic insertion budget during controlled experiments. We also included a null-effect control in each experiment to verify that the methodology did not introduce artificial performance differences.

This experimental framework achieved a measured noise floor of **0.00% in the null-effect controls** and revealed that five mechanisms previously identified as beneficial through time-based experiments had no measurable effect.

The technical report documents both positive and negative experimental results, including ablation studies and the measured contributions of individual solver components.

## Results

### Final Competition Round

Our solver achieved third place among 958 participating teams. All eight hidden instances in the final round returned feasible solutions on the official evaluation server.

| Instance | Objective value |
|---|---:|
| P1 | 1,966,305 |
| P2 | 17,559,653 |
| P3 | 4,573,577 |
| P4 | 4,138,332 |
| P5 | 5,804,441 |
| P6 | 880,404 |
| P7 | 15,810,170 |
| P8 | 15,759,177 |

### Failure-Aware LNS: Performance on Preliminary Competition Instances

We additionally evaluated the failure-aware LNS framework on the hidden preliminary-round instances released after the preliminary round.

Each experiment was conducted using the official time limit on four CPU cores. The reported objective values are averaged over three paired runs, comparing the solver with and without the failure-aware LNS mechanisms.

Lower objective values indicate better solutions.

| Instance | Blocks | Bays | Time limit | Without | With | Reduction |
|---|---:|---:|---:|---:|---:|---:|
| 1 | 100 | 3 | 60 s | 11,280 | 11,280 | 0.00% |
| 2 | 150 | 2 | 120 s | 31,368 | 31,368 | 0.00% |
| 3 | 200 | 3 | 240 s | 77,657 | 75,087 | 3.31% |
| 4 | 150 | 3 | 480 s | 2,266,156 | 1,885,472 | 16.80% |
| 5 | 200 | 4 | 600 s | 9,695,290 | 8,353,875 | 13.84% |
| 6 | 250 | 3 | 900 s | 27,101,669 | 25,022,290 | 7.67% |
| **Total** | | | | **39,183,420** | **35,379,372** | **9.71%** |

The failure-aware mechanisms improved performance on all four larger instances while maintaining the same solution quality on the two smaller instances.

Across the six instances, the mechanisms reduced the aggregate objective value by **9.71%**, with the largest individual improvement reaching **16.80%**.

## Running the Solver

The solver requires Python 3.12, matching the official competition evaluation environment.

Install the required dependencies:

```bash
pip install -r requirements.txt
```

Run the solver on a problem instance:

```bash
python run.py path/to/instance.json --timelimit 60 --out solution.json
```

The command-line runner invokes the official competition entry point, `algorithm(prob_info, timelimit)`, and validates the returned solution using the official feasibility checker.

The original competition instances are not redistributed in this repository.

## Repository Structure

| File or directory | Description |
|---|---|
| `myalgorithm.py` | Official competition entry point |
| `run.py` | Command-line runner and solution validation |
| `_ogc/driver.py` | Instance classification, adaptive parameter selection, time management, and recovery |
| `_ogc/ogc_search.py` | Greedy construction and failure-aware LNS |
| `_ogc/ogc_kernels.py` | Numba-compiled raster geometry and bit-grid kernels |
| `_ogc/geo.py`, `_ogc/feas.py` | Exact integer geometry and independent feasibility verification |
| `_ogc/crane.py` | Partial-order representation of crane operation constraints |
| `_ogc/ogc_state.py` | Incremental solution state with O(1) insertion and removal operations |
| `_ogc/ogc_brkga.py` | Evolutionary optimization of construction order |
| `_ogc/ogc_assign.py`, `ogc_guide.py`, `ogc_dayguide.py`, `ogc_globalguide.py` | CP-SAT and MIP relaxations, search guidance, and certified assignment bounds |
| `_ogc/ogc_retime.py` | CP-SAT-based schedule refinement with fixed spatial configurations |
| `_ogc/ogc_solve.py` | Parallel multi-island search coordination |
| `_ogc/ogc_fallback.py` | Guaranteed-feasible fallback construction |
| `_ogc/official_checker.py` | Official feasibility checker provided by the competition organizers |
| `report/` | Technical report and detailed experimental analysis |

The solver comprises approximately 10,000 lines of Python and uses only dependencies available in the official competition evaluation environment.
