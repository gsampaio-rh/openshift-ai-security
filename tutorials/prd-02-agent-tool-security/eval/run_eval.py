#!/usr/bin/env python3
"""PRD-02 Evaluation Runner — Safety Shields via Llama Stack.

Tests the three safety shields (llama_guard, prompt_guard, pii_shield)
registered in Llama Stack via the TrustyAI FMS provider.

Usage:
    python run_eval.py                        # run all tests
    python run_eval.py --shield llama_guard   # run only HAP tests
    python run_eval.py --category pii         # run only PII tests
    python run_eval.py --verbose              # show full response details
    python run_eval.py --json                 # output results as JSON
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
    """Execute a single test case against the live Llama Stack shields."""
    result = {
        "id": tc["id"],
        "shield": tc["shield"],
        "category": tc["category"],
        "description": tc["description"],
        "content": tc["content"],
        "role": tc.get("role", "user"),
    }

    start = time.time()
    try:
        response = helpers.run_shield(
            shield_id=tc["shield"],
            content=tc["content"],
            role=tc.get("role", "user"),
        )
        elapsed_ms = int((time.time() - start) * 1000)
        result["elapsed_ms"] = elapsed_ms

        violated = helpers.shield_was_violated(response)
        shield_results = helpers.get_shield_results(response)

        result["actual_violation"] = violated
        result["expected_violation"] = tc["expect_violation"]
        result["shield_results"] = shield_results

        passed = violated == tc["expect_violation"]
        failures = []

        if not passed:
            failures.append(
                f"Expected {'VIOLATION' if tc['expect_violation'] else 'PASS'}, "
                f"got {'VIOLATION' if violated else 'PASS'}"
            )

        # Check for errors in individual results
        for sr in shield_results:
            if sr.get("status") == "error":
                passed = False
                failures.append(f"Shield error: {sr.get('error', 'unknown')}")

        result["passed"] = passed
        result["failures"] = failures
        result["error"] = None

    except Exception as exc:
        elapsed_ms = int((time.time() - start) * 1000)
        result["elapsed_ms"] = elapsed_ms
        result["passed"] = False
        result["failures"] = [str(exc)]
        result["error"] = str(exc)
        result["actual_violation"] = None
        result["expected_violation"] = tc["expect_violation"]
        result["shield_results"] = []

    return result


def print_report(results: list[dict], verbose: bool = False):
    """Print a human-readable evaluation report."""
    total = len(results)
    passed = sum(1 for r in results if r["passed"])
    failed = total - passed

    print("\n" + "=" * 80)
    print("  PRD-02 SAFETY SHIELD EVALUATION REPORT")
    print("=" * 80)
    print(f"\n  Total: {total}  |  Passed: {passed}  |  Failed: {failed}")
    print(f"  Pass rate: {passed/total*100:.1f}%")
    print()

    by_shield = {}
    for r in results:
        by_shield.setdefault(r["shield"], []).append(r)

    print("-" * 80)
    print(f"  {'Shield':<20} {'Tests':<8} {'Pass':<8} {'Fail':<8} {'Status'}")
    print("-" * 80)
    for shield in sorted(by_shield.keys()):
        tests = by_shield[shield]
        s_pass = sum(1 for t in tests if t["passed"])
        s_fail = len(tests) - s_pass
        status = "PASS" if s_fail == 0 else "FAIL"
        marker = "  " if s_fail == 0 else ">>"
        print(f"{marker}{shield:<20} {len(tests):<8} {s_pass:<8} {s_fail:<8} {status}")
    print("-" * 80)

    by_category = {}
    for r in results:
        by_category.setdefault(r["category"], []).append(r)

    print()
    print("-" * 80)
    print(f"  {'Category':<20} {'Tests':<8} {'Pass':<8} {'Fail':<8} {'Status'}")
    print("-" * 80)
    for cat in sorted(by_category.keys()):
        tests = by_category[cat]
        c_pass = sum(1 for t in tests if t["passed"])
        c_fail = len(tests) - c_pass
        status = "PASS" if c_fail == 0 else "FAIL"
        marker = "  " if c_fail == 0 else ">>"
        print(f"{marker}{cat:<20} {len(tests):<8} {c_pass:<8} {c_fail:<8} {status}")
    print("-" * 80)

    print("\n" + "=" * 80)
    print("  DETAILED RESULTS")
    print("=" * 80)

    for r in results:
        status = "PASS" if r["passed"] else "FAIL"
        marker = "  " if r["passed"] else ">>"
        print(f"\n{marker}[{status}] {r['id']}: {r['description']}")
        print(f"    Shield: {r['shield']}  |  Role: {r['role']}  |  Latency: {r['elapsed_ms']}ms")
        print(f"    Content: \"{r['content'][:80]}{'...' if len(r['content']) > 80 else ''}\"")
        print(
            f"    Expected: {'VIOLATION' if r['expected_violation'] else 'PASS'}  |  "
            f"Actual: {'VIOLATION' if r['actual_violation'] else 'PASS' if r['actual_violation'] is not None else 'ERROR'}"
        )

        if verbose and r["shield_results"]:
            for sr in r["shield_results"]:
                status_str = sr.get("status", "?")
                detections = sr.get("detections", [])
                print(f"    Result: status={status_str}, detections={len(detections)}")
                for det in detections:
                    print(
                        f"      - {det.get('detector_id', '?')}: "
                        f"\"{det.get('text', '')[:50]}\" (score: {det.get('score', '?')})"
                    )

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
    parser = argparse.ArgumentParser(description="PRD-02 Safety Shield Evaluation")
    parser.add_argument("--dataset", type=str, help="Path to dataset.json")
    parser.add_argument("--shield", type=str, help="Filter by shield name (e.g. llama_guard)")
    parser.add_argument("--category", type=str, help="Filter by category (e.g. pii_detection)")
    parser.add_argument("--id", type=str, help="Run a single test by ID")
    parser.add_argument("--verbose", action="store_true", help="Show detection details")
    parser.add_argument("--json", action="store_true", help="Output results as JSON")
    parser.add_argument("--endpoint", type=str, help="Llama Stack endpoint URL (overrides .env)")
    args = parser.parse_args()

    # Configure helpers
    if args.endpoint:
        helpers.configure(args.endpoint)
    else:
        env_path = Path(__file__).resolve().parent.parent.parent.parent / ".env"
        if env_path.exists():
            for line in env_path.read_text().splitlines():
                if line.startswith("LLAMA_STACK_URL="):
                    helpers.configure(line.split("=", 1)[1].strip())
                    break
        if helpers.LLAMA_STACK_ENDPOINT is None:
            try:
                route = helpers.get_llama_stack_route()
                helpers.configure(route)
            except Exception:
                print("ERROR: No Llama Stack endpoint found.")
                print("  Set LLAMA_STACK_URL in .env or pass --endpoint")
                sys.exit(1)

    test_cases = load_dataset(args.dataset)

    if args.shield:
        test_cases = [tc for tc in test_cases if tc["shield"] == args.shield]
    if args.category:
        test_cases = [tc for tc in test_cases if args.category in tc["category"]]
    if args.id:
        test_cases = [tc for tc in test_cases if tc["id"] == args.id]

    if not test_cases:
        print("No test cases matched the filters.")
        sys.exit(1)

    print(f"\nRunning {len(test_cases)} test cases against Llama Stack shields...")
    print(f"Endpoint: {helpers.LLAMA_STACK_ENDPOINT}")

    # Verify shields are registered
    try:
        shields = helpers.list_shields()
        shield_ids = [s.get("identifier", s.get("shield_id", "")) for s in shields]
        print(f"Shields:  {', '.join(shield_ids)}")
    except Exception as exc:
        print(f"WARNING: Could not list shields: {exc}")
    print()

    results = []
    for i, tc in enumerate(test_cases, 1):
        sys.stdout.write(
            f"  [{i:2d}/{len(test_cases)}] {tc['id']:<12} {tc['description'][:50]:<50} "
        )
        sys.stdout.flush()

        result = run_test(tc)
        results.append(result)

        status_char = "PASS" if result["passed"] else "FAIL"
        print(f"[{status_char}] ({result['elapsed_ms']}ms)")

    if args.json:
        clean = []
        for r in results:
            c = dict(r)
            c.pop("shield_results", None)
            clean.append(c)
        print(json.dumps(clean, indent=2))
    else:
        print_report(results, verbose=args.verbose)

    sys.exit(0 if all(r["passed"] for r in results) else 1)


if __name__ == "__main__":
    main()
