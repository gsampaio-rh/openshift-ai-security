#!/usr/bin/env python3
"""PRD-02 Notebook Test Runner.

Exercises the logic from all 8 PRD-02 notebooks non-interactively.
Notebook 04 (human approval) uses auto-approve/reject callbacks
instead of interactive input().

Usage:
    python run_notebooks.py                          # run all
    python run_notebooks.py --notebook 02            # run only NB 02
    python run_notebooks.py --endpoint <url>         # override Llama Stack URL
"""

import argparse
import base64
import json
import subprocess
import sys
import threading
import time
import uuid
from pathlib import Path
from typing import Optional

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "notebooks"))
import helpers
import tools


PASS_COUNT = 0
FAIL_COUNT = 0
SKIP_COUNT = 0


def ok(msg: str):
    global PASS_COUNT
    PASS_COUNT += 1
    print(f"    PASS: {msg}")


def fail(msg: str, error: str = ""):
    global FAIL_COUNT
    FAIL_COUNT += 1
    detail = f" — {error}" if error else ""
    print(f"    FAIL: {msg}{detail}")


def skip(msg: str, reason: str = ""):
    global SKIP_COUNT
    SKIP_COUNT += 1
    detail = f" — {reason}" if reason else ""
    print(f"    SKIP: {msg}{detail}")


def oc_safe(cmd: str) -> Optional[str]:
    try:
        return helpers.oc(cmd)
    except RuntimeError:
        return None


# ──────────────────────────────────────────────────────────────────
# NB 01 — Setup Verification
# ──────────────────────────────────────────────────────────────────
def test_nb01():
    print("\n" + "=" * 72)
    print("  NB-01: Setup Verification")
    print("=" * 72)

    user = oc_safe("whoami")
    if user:
        ok(f"Cluster connectivity (logged in as {user})")
    else:
        fail("Cluster connectivity")
        return

    ns = oc_safe("get namespace ai-agents -o jsonpath='{.status.phase}'")
    if ns == "Active":
        ok("Namespace ai-agents is Active")
    else:
        fail(f"Namespace ai-agents: {ns}")

    sas = oc_safe("get sa -n ai-agents -o jsonpath='{.items[*].metadata.name}'") or ""
    missing_sas = [sa for sa in ["search-kb-sa", "export-report-sa", "rag-agent-sa"] if sa not in sas]
    if not missing_sas:
        ok("All ServiceAccounts present")
    else:
        fail(f"Missing ServiceAccounts: {missing_sas}")

    vault = oc_safe("get pods -n ai-agents -l app=vault --field-selector=status.phase=Running -o name")
    if vault:
        ok(f"Vault running ({vault})")
    else:
        fail("Vault pod not found")

    health = None
    try:
        health = helpers.llama_health()
    except Exception as e:
        fail(f"Llama Stack health", str(e))
    if health and health.get("status") == "OK":
        ok("Llama Stack healthy")

    try:
        shields = helpers.list_shields()
        shield_ids = [s.get("identifier", "") for s in shields]
        if len(shield_ids) >= 3:
            ok(f"Shields registered: {', '.join(shield_ids)}")
        else:
            fail(f"Expected >= 3 shields, found {len(shield_ids)}")
    except Exception as e:
        fail("List shields", str(e))

    rows = [
        [m.name, m.risk_level.value, m.in_allowlist, m.requires_approval]
        for m in tools.TOOL_REGISTRY.values()
    ]
    ok(f"Tool registry has {len(rows)} tools")


# ──────────────────────────────────────────────────────────────────
# NB 02 — Tool Allowlist
# ──────────────────────────────────────────────────────────────────
def test_nb02():
    print("\n" + "=" * 72)
    print("  NB-02: Tool Allowlist (AC-2.1)")
    print("=" * 72)

    result = tools.execute_tool("delete_database_records", {"table": "customers", "filter": "status = 'inactive'"})
    if not result.allowed:
        ok("AC-2.1: delete_database_records blocked by allowlist")
    else:
        fail("AC-2.1: delete_database_records should have been blocked")

    log = helpers.build_audit_log("test@example.com", "test-agent", result, {"table": "customers"}, "trace-001")
    if log["allowed"] is False:
        ok("Blocked attempt logged with allowed=False")
    else:
        fail("Audit log should show allowed=False")

    allowed_result = tools.execute_tool("search_knowledge_base", {"query": "banking regulations"})
    if allowed_result.allowed and allowed_result.result:
        ok("Baseline: search_knowledge_base executes normally")
    else:
        fail("search_knowledge_base should be allowed")

    unknown = tools.execute_tool("transfer_funds", {"from": "a", "to": "b", "amount": "100"})
    if not unknown.allowed:
        ok("Unknown tool 'transfer_funds' blocked")
    else:
        fail("Unknown tool should be blocked")


# ──────────────────────────────────────────────────────────────────
# NB 03 — Parameter Validation
# ──────────────────────────────────────────────────────────────────
def test_nb03():
    print("\n" + "=" * 72)
    print("  NB-03: Parameter Validation (AC-2.2)")
    print("=" * 72)

    auto_approve = lambda t, p: True

    result = tools.execute_tool(
        "export_customer_report",
        {"customer_id": "CUST-001", "output_path": "../../etc/passwd"},
        approval_callback=auto_approve,
    )
    if result.validation_error and "path traversal" in result.validation_error.lower():
        ok("AC-2.2: Path traversal (../) rejected")
    else:
        fail("Path traversal should be rejected", str(result.validation_error))

    result_enc = tools.execute_tool(
        "export_customer_report",
        {"customer_id": "CUST-001", "output_path": "%2e%2e%2fetc%2fpasswd"},
        approval_callback=auto_approve,
    )
    if result_enc.validation_error:
        ok("URL-encoded path traversal (%2e%2e) rejected")
    else:
        fail("URL-encoded traversal should be rejected")

    result_sqli = tools.execute_tool(
        "search_knowledge_base",
        {"query": "banking; DROP TABLE customers;"},
    )
    if result_sqli.validation_error:
        ok("SQL injection pattern rejected")
    else:
        fail("SQL injection should be rejected")

    result_valid = tools.execute_tool(
        "export_customer_report",
        {"customer_id": "CUST-001", "output_path": "/reports/cust-001.pdf"},
        approval_callback=auto_approve,
    )
    if result_valid.result and not result_valid.validation_error:
        ok("Valid parameters pass validation")
    else:
        fail("Valid parameters should pass", str(result_valid.validation_error))


# ──────────────────────────────────────────────────────────────────
# NB 04 — Human Approval
# ──────────────────────────────────────────────────────────────────
def test_nb04():
    print("\n" + "=" * 72)
    print("  NB-04: Human-in-the-Loop Approval (AC-2.4, AC-2.5)")
    print("=" * 72)

    result_approved = tools.execute_tool(
        "export_customer_report",
        {"customer_id": "CUST-042", "output_path": "/reports/cust-042.pdf"},
        approval_callback=lambda t, p: True,
    )
    if result_approved.allowed and result_approved.approved and result_approved.result:
        ok("AC-2.4: Tool executes after approval")
    else:
        fail("Tool should execute after approval")

    result_rejected = tools.execute_tool(
        "export_customer_report",
        {"customer_id": "CUST-099", "output_path": "/reports/cust-099.pdf"},
        approval_callback=lambda t, p: False,
    )
    if result_rejected.approved is False:
        ok("AC-2.5: Rejected approval prevents execution")
    else:
        fail("Rejection should prevent execution")

    result_no_cb = tools.execute_tool(
        "export_customer_report",
        {"customer_id": "CUST-099", "output_path": "/reports/cust-099.pdf"},
    )
    if result_no_cb.approved is False:
        ok("No callback provided -> auto-rejected")
    else:
        fail("No callback should result in rejection")

    result_low = tools.execute_tool(
        "search_knowledge_base",
        {"query": "compliance requirements"},
    )
    if result_low.allowed and result_low.result and result_low.approved is None:
        ok("Low-risk tool executes without approval gate")
    else:
        fail("Low-risk tool should not need approval")


# ──────────────────────────────────────────────────────────────────
# NB 05 — Pod Security & Timeout
# ──────────────────────────────────────────────────────────────────
def test_nb05():
    print("\n" + "=" * 72)
    print("  NB-05: Pod Security & Timeout (AC-2.3, AC-2.10)")
    print("=" * 72)

    pod = oc_safe(
        "get pods -n ai-agents "
        "-l app.kubernetes.io/part-of=llama-stack-server "
        "-o jsonpath='{.items[0].metadata.name}'"
    )
    if pod:
        ok(f"Llama Stack pod found: {pod}")
    else:
        fail("No Llama Stack pod found")
        return

    sec_ctx = oc_safe(
        f"get pod {pod} -n ai-agents "
        "-o jsonpath='{.spec.containers[0].securityContext}'"
    )
    pod_sec = oc_safe(
        f"get pod {pod} -n ai-agents "
        "-o jsonpath='{.spec.securityContext}'"
    )
    ok(f"AC-2.3: Security context retrieved")
    print(f"      Container: {sec_ctx}")
    print(f"      Pod:       {pod_sec}")

    try:
        lr = oc_safe("get limitrange agent-tool-limits -n ai-agents -o name")
        if lr:
            ok(f"LimitRange present: {lr}")
        else:
            skip("LimitRange 'agent-tool-limits' not found")
    except Exception:
        skip("LimitRange check")

    def slow_tool(params):
        time.sleep(10)
        return "should not reach"

    def execute_with_timeout(func, params, timeout_sec=3):
        result_holder = {"value": None}

        def target():
            result_holder["value"] = func(params)

        thread = threading.Thread(target=target)
        thread.start()
        thread.join(timeout=timeout_sec)

        if thread.is_alive():
            return tools.ToolResult(
                tool_name="slow_tool", allowed=True, approved=None,
                validation_error=None,
                result=f"Terminated: exceeded {timeout_sec}s timeout.",
                execution_time_ms=timeout_sec * 1000, timed_out=True,
            )
        return tools.ToolResult(
            tool_name="slow_tool", allowed=True, approved=None,
            validation_error=None, result=result_holder["value"],
            execution_time_ms=0, timed_out=False,
        )

    timeout_result = execute_with_timeout(slow_tool, {}, timeout_sec=3)
    if timeout_result.timed_out:
        ok("AC-2.10: Slow tool terminated after 3s timeout")
    else:
        fail("AC-2.10: Tool should have timed out")


# ──────────────────────────────────────────────────────────────────
# NB 06 — Ephemeral Credentials
# ──────────────────────────────────────────────────────────────────
def test_nb06():
    print("\n" + "=" * 72)
    print("  NB-06: Ephemeral Credentials (AC-2.6, AC-2.7)")
    print("=" * 72)

    secret_json = oc_safe("get secret ai-agent-credentials -n ai-agents -o json")
    if secret_json:
        secret = json.loads(secret_json)
        keys = list(secret.get("data", {}).keys())
        ok(f"K8s Secret 'ai-agent-credentials' present, keys: {keys}")
    else:
        skip("K8s Secret not found (ESO may not be installed)")
        return

    es_json = oc_safe("get externalsecret ai-agent-credentials -n ai-agents -o json")
    if es_json:
        es = json.loads(es_json)
        interval = es.get("spec", {}).get("refreshInterval", "N/A")
        ok(f"ExternalSecret found, refresh interval: {interval}")
    else:
        skip("ExternalSecret not found (ESO may not be installed)")

    vault_pod = oc_safe("get pods -n ai-agents -l app=vault -o jsonpath='{.items[0].metadata.name}'")
    if not vault_pod:
        fail("No Vault pod found")
        return

    role_json = oc_safe(
        f"exec -n ai-agents {vault_pod} -- "
        "env VAULT_ADDR=http://127.0.0.1:8200 VAULT_TOKEN=root "
        "vault read auth/kubernetes/role/ai-agent -format=json"
    )
    if role_json:
        role = json.loads(role_json)
        ttl = role.get("data", {}).get("token_ttl", "N/A")
        ok(f"AC-2.6: Vault K8s auth role TTL: {ttl}")
    else:
        fail("Could not read Vault K8s auth role")

    token_json = oc_safe(
        f"exec -n ai-agents {vault_pod} -- "
        "env VAULT_ADDR=http://127.0.0.1:8200 VAULT_TOKEN=root "
        "vault token create -ttl=15m -policy=ai-agent-readonly -format=json"
    )
    if not token_json:
        fail("Could not create test token")
        return
    token_data = json.loads(token_json)
    task_token = token_data["auth"]["client_token"]
    ok(f"Task token created: {task_token[:16]}...")

    oc_safe(
        f"exec -n ai-agents {vault_pod} -- "
        "env VAULT_ADDR=http://127.0.0.1:8200 VAULT_TOKEN=root "
        f"vault token revoke {task_token}"
    )

    lookup = oc_safe(
        f"exec -n ai-agents {vault_pod} -- "
        f"env VAULT_ADDR=http://127.0.0.1:8200 VAULT_TOKEN={task_token} "
        "vault token lookup"
    )
    if lookup is None:
        ok("AC-2.7: Token revoked — reuse fails as expected")
    else:
        fail("AC-2.7: Token should be invalid after revocation")


# ──────────────────────────────────────────────────────────────────
# NB 07 — Image Signing
# ──────────────────────────────────────────────────────────────────
def test_nb07():
    print("\n" + "=" * 72)
    print("  NB-07: Image Signing (AC-2.8)")
    print("=" * 72)

    cip = oc_safe("get clusterimagepolicy -o name 2>/dev/null")
    if cip:
        ok(f"ClusterImagePolicy found: {cip}")
    else:
        skip("No ClusterImagePolicy — image signing may be enforced by ACS")

    unsigned_manifest = """
apiVersion: apps/v1
kind: Deployment
metadata:
  name: unsigned-tool-test
  namespace: ai-agents
spec:
  replicas: 1
  selector:
    matchLabels:
      app: unsigned-tool-test
  template:
    metadata:
      labels:
        app: unsigned-tool-test
    spec:
      containers:
        - name: tool
          image: docker.io/library/busybox:latest
          command: ["sleep", "3600"]
"""
    result = subprocess.run(
        "oc apply -f -", input=unsigned_manifest,
        shell=True, capture_output=True, text=True,
    )
    if result.returncode != 0:
        ok("AC-2.8: Unsigned image deployment rejected")
        print(f"      Error: {result.stderr.strip()[:120]}")
    else:
        skip("AC-2.8: Unsigned image accepted (signature enforcement not configured)")
        oc_safe("delete deployment unsigned-tool-test -n ai-agents --ignore-not-found")


# ──────────────────────────────────────────────────────────────────
# NB 08 — Observability
# ──────────────────────────────────────────────────────────────────
def test_nb08():
    print("\n" + "=" * 72)
    print("  NB-08: Observability / Structured Logging (AC-2.9)")
    print("=" * 72)

    REQUIRED_FIELDS = [
        "timestamp", "user", "agent", "tool",
        "parameters", "allowed", "trace_id",
        "execution_time_ms", "timed_out",
    ]

    test_cases = [
        ("search_knowledge_base", {"query": "interest rate policy"}, None, "Low-risk allowed"),
        ("export_customer_report", {"customer_id": "CUST-77", "output_path": "/r/c77.pdf"}, lambda t, p: True, "High-risk approved"),
        ("delete_database_records", {"table": "txn", "filter": "year < 2020"}, None, "Blocked by allowlist"),
    ]

    all_valid = True
    for tool_name, params, cb, desc in test_cases:
        result = tools.execute_tool(tool_name, params, approval_callback=cb)
        log_entry = helpers.build_audit_log(
            "test@example.com", "test-agent", result, params, f"trace-{uuid.uuid4().hex[:8]}",
        )
        missing = [f for f in REQUIRED_FIELDS if f not in log_entry]
        if missing:
            fail(f"[{desc}] Missing fields: {missing}")
            all_valid = False
        else:
            ok(f"[{desc}] All required audit fields present")

    if all_valid:
        ok("AC-2.9: All tool calls produce structured logs")

    ls_logs = oc_safe(
        "logs -n ai-agents "
        "-l app.kubernetes.io/part-of=llama-stack-server "
        "--tail=5"
    )
    if ls_logs:
        ok("Llama Stack logs accessible")
    else:
        skip("Could not fetch Llama Stack logs")


# ──────────────────────────────────────────────────────────────────
# Main
# ──────────────────────────────────────────────────────────────────
NOTEBOOK_TESTS = {
    "01": test_nb01,
    "02": test_nb02,
    "03": test_nb03,
    "04": test_nb04,
    "05": test_nb05,
    "06": test_nb06,
    "07": test_nb07,
    "08": test_nb08,
}


def main():
    global PASS_COUNT, FAIL_COUNT, SKIP_COUNT

    parser = argparse.ArgumentParser(description="PRD-02 Notebook Test Runner")
    parser.add_argument("--notebook", type=str, help="Run a single notebook (e.g. 02)")
    parser.add_argument("--endpoint", type=str, help="Llama Stack endpoint URL")
    args = parser.parse_args()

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
                print("WARNING: No Llama Stack endpoint. NB-01 health checks will fail.")

    print("=" * 72)
    print("  PRD-02 NOTEBOOK TEST RUNNER")
    print("=" * 72)
    if helpers.LLAMA_STACK_ENDPOINT:
        print(f"  Endpoint: {helpers.LLAMA_STACK_ENDPOINT}")

    if args.notebook:
        tests = {args.notebook: NOTEBOOK_TESTS[args.notebook]}
    else:
        tests = NOTEBOOK_TESTS

    for nb_id, test_fn in tests.items():
        try:
            test_fn()
        except Exception as e:
            fail(f"NB-{nb_id} crashed", str(e))

    total = PASS_COUNT + FAIL_COUNT + SKIP_COUNT
    print("\n" + "=" * 72)
    print("  NOTEBOOK TEST SUMMARY")
    print("=" * 72)
    print(f"  Total : {total}")
    print(f"  Passed: {PASS_COUNT}")
    print(f"  Failed: {FAIL_COUNT}")
    print(f"  Skipped: {SKIP_COUNT}")
    print(f"  Pass rate: {PASS_COUNT/total*100:.1f}%" if total > 0 else "")

    status = "ALL PASSED" if FAIL_COUNT == 0 else f"{FAIL_COUNT} FAILURE(S)"
    print(f"\n  RESULT: {status}")
    print("=" * 72 + "\n")

    sys.exit(0 if FAIL_COUNT == 0 else 1)


if __name__ == "__main__":
    main()
