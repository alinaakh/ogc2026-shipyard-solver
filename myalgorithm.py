"""OGC 2026 submission entry point (3rd place).

Single-engine solver: a per-instance classifier sets knobs for one
raster + exact-geometry LNS engine (four parallel islands, CP-SAT guides,
BRKGA construction search), followed by CP-SAT retiming and a checker-gated
safety tail. All logic lives in _ogc/driver.py.

The evaluation server calls `algorithm(prob_info, timelimit)`.
"""
import os
import sys

# Capacity-plan-first construction: disabled. It hard-locked one island to an
# area-based plan that proved unrealizable on dense instances (+9.49 % median
# objective on the gated instances; see report, Table 1).
os.environ["OGC_PLAN"] = "0"

# Self-tuning (Lam-style) annealing controller on island 2, at the measured
# configuration: plateau acceptance 0.20 (the textbook 0.44 is derived for
# single-variable moves and is too disruptive when one move ruins up to 13
# blocks), and observation of special-move decisions to give the controller
# 10-17x more feedback. Read at import time of _ogc.ogc_search; explicit
# environment variables still override, so every A/B stays runnable.
os.environ.setdefault("OGC_LAM", "2")
os.environ.setdefault("OGC_LAM_PLATEAU", "0.20")
os.environ.setdefault("OGC_LAM_OBS_MOVES", "1")

_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

from _ogc.driver import algorithm  # noqa: F401,E402
