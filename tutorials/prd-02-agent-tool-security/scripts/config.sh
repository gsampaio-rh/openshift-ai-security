#!/usr/bin/env bash
# PRD-02 Configuration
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

# -- PRD-01 references (must be deployed first) --------------------------------
export NAMESPACE_MODELS="${NAMESPACE:-my-first-model}"
export MODEL_NAME="${MODEL_NAME:-llama-32-3b-instruct}"
export MODEL_PORT="${MODEL_PORT:-8080}"
export MODEL_ENDPOINT="${MODEL_ENDPOINT:-http://${MODEL_NAME}-predictor.${NAMESPACE_MODELS}.svc.cluster.local}"

# PRD-01 Guardrails Orchestrator (used by TrustyAI FMS safety provider)
export ORCHESTRATOR_URL="${ORCHESTRATOR_ROUTE:-}"

# -- PRD-02 namespace -----------------------------------------------------------
export NAMESPACE_AGENTS="${NAMESPACE_AGENTS:-ai-agents}"

# -- LLaMA Stack ----------------------------------------------------------------
export LLAMA_STACK_NAME="${LLAMA_STACK_NAME:-llama-stack-agent}"
export LLAMA_STACK_PORT="${LLAMA_STACK_PORT:-8321}"
# Pre-built image with llama-stack-provider-trustyai-fms baked in.
# Built via: scripts/build/Dockerfile → oc new-build in ai-builds namespace.
export LLAMA_STACK_IMAGE="${LLAMA_STACK_IMAGE:-image-registry.openshift-image-registry.svc:5000/ai-builds/llama-stack-agent:latest}"

# -- Safety shields (registered after Llama Stack starts) -----------------------
export SHIELD_CONTENT_SAFETY="${SHIELD_CONTENT_SAFETY:-llama_guard}"
export SHIELD_JAILBREAK="${SHIELD_JAILBREAK:-prompt_guard}"
export SHIELD_PII="${SHIELD_PII:-pii_shield}"

# -- Vault (dev mode) -----------------------------------------------------------
export VAULT_NAME="${VAULT_NAME:-vault}"
export VAULT_DEV_TOKEN="${VAULT_DEV_TOKEN:-root}"
export VAULT_PORT="${VAULT_PORT:-8200}"
export VAULT_SECRET_PATH="${VAULT_SECRET_PATH:-secret/data/ai-agent-readonly}"
export VAULT_CREDENTIAL_TTL="${VAULT_CREDENTIAL_TTL:-1h}"

# -- External Secrets Operator --------------------------------------------------
export SECRET_STORE_NAME="${SECRET_STORE_NAME:-vault-secret-store}"
export EXTERNAL_SECRET_NAME="${EXTERNAL_SECRET_NAME:-ai-agent-credentials}"
export ESO_REFRESH_INTERVAL="${ESO_REFRESH_INTERVAL:-1h}"

# -- Agent configuration --------------------------------------------------------
export AGENT_NAME="${AGENT_NAME:-ai-assistant}"
export TOOL_TIMEOUT_SECONDS="${TOOL_TIMEOUT_SECONDS:-30}"

# -- Timeouts -------------------------------------------------------------------
export VAULT_READY_TIMEOUT="${VAULT_READY_TIMEOUT:-120s}"
export LLAMA_STACK_READY_TIMEOUT="${LLAMA_STACK_READY_TIMEOUT:-300s}"

# -- Helpers (shared with .env) -------------------------------------------------
ENV_FILE="$PROJECT_ROOT/.env"

update_env() {
  local key="$1" value="$2"
  if [[ ! -f "$ENV_FILE" ]]; then
    echo "$key=$value" >> "$ENV_FILE"
  elif grep -q "^${key}=" "$ENV_FILE"; then
    sed -i.bak "s|^${key}=.*|${key}=${value}|" "$ENV_FILE" && rm -f "${ENV_FILE}.bak"
  else
    echo "$key=$value" >> "$ENV_FILE"
  fi
}
