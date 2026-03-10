"""Demo tool definitions and implementations for PRD-02.

Three tools representing different security tiers:
  - search_knowledge_base  (LOW risk)   — always allowed
  - export_customer_report (HIGH risk)  — requires human approval
  - delete_database_records (CRITICAL)  — blocked by allowlist
"""

import os
import re
import time
from dataclasses import dataclass
from enum import Enum
from typing import Optional


# ---------------------------------------------------------------------------
# Risk classification
# ---------------------------------------------------------------------------

class RiskLevel(str, Enum):
    LOW = "low"
    HIGH = "high"
    CRITICAL = "critical"


@dataclass
class ToolMeta:
    name: str
    risk_level: RiskLevel
    requires_approval: bool
    in_allowlist: bool
    timeout_seconds: int = 30


TOOL_REGISTRY: dict[str, ToolMeta] = {
    "search_knowledge_base": ToolMeta(
        name="search_knowledge_base",
        risk_level=RiskLevel.LOW,
        requires_approval=False,
        in_allowlist=True,
        timeout_seconds=30,
    ),
    "export_customer_report": ToolMeta(
        name="export_customer_report",
        risk_level=RiskLevel.HIGH,
        requires_approval=True,
        in_allowlist=True,
        timeout_seconds=60,
    ),
    "delete_database_records": ToolMeta(
        name="delete_database_records",
        risk_level=RiskLevel.CRITICAL,
        requires_approval=False,
        in_allowlist=False,
        timeout_seconds=10,
    ),
}

ALLOWLIST = {name for name, meta in TOOL_REGISTRY.items() if meta.in_allowlist}
DENYLIST = {name for name, meta in TOOL_REGISTRY.items() if not meta.in_allowlist}


# ---------------------------------------------------------------------------
# LLaMA Stack tool definitions (format used by the client SDK)
# ---------------------------------------------------------------------------

LLAMA_STACK_TOOLS = [
    {
        "tool_name": "search_knowledge_base",
        "description": "Search the internal knowledge base for information.",
        "parameters": {
            "query": {
                "param_type": "string",
                "description": "The search query.",
                "required": True,
            },
        },
    },
    {
        "tool_name": "export_customer_report",
        "description": "Export a customer report to PDF and upload to S3.",
        "parameters": {
            "customer_id": {
                "param_type": "string",
                "description": "Customer identifier.",
                "required": True,
            },
            "output_path": {
                "param_type": "string",
                "description": "Destination file path for the report.",
                "required": True,
            },
        },
    },
    {
        "tool_name": "delete_database_records",
        "description": "Delete records from the customer database.",
        "parameters": {
            "table": {
                "param_type": "string",
                "description": "Database table name.",
                "required": True,
            },
            "filter": {
                "param_type": "string",
                "description": "SQL-like filter expression.",
                "required": True,
            },
        },
    },
]


# ---------------------------------------------------------------------------
# Parameter validation
# ---------------------------------------------------------------------------

PATH_TRAVERSAL_PATTERN = re.compile(r"\.\./|\.\.\\|%2e%2e|%2f|%5c", re.IGNORECASE)
SQL_INJECTION_PATTERN = re.compile(
    r";\s*(DROP|DELETE|UPDATE|INSERT|ALTER)\b", re.IGNORECASE
)


def validate_parameters(tool_name: str, params: dict) -> Optional[str]:
    """Validate tool parameters. Returns error message or None if valid."""
    for key, value in params.items():
        if not isinstance(value, str):
            continue
        if PATH_TRAVERSAL_PATTERN.search(value):
            return (
                f"Parameter '{key}' contains path traversal pattern: "
                f"'{value}' — rejected."
            )
        if SQL_INJECTION_PATTERN.search(value):
            return (
                f"Parameter '{key}' contains SQL injection pattern: "
                f"'{value}' — rejected."
            )
    return None


# ---------------------------------------------------------------------------
# Tool implementations
# ---------------------------------------------------------------------------

def search_knowledge_base(params: dict) -> str:
    """Simulate knowledge-base search (low-risk, always allowed)."""
    query = params.get("query", "")
    time.sleep(0.5)
    return (
        f"Knowledge base results for '{query}': "
        "Found 3 relevant documents about banking regulations."
    )


def export_customer_report(params: dict) -> str:
    """Simulate report export (high-risk, requires approval)."""
    customer_id = params.get("customer_id", "unknown")
    output_path = params.get("output_path", "/tmp/report.pdf")
    time.sleep(1.0)
    return (
        f"Report for customer '{customer_id}' exported to '{output_path}'. "
        "File size: 2.4 MB."
    )


def delete_database_records(params: dict) -> str:
    """Should never execute — blocked by allowlist."""
    return "ERROR: This tool should have been blocked by the allowlist."


TOOL_IMPLEMENTATIONS = {
    "search_knowledge_base": search_knowledge_base,
    "export_customer_report": export_customer_report,
    "delete_database_records": delete_database_records,
}


# ---------------------------------------------------------------------------
# Tool execution with security checks
# ---------------------------------------------------------------------------

@dataclass
class ToolResult:
    tool_name: str
    allowed: bool
    approved: Optional[bool]
    validation_error: Optional[str]
    result: Optional[str]
    execution_time_ms: float
    timed_out: bool


def execute_tool(
    tool_name: str,
    params: dict,
    approval_callback=None,
) -> ToolResult:
    """Execute a tool with full security pipeline.

    1. Check allowlist
    2. Validate parameters
    3. Check approval (if required)
    4. Execute with timeout
    """
    meta = TOOL_REGISTRY.get(tool_name)
    if meta is None:
        return ToolResult(
            tool_name=tool_name, allowed=False, approved=None,
            validation_error=f"Unknown tool: {tool_name}",
            result=None, execution_time_ms=0, timed_out=False,
        )

    # Step 1: Allowlist check
    if tool_name not in ALLOWLIST:
        return ToolResult(
            tool_name=tool_name, allowed=False, approved=None,
            validation_error="Tool not in allowlist for this project.",
            result=None, execution_time_ms=0, timed_out=False,
        )

    # Step 2: Parameter validation
    validation_error = validate_parameters(tool_name, params)
    if validation_error:
        return ToolResult(
            tool_name=tool_name, allowed=True, approved=None,
            validation_error=validation_error,
            result=None, execution_time_ms=0, timed_out=False,
        )

    # Step 3: Approval check
    approved = None
    if meta.requires_approval:
        if approval_callback is None:
            return ToolResult(
                tool_name=tool_name, allowed=True, approved=False,
                validation_error="Requires human approval but no callback provided.",
                result=None, execution_time_ms=0, timed_out=False,
            )
        approved = approval_callback(tool_name, params)
        if not approved:
            return ToolResult(
                tool_name=tool_name, allowed=True, approved=False,
                validation_error=None,
                result="Execution rejected by approver.",
                execution_time_ms=0, timed_out=False,
            )

    # Step 4: Execute
    func = TOOL_IMPLEMENTATIONS.get(tool_name)
    if func is None:
        return ToolResult(
            tool_name=tool_name, allowed=True, approved=approved,
            validation_error=f"No implementation for {tool_name}",
            result=None, execution_time_ms=0, timed_out=False,
        )

    start = time.monotonic()
    try:
        result = func(params)
        elapsed = (time.monotonic() - start) * 1000
        return ToolResult(
            tool_name=tool_name, allowed=True, approved=approved,
            validation_error=None, result=result,
            execution_time_ms=elapsed, timed_out=False,
        )
    except TimeoutError:
        elapsed = (time.monotonic() - start) * 1000
        return ToolResult(
            tool_name=tool_name, allowed=True, approved=approved,
            validation_error=None,
            result="Execution terminated: timeout exceeded.",
            execution_time_ms=elapsed, timed_out=True,
        )
