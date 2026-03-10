#!/usr/bin/env bash
# PRD-01 Configuration
# Loads values from the project-root .env file, with sensible defaults.

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "$SCRIPT_DIR/../../.." && pwd)"

# Load .env if it exists
if [[ -f "$PROJECT_ROOT/.env" ]]; then
  set -a
  # shellcheck source=/dev/null
  source "$PROJECT_ROOT/.env"
  set +a
fi

# -- Namespace (model + guardrails live together) -----------------------------
export NAMESPACE="${NAMESPACE:-my-first-model}"

# -- Model Serving ------------------------------------------------------------
export MODEL_NAME="${MODEL_NAME:-llama-32-3b-instruct}"
export MODEL_PORT="${MODEL_PORT:-8080}"
export MODEL_ENDPOINT="${MODEL_ENDPOINT:-http://${MODEL_NAME}-predictor.${NAMESPACE}.svc.cluster.local}"

# -- Guardrails ---------------------------------------------------------------
export ORCHESTRATOR_NAME="${ORCHESTRATOR_NAME:-guardrails-orchestrator}"
export ORCHESTRATOR_REPLICAS="${ORCHESTRATOR_REPLICAS:-1}"
export ORCHESTRATOR_CONFIG_NAME="${ORCHESTRATOR_CONFIG_NAME:-orchestrator-config}"
export GATEWAY_CONFIG_NAME="${GATEWAY_CONFIG_NAME:-gateway-config}"

# -- Timeouts -----------------------------------------------------------------
export ORCHESTRATOR_READY_TIMEOUT="${ORCHESTRATOR_READY_TIMEOUT:-300s}"
