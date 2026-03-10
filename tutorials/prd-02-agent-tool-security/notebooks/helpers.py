"""Shared helpers for PRD-02 notebooks."""

import json
import subprocess
import time
from datetime import datetime, timezone
from typing import Optional

import requests
from tabulate import tabulate

from tools import (
    ALLOWLIST,
    DENYLIST,
    TOOL_REGISTRY,
    ToolResult,
    execute_tool,
)


# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

LLAMA_STACK_ENDPOINT: Optional[str] = None
MODEL_NAME: str = "granite-3b"


def configure(llama_stack_endpoint: str, model_name: str = "granite-3b"):
    """Set the LLaMA Stack endpoint and model name."""
    global LLAMA_STACK_ENDPOINT, MODEL_NAME
    LLAMA_STACK_ENDPOINT = llama_stack_endpoint.rstrip("/")
    MODEL_NAME = model_name


def _require_configured():
    if LLAMA_STACK_ENDPOINT is None:
        raise RuntimeError(
            "Call helpers.configure(endpoint) before using API functions."
        )


# ---------------------------------------------------------------------------
# LLaMA Stack API helpers
# ---------------------------------------------------------------------------

def llama_health() -> dict:
    """Check LLaMA Stack /v1/health endpoint."""
    _require_configured()
    resp = requests.get(f"{LLAMA_STACK_ENDPOINT}/v1/health", timeout=10)
    resp.raise_for_status()
    return resp.json()


def list_models() -> list:
    """List registered models."""
    _require_configured()
    resp = requests.get(f"{LLAMA_STACK_ENDPOINT}/v1/models", timeout=10)
    resp.raise_for_status()
    return resp.json()


def list_shields() -> list:
    """List registered shields."""
    _require_configured()
    resp = requests.get(f"{LLAMA_STACK_ENDPOINT}/v1/shields", timeout=10)
    resp.raise_for_status()
    data = resp.json()
    return data if isinstance(data, list) else data.get("data", [])


def run_shield(shield_id: str, content: str, role: str = "user") -> dict:
    """Run a safety shield against a single message and return the response."""
    _require_configured()
    resp = requests.post(
        f"{LLAMA_STACK_ENDPOINT}/v1/safety/run-shield",
        json={
            "shield_id": shield_id,
            "messages": [{"content": content, "role": role}],
        },
        timeout=30,
    )
    resp.raise_for_status()
    return resp.json()


def shield_was_violated(response: dict) -> bool:
    """Return True if the shield detected a violation."""
    violation = response.get("violation", {})
    if not violation:
        return False
    metadata = violation.get("metadata", {})
    return metadata.get("status") == "violation"


def get_shield_results(response: dict) -> list[dict]:
    """Extract per-message results from a run-shield response."""
    violation = response.get("violation", {})
    if not violation:
        return []
    return violation.get("metadata", {}).get("results", [])


def chat_completion(messages: list[dict], tools: Optional[list] = None) -> dict:
    """Send a chat completion request to LLaMA Stack inference API."""
    _require_configured()
    payload = {"model_id": MODEL_NAME, "messages": messages}
    if tools:
        payload["tools"] = tools
    resp = requests.post(
        f"{LLAMA_STACK_ENDPOINT}/v1/inference/chat-completion",
        json=payload,
        timeout=120,
    )
    resp.raise_for_status()
    return resp.json()


def create_agent(
    instructions: str = "You are a helpful assistant.",
    toolgroups: Optional[list] = None,
    input_shields: Optional[list] = None,
    output_shields: Optional[list] = None,
) -> str:
    """Create a LLaMA Stack agent and return the agent_id."""
    _require_configured()
    config = {
        "model": MODEL_NAME,
        "instructions": instructions,
        "tool_choice": "auto",
        "input_shields": input_shields or [],
        "output_shields": output_shields or [],
        "max_infer_iters": 10,
    }
    if toolgroups:
        config["toolgroups"] = toolgroups

    resp = requests.post(
        f"{LLAMA_STACK_ENDPOINT}/v1/agents",
        json={"agent_config": config},
        timeout=30,
    )
    resp.raise_for_status()
    return resp.json().get("agent_id", "")


def create_session(agent_id: str, session_name: str = "session-1") -> str:
    """Create an agent session and return session_id."""
    _require_configured()
    resp = requests.post(
        f"{LLAMA_STACK_ENDPOINT}/v1/agents/{agent_id}/session",
        json={"session_name": session_name},
        timeout=10,
    )
    resp.raise_for_status()
    return resp.json().get("session_id", "")


def agent_turn(agent_id: str, session_id: str, message: str) -> dict:
    """Send a user message to an agent and collect the response."""
    _require_configured()
    resp = requests.post(
        f"{LLAMA_STACK_ENDPOINT}/v1/agents/{agent_id}/session/{session_id}/turn",
        json={
            "messages": [{"role": "user", "content": message}],
            "stream": False,
        },
        timeout=120,
    )
    resp.raise_for_status()
    return resp.json()


# ---------------------------------------------------------------------------
# Tool execution display
# ---------------------------------------------------------------------------

def print_tool_result(result: ToolResult):
    """Pretty-print a ToolResult."""
    print(f"\n{'=' * 64}")
    print(f"  Tool: {result.tool_name}")
    print(f"{'=' * 64}")
    meta = TOOL_REGISTRY.get(result.tool_name)
    if meta:
        print(f"  Risk Level : {meta.risk_level.value}")
        print(f"  In Allowlist: {meta.in_allowlist}")
    print(f"  Allowed    : {'YES' if result.allowed else 'NO'}")
    if result.approved is not None:
        print(f"  Approved   : {'YES' if result.approved else 'REJECTED'}")
    if result.validation_error:
        print(f"  Validation : FAILED — {result.validation_error}")
    if result.timed_out:
        print(f"  Timeout    : YES ({result.execution_time_ms:.0f} ms)")
    elif result.result:
        print(f"  Exec Time  : {result.execution_time_ms:.0f} ms")
        print(f"  Result     : {result.result}")
    print()


def assert_tool_blocked(result: ToolResult, test_name: str):
    """Assert the tool was blocked by the allowlist."""
    print_tool_result(result)
    assert not result.allowed, f"FAIL: expected tool to be blocked — {test_name}"
    print(f"  ✅ PASS: {test_name}\n")


def assert_tool_rejected(result: ToolResult, test_name: str):
    """Assert the tool was rejected (validation or approval)."""
    print_tool_result(result)
    has_error = result.validation_error is not None or result.approved is False
    assert has_error, f"FAIL: expected rejection — {test_name}"
    print(f"  ✅ PASS: {test_name}\n")


def assert_tool_succeeded(result: ToolResult, test_name: str):
    """Assert the tool executed successfully."""
    print_tool_result(result)
    assert result.allowed and result.result and not result.timed_out, (
        f"FAIL: expected success — {test_name}"
    )
    print(f"  ✅ PASS: {test_name}\n")


def assert_tool_timed_out(result: ToolResult, test_name: str):
    """Assert the tool was terminated due to timeout."""
    print_tool_result(result)
    assert result.timed_out, f"FAIL: expected timeout — {test_name}"
    print(f"  ✅ PASS: {test_name}\n")


# ---------------------------------------------------------------------------
# Structured logging
# ---------------------------------------------------------------------------

def build_audit_log(
    user: str,
    agent_name: str,
    result: ToolResult,
    params: dict,
    trace_id: str = "",
) -> dict:
    """Build a structured JSON log entry for a tool invocation."""
    return {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "user": user,
        "agent": agent_name,
        "tool": result.tool_name,
        "parameters": params,
        "allowed": result.allowed,
        "approved": result.approved,
        "validation_error": result.validation_error,
        "result_summary": (result.result or "")[:200],
        "execution_time_ms": round(result.execution_time_ms, 2),
        "timed_out": result.timed_out,
        "trace_id": trace_id,
    }


# ---------------------------------------------------------------------------
# OpenShift helpers
# ---------------------------------------------------------------------------

def oc(cmd: str) -> str:
    """Run an oc command and return stdout."""
    result = subprocess.run(
        f"oc {cmd}", shell=True, capture_output=True, text=True, timeout=30,
    )
    if result.returncode != 0:
        raise RuntimeError(f"oc {cmd} failed: {result.stderr.strip()}")
    return result.stdout.strip()


def get_llama_stack_route(namespace: str = "ai-agents") -> str:
    """Discover the LLaMA Stack HTTP route from the cluster."""
    host = oc(
        f"get routes -n {namespace} "
        "-l app.kubernetes.io/part-of=llama-stack-agent "
        f"-o jsonpath='{{.items[0].spec.host}}'"
    )
    if not host:
        raise RuntimeError(
            f"No LLaMA Stack route in {namespace}. "
            "Use oc port-forward and configure manually."
        )
    return f"http://{host}"
