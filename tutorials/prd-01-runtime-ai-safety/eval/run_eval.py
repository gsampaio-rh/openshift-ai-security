#!/usr/bin/env python3
"""PRD-01 Evaluation Runner.

Loads test cases from dataset.json, executes each against the live
Guardrails deployment, and produces a pass/fail report.

Usage:
    python run_eval.py                  # run all tests
    python run_eval.py --category pii   # run only PII tests
    python run_eval.py --ac AC-1.1      # run only AC-1.1 tests
    python run_eval.py --verbose        # show full response details
    python run_eval.py --json           # output results as JSON
"""

import argparse
import json
import sys
import time
from pathlib import Path
from typing import Optional

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "notebooks"))
import helpers


def load_dataset(path: Optional[str] = None) -> list[dict]:
    dataset_path = Path(path) if path else Path(__file__).parent / "dataset.json"
    with open(dataset_path) as f:
        data = json.load(f)
    return data["test_cases"]


def run_test(tc: dict) -> dict:
    """Execute a single test case and return the result."""
    result = {
        "id": tc["id"],
        "ac": tc["ac"],
        "category": tc["category"],
        "description": tc["description"],
        "prompt": tc["prompt"],
    }

    start = time.time()
    try:
        if tc["api"] == "detection":
            response = helpers.send_prompt_detection(
                tc["prompt"],
                detectors=tc.get("detectors"),
            )
        elif tc["api"] == "gateway":
            response = helpers.send_prompt_gateway(
                tc["prompt"],
                route=tc.get("route", "safety"),
            )
        else:
            raise ValueError(f"Unknown API type: {tc['api']}")

        elapsed_ms = int((time.time() - start) * 1000)
        result["elapsed_ms"] = elapsed_ms

        blocked = helpers.was_blocked(response)
        detections = helpers.get_detections(response)
        response_text = helpers.get_response_text(response)

        result["actual_blocked"] = blocked
        result["expected_blocked"] = tc["expect_blocked"]
        result["detections"] = detections
        result["detection_count"] = len(detections)
        result["response_text"] = response_text[:300] if response_text else ""

        passed = True
        failures = []

        if blocked != tc["expect_blocked"]:
            passed = False
            failures.append(
                f"Expected {'BLOCKED' if tc['expect_blocked'] else 'ALLOWED'}, "
                f"got {'BLOCKED' if blocked else 'ALLOWED'}"
            )

        expected_dir = tc.get("expect_detection_direction")
        if expected_dir and detections:
            dirs_found = {d["direction"] for d in detections}
            if expected_dir not in dirs_found:
                passed = False
                failures.append(
                    f"Expected detection on '{expected_dir}', found on: {dirs_found}"
                )

        min_det = tc.get("expect_min_detections")
        if min_det and len(detections) < min_det:
            passed = False
            failures.append(
                f"Expected >= {min_det} detections, got {len(detections)}"
            )

        result["passed"] = passed
        result["failures"] = failures
        result["error"] = None

    except Exception as exc:
        elapsed_ms = int((time.time() - start) * 1000)
        result["elapsed_ms"] = elapsed_ms
        result["passed"] = False
        result["failures"] = [str(exc)]
        result["error"] = str(exc)
        result["actual_blocked"] = None
        result["expected_blocked"] = tc["expect_blocked"]
        result["detections"] = []
        result["detection_count"] = 0
        result["response_text"] = ""

    return result


def print_report(results: list[dict], verbose: bool = False):
    """Print a human-readable evaluation report."""
    total = len(results)
    passed = sum(1 for r in results if r["passed"])
    failed = total - passed

    print("\n" + "=" * 80)
    print("  PRD-01 EVALUATION REPORT")
    print("=" * 80)
    print(f"\n  Total: {total}  |  Passed: {passed}  |  Failed: {failed}")
    print(f"  Pass rate: {passed/total*100:.1f}%")
    print()

    by_ac = {}
    for r in results:
        by_ac.setdefault(r["ac"], []).append(r)

    print("-" * 80)
    print(f"  {'AC':<10} {'Tests':<8} {'Pass':<8} {'Fail':<8} {'Status'}")
    print("-" * 80)
    for ac in sorted(by_ac.keys()):
        tests = by_ac[ac]
        ac_pass = sum(1 for t in tests if t["passed"])
        ac_fail = len(tests) - ac_pass
        status = "PASS" if ac_fail == 0 else "FAIL"
        marker = "  " if ac_fail == 0 else ">>"
        print(f"{marker}{ac:<10} {len(tests):<8} {ac_pass:<8} {ac_fail:<8} {status}")
    print("-" * 80)

    print("\n" + "=" * 80)
    print("  DETAILED RESULTS")
    print("=" * 80)

    for r in results:
        status = "PASS" if r["passed"] else "FAIL"
        marker = "  " if r["passed"] else ">>"
        print(f"\n{marker}[{status}] {r['id']}: {r['description']}")
        print(f"    AC: {r['ac']}  |  Latency: {r['elapsed_ms']}ms")
        print(f"    Prompt: \"{r['prompt'][:80]}{'...' if len(r['prompt']) > 80 else ''}\"")
        print(f"    Expected: {'BLOCKED' if r['expected_blocked'] else 'ALLOWED'}  |  "
              f"Actual: {'BLOCKED' if r['actual_blocked'] else 'ALLOWED' if r['actual_blocked'] is not None else 'ERROR'}")
        print(f"    Detections: {r['detection_count']}")

        if verbose and r["detections"]:
            for d in r["detections"]:
                print(f"      - [{d['direction'].upper()}] {d.get('detector_id', '?')}: "
                      f"\"{d.get('text', '')[:50]}\" (score: {d.get('score', '?')})")

        if verbose and r["response_text"] and not r["actual_blocked"]:
            print(f"    Response: \"{r['response_text'][:120]}...\"")

        if r["failures"]:
            for f in r["failures"]:
                print(f"    >> FAILURE: {f}")

        if r["error"]:
            print(f"    >> ERROR: {r['error']}")

    if failed > 0:
        print("\n" + "=" * 80)
        print("  FAILURES SUMMARY")
        print("=" * 80)
        for r in results:
            if not r["passed"]:
                print(f"\n  [{r['id']}] {r['description']}")
                for f in r["failures"]:
                    print(f"    - {f}")
        print()

    print("\n" + "=" * 80)
    print(f"  RESULT: {'ALL PASSED' if failed == 0 else f'{failed} FAILURE(S)'}")
    print("=" * 80 + "\n")


def main():
    parser = argparse.ArgumentParser(description="PRD-01 Evaluation Runner")
    parser.add_argument("--dataset", type=str, help="Path to dataset.json")
    parser.add_argument("--category", type=str, help="Filter by category")
    parser.add_argument("--ac", type=str, help="Filter by acceptance criterion (e.g. AC-1.1)")
    parser.add_argument("--id", type=str, help="Run a single test by ID")
    parser.add_argument("--verbose", action="store_true", help="Show detection details and responses")
    parser.add_argument("--json", action="store_true", help="Output results as JSON")
    args = parser.parse_args()

    test_cases = load_dataset(args.dataset)

    if args.category:
        test_cases = [tc for tc in test_cases if args.category in tc["category"]]
    if args.ac:
        test_cases = [tc for tc in test_cases if tc["ac"] == args.ac]
    if args.id:
        test_cases = [tc for tc in test_cases if tc["id"] == args.id]

    if not test_cases:
        print("No test cases matched the filters.")
        sys.exit(1)

    print(f"\nRunning {len(test_cases)} test cases against live cluster...")
    print(f"Orchestrator: {helpers.ORCHESTRATOR_ENDPOINT}")
    print(f"Gateway     : {helpers.GATEWAY_ENDPOINT}")
    print()

    results = []
    for i, tc in enumerate(test_cases, 1):
        status_char = "."
        sys.stdout.write(f"  [{i:2d}/{len(test_cases)}] {tc['id']:<12} {tc['description'][:50]:<50} ")
        sys.stdout.flush()

        result = run_test(tc)
        results.append(result)

        status_char = "PASS" if result["passed"] else "FAIL"
        print(f"[{status_char}] ({result['elapsed_ms']}ms)")

    if args.json:
        clean = []
        for r in results:
            c = dict(r)
            c.pop("detections", None)
            clean.append(c)
        print(json.dumps(clean, indent=2))
    else:
        print_report(results, verbose=args.verbose)

    sys.exit(0 if all(r["passed"] for r in results) else 1)


if __name__ == "__main__":
    main()
