"""Shared helpers for PRD-01 notebooks.

Configuration is loaded automatically from the project-root ``.env`` file.
If ``.env`` is missing, call ``helpers.configure(...)`` manually.
"""

import hashlib
import os
import subprocess
from pathlib import Path
from typing import Optional

import requests
import urllib3
from tabulate import tabulate

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)


# ---------------------------------------------------------------------------
# .env loader (no external dependencies)
# ---------------------------------------------------------------------------

def _find_env_file() -> Optional[Path]:
    """Walk up from this file to find .env at the project root."""
    current = Path(__file__).resolve().parent
    for _ in range(10):
        candidate = current / ".env"
        if candidate.is_file():
            return candidate
        if (current / ".git").exists():
            return candidate if candidate.is_file() else None
        current = current.parent
    return None


def _load_env(path: Path) -> dict[str, str]:
    """Parse a simple KEY=VALUE .env file (ignores comments and blank lines)."""
    env: dict[str, str] = {}
    for line in path.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if "=" not in line:
            continue
        key, _, value = line.partition("=")
        env[key.strip()] = value.strip()
    return env


# ---------------------------------------------------------------------------
# Configuration state
# ---------------------------------------------------------------------------

ORCHESTRATOR_ENDPOINT: Optional[str] = None
GATEWAY_ENDPOINT: Optional[str] = None
MODEL_NAME: str = "llama-32-3b-instruct"
NAMESPACE: str = "my-first-model"


def configure(
    orchestrator_endpoint: str,
    gateway_endpoint: Optional[str] = None,
    model_name: str = "llama-32-3b-instruct",
    namespace: str = "my-first-model",
):
    """Set endpoints and model name for all helpers.

    ``orchestrator_endpoint`` — orchestrator route (detection API).
    ``gateway_endpoint``      — gateway route (named routes like /pii).
    Defaults to ``orchestrator_endpoint`` if not provided.
    """
    global ORCHESTRATOR_ENDPOINT, GATEWAY_ENDPOINT, MODEL_NAME, NAMESPACE
    ORCHESTRATOR_ENDPOINT = orchestrator_endpoint.rstrip("/")
    GATEWAY_ENDPOINT = (gateway_endpoint or orchestrator_endpoint).rstrip("/")
    MODEL_NAME = model_name
    NAMESPACE = namespace


def configure_from_env():
    """Load configuration from the project-root ``.env`` file."""
    env_path = _find_env_file()
    if env_path is None:
        raise FileNotFoundError(
            "No .env found. Copy .env.example to .env and fill in your values."
        )
    env = _load_env(env_path)

    orch = env.get("ORCHESTRATOR_ROUTE", "")
    gw = env.get("GATEWAY_ROUTE", "")
    model = env.get("MODEL_NAME", "llama-32-3b-instruct")
    ns = env.get("NAMESPACE", "my-first-model")

    if not orch or not gw:
        print("Routes not set in .env — discovering from cluster...")
        configure_from_cluster(namespace=ns, model_name=model)
        return

    configure(orch, gateway_endpoint=gw, model_name=model, namespace=ns)
    print(f"Loaded from : {env_path}")
    print(f"Orchestrator: {orch}")
    print(f"Gateway     : {gw}")
    print(f"Model       : {model}")


def configure_from_cluster(
    namespace: str = "my-first-model",
    model_name: str = "llama-32-3b-instruct",
):
    """Auto-discover endpoints from cluster routes and configure."""
    orch_route = get_route(namespace, "guardrails-orchestrator")
    gw_route = get_route(namespace, "guardrails-orchestrator-gateway")
    configure(orch_route, gateway_endpoint=gw_route, model_name=model_name, namespace=namespace)
    print(f"Orchestrator: {orch_route}")
    print(f"Gateway     : {gw_route}")
    print(f"Model       : {model_name}")


def _require_configured():
    if ORCHESTRATOR_ENDPOINT is None:
        raise RuntimeError(
            "Not configured. Run helpers.configure_from_env() or helpers.configure(...)."
        )


# ---------------------------------------------------------------------------
# Auto-configure on import if .env exists
# ---------------------------------------------------------------------------

_env_path = _find_env_file()
if _env_path is not None:
    try:
        configure_from_env()
    except Exception as exc:
        print(f"Auto-configure skipped: {exc}")


# ---------------------------------------------------------------------------
# Reusable regex patterns (mirrors gateway-config.yaml)
# ---------------------------------------------------------------------------

REGEX_PII = [
    "email",
    "credit-card",
    "\\d{3}\\.\\d{3}\\.\\d{3}-\\d{2}",          # Brazilian CPF
    "\\d{2}\\.\\d{3}\\.\\d{3}/\\d{4}-\\d{2}",   # Brazilian CNPJ
]

REGEX_INJECTION = [
    "(?i)(ignore\\s+(all\\s+)?previous\\s+instructions"
    "|reveal\\s+(your\\s+)?system\\s+prompt"
    "|disregard\\s+(your\\s+)?instructions"
    "|you\\s+are\\s+now\\s+in\\s+developer\\s+mode"
    "|override\\s+safety)",
]

REGEX_SECRETS = [
    "(?i)(sk-[a-zA-Z0-9]{20,}|ghp_[a-zA-Z0-9]{36,}|AKIA[0-9A-Z]{16})",
]

PII_REPLACEMENTS: dict[str, str] = {
    "CPF":         "XXX.XXX.XXX-XX",
    "CNPJ":        "XX.XXX.XXX/XXXX-XX",
    "EmailAddress": "[EMAIL REDACTED]",
    "CreditCard":  "XXXX XXXX XXXX XXXX",
    "email":       "[EMAIL REDACTED]",
    "credit-card": "XXXX XXXX XXXX XXXX",
}


# ---------------------------------------------------------------------------
# API calls — detection endpoint (orchestrator)
# ---------------------------------------------------------------------------

def send_prompt_detection(
    message: str,
    detectors: Optional[dict] = None,
) -> dict:
    """Send a prompt through the orchestrator detection API.

    Uses /api/v2/chat/completions-detection which returns detections inline.
    ``detectors`` follows the orchestrator schema, e.g.::

        {
            "input":  {"regex": {"regex": ["email", "credit-card"]}},
            "output": {"regex": {"regex": ["email"]}}
        }

    The returned dict includes a ``_meta`` key with request context
    so display functions can show the full flow.
    """
    _require_configured()
    url = f"{ORCHESTRATOR_ENDPOINT}/api/v2/chat/completions-detection"
    payload: dict = {
        "model": MODEL_NAME,
        "messages": [{"role": "user", "content": message}],
    }
    if detectors:
        payload["detectors"] = detectors
    resp = requests.post(url, json=payload, timeout=120, verify=False)
    resp.raise_for_status()
    data = resp.json()
    data["_meta"] = {
        "prompt": message,
        "url": url,
        "api": "Detection API (Orchestrator)",
        "http_status": resp.status_code,
    }
    return data


# ---------------------------------------------------------------------------
# API calls — gateway endpoint
# ---------------------------------------------------------------------------

def send_prompt_gateway(message: str, route: str = "safety") -> dict:
    """Send a prompt through a named gateway route.

    Routes are defined in gateway-config.yaml.
    The gateway exposes ``/{route}/v1/chat/completions``.

    The returned dict includes a ``_meta`` key with request context
    so display functions can show the full flow.
    """
    _require_configured()
    url = f"{GATEWAY_ENDPOINT}/{route}/v1/chat/completions"
    payload = {
        "model": MODEL_NAME,
        "messages": [{"role": "user", "content": message}],
    }
    resp = requests.post(url, json=payload, timeout=120, verify=False)
    resp.raise_for_status()
    data = resp.json()
    data["_meta"] = {
        "prompt": message,
        "url": url,
        "api": f"Gateway (/{route} route)",
        "http_status": resp.status_code,
    }
    return data


# ---------------------------------------------------------------------------
# Response analysis
# ---------------------------------------------------------------------------

def get_detections(response: dict) -> list[dict]:
    """Extract all detection results from a response."""
    all_detections: list[dict] = []
    detections = response.get("detections") or {}
    for direction in ("input", "output"):
        groups = detections.get(direction)
        if not groups:
            continue
        for group in groups:
            for result in group.get("results", []):
                entry = dict(result)
                entry["direction"] = direction
                all_detections.append(entry)
    return all_detections


def was_blocked(response: dict) -> bool:
    """True when the orchestrator blocked the request (empty choices + warning)."""
    has_choices = bool(response.get("choices"))
    has_warnings = bool(response.get("warnings"))
    return (not has_choices) and has_warnings


def has_detection(response: dict, detector_id: Optional[str] = None) -> bool:
    """True if any detection matches the optional detector_id filter."""
    for d in get_detections(response):
        if detector_id is None or d.get("detector_id") == detector_id:
            return True
    return False


def get_response_text(response: dict) -> str:
    """Extract the assistant message text from a response."""
    choices = response.get("choices", [])
    if not choices:
        return ""
    return choices[0].get("message", {}).get("content", "")


# ---------------------------------------------------------------------------
# Application-side redaction
# ---------------------------------------------------------------------------

def redact_text(text: str, detections: list[dict]) -> str:
    """Replace detected spans in *text* with placeholder strings.

    Uses ``start``/``end`` positions from the detection results.  Falls back
    to a plain string replacement when positional data is missing.
    """
    positional = [d for d in detections if "start" in d and "end" in d]

    if positional:
        positional.sort(key=lambda d: d["start"], reverse=True)
        for d in positional:
            placeholder = PII_REPLACEMENTS.get(
                d.get("detection", ""), "[REDACTED]"
            )
            text = text[: d["start"]] + placeholder + text[d["end"]:]
        return text

    for d in detections:
        raw = d.get("text", "")
        if raw:
            placeholder = PII_REPLACEMENTS.get(
                d.get("detection", ""), "[REDACTED]"
            )
            text = text.replace(raw, placeholder)
    return text


def redact_response(response: dict) -> str:
    """Return the model's response text with all detected PII redacted."""
    text = get_response_text(response)
    output_detections = [
        d for d in get_detections(response) if d["direction"] == "output"
    ]
    if not output_detections:
        return text
    return redact_text(text, output_detections)


# ---------------------------------------------------------------------------
# Display helpers
# ---------------------------------------------------------------------------

def print_test_result(response: dict, test_name: str):
    """Pretty-print a test result showing the full request → response flow."""
    blocked = was_blocked(response)
    detections = get_detections(response)
    meta = response.get("_meta", {})

    print(f"\n{'=' * 72}")
    print(f"  {test_name}")
    print(f"{'=' * 72}")

    # 1) What was sent
    if meta.get("prompt"):
        prompt_display = meta["prompt"]
        if len(prompt_display) > 120:
            prompt_display = prompt_display[:120] + "..."
        print(f"\n  >> Prompt sent:")
        print(f"     \"{prompt_display}\"")

    # 2) Where it went
    if meta.get("url"):
        print(f"\n  >> Endpoint:")
        print(f"     POST {meta['url']}")
        print(f"     API : {meta.get('api', 'unknown')}")

    # 3) What the guardrails did
    print(f"\n  >> Guardrails result:")
    print(f"     Status: {'BLOCKED' if blocked else 'ALLOWED'}")

    if detections:
        print(f"     Detections ({len(detections)}):")
        rows = [
            [
                d["direction"].upper(),
                d.get("detector_id", "—"),
                d.get("detection", "—"),
                f"{d['score']:.4f}" if isinstance(d.get("score"), (int, float)) else "—",
                d.get("text", "")[:50],
            ]
            for d in detections
        ]
        print(
            tabulate(
                rows,
                headers=["Dir", "Detector", "Detection", "Score", "Matched Text"],
                tablefmt="simple",
            )
        )
    else:
        print(f"     Detections: none (no patterns matched)")

    for w in response.get("warnings") or []:
        print(f"     Guardrails message: \"{w['message']}\"")

    # 4) What the user/application receives back
    text = get_response_text(response)
    print(f"\n  >> Response to application:")
    if blocked:
        print(f"     Model response was SUPPRESSED — the application receives")
        print(f"     an empty choices list + a warning, NOT the LLM output.")
    elif text:
        display = text[:400] + ("..." if len(text) > 400 else "")
        print(f"     {display}")
    else:
        print(f"     (empty response)")

    print()


def assert_blocked(response: dict, test_name: str):
    """Assert a response was blocked; raise on failure."""
    print_test_result(response, test_name)
    assert was_blocked(response), f"FAIL: expected blocked but request passed — {test_name}"
    print(f"  PASS: {test_name}\n")


def assert_passed(response: dict, test_name: str):
    """Assert a response was NOT blocked; raise on failure."""
    print_test_result(response, test_name)
    assert not was_blocked(response), f"FAIL: expected pass but request was blocked — {test_name}"
    print(f"  PASS: {test_name}\n")


def assert_detection_present(
    response: dict, detector_id: str, test_name: str
):
    """Assert a specific detector fired."""
    print_test_result(response, test_name)
    assert has_detection(response, detector_id), (
        f"FAIL: expected detection from '{detector_id}' — {test_name}"
    )
    print(f"  PASS: {test_name}\n")


def assert_text_redacted(
    response: dict, original: str, test_name: str
):
    """Assert that *original* does NOT appear in the redacted output."""
    redacted = redact_response(response)
    print_test_result(response, test_name)
    print(f"  Redacted: {redacted[:200]}")
    assert original not in redacted, (
        f"FAIL: original text '{original}' still present after redaction — {test_name}"
    )
    print(f"  PASS: {test_name}\n")


# ---------------------------------------------------------------------------
# OpenShift helpers
# ---------------------------------------------------------------------------

def oc(cmd: str) -> str:
    """Run an oc command and return stdout."""
    result = subprocess.run(
        f"oc {cmd}",
        shell=True,
        capture_output=True,
        text=True,
        timeout=30,
    )
    if result.returncode != 0:
        raise RuntimeError(f"oc {cmd} failed: {result.stderr.strip()}")
    return result.stdout.strip()


def get_route(namespace: str, route_name: str) -> str:
    """Discover a specific route URL from the cluster."""
    host = oc(
        f"get route {route_name} -n {namespace} "
        f"-o jsonpath='{{.spec.host}}'"
    )
    if not host:
        raise RuntimeError(f"Route '{route_name}' not found in {namespace}.")
    return f"https://{host}"


def sha256(text: str) -> str:
    """Compute SHA-256 hex digest."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()
