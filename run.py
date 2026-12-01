"""Solve one OGC 2026 instance and verify the result with the official checker.

Usage:
    python run.py path/to/instance.json [--timelimit 60] [--out solution.json]
"""
import argparse
import json
import time

from myalgorithm import algorithm
from _ogc.official_checker import check_feasibility


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("instance", help="instance JSON in the competition format")
    ap.add_argument("--timelimit", type=float, default=60, help="wall-clock limit in seconds (default 60)")
    ap.add_argument("--out", help="optional path to write the solution JSON")
    args = ap.parse_args()

    with open(args.instance) as f:
        prob = json.load(f)

    t0 = time.time()
    sol = algorithm(prob, timelimit=args.timelimit)
    elapsed = time.time() - t0

    res = check_feasibility(prob, sol)
    print(f"instance   : {prob.get('name', args.instance)}")
    print(f"blocks/bays: {len(prob['blocks'])} / {len(prob['bays'])}")
    print(f"time       : {elapsed:.1f} s (limit {args.timelimit:g} s)")
    print(f"feasible   : {res['feasible']}")
    if res["feasible"]:
        print(f"objective  : {res['objective']:,.0f}  "
              f"(tardiness {res['obj1']:g}, imbalance {res['obj2']:g}, preference {res['obj3']:g})")
    else:
        print("violations :", res.get("violations"))

    if args.out:
        with open(args.out, "w") as f:
            json.dump(sol, f)


if __name__ == "__main__":
    main()
