#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$SCRIPT_DIR/config.sh"

echo "============================================================"
echo " PRD-01 | Step 2: Deploy Guardrails Orchestrator"
echo "============================================================"
echo ""

# ---- Resolve model hostname -------------------------------------------------
MODEL_HOSTNAME="${MODEL_NAME}-predictor.${NAMESPACE}.svc.cluster.local"
echo "Model endpoint: ${MODEL_HOSTNAME}:${MODEL_PORT}"
echo ""

# ---- Deploy orchestrator ConfigMap (template substitution) -------------------
echo "Deploying orchestrator configuration..."
sed -e "s|__MODEL_HOSTNAME__|${MODEL_HOSTNAME}|g" \
    -e "s|__MODEL_PORT__|${MODEL_PORT}|g" \
    "$SCRIPT_DIR/manifests/orchestrator-config.yaml" \
  | oc apply -n "$NAMESPACE" -f -
echo ""

# ---- Deploy gateway ConfigMap ------------------------------------------------
echo "Deploying gateway configuration..."
oc apply -n "$NAMESPACE" -f "$SCRIPT_DIR/manifests/gateway-config.yaml"
echo ""

# ---- Deploy GuardrailsOrchestrator CR ---------------------------------------
echo "Deploying GuardrailsOrchestrator..."
oc apply -n "$NAMESPACE" -f "$SCRIPT_DIR/manifests/guardrails-orchestrator.yaml"
echo ""

# ---- Wait for orchestrator pod to come up ------------------------------------
echo "Waiting for orchestrator pod (timeout: $ORCHESTRATOR_READY_TIMEOUT)..."
oc wait --for=condition=Available \
  "deployment/${ORCHESTRATOR_NAME}" \
  -n "$NAMESPACE" \
  --timeout="$ORCHESTRATOR_READY_TIMEOUT" 2>/dev/null || {
    echo "Waiting for pod directly..."
    oc wait --for=condition=Ready pod \
      -l "app=${ORCHESTRATOR_NAME}" \
      -n "$NAMESPACE" \
      --timeout="$ORCHESTRATOR_READY_TIMEOUT"
  }
echo ""

# ---- Discover routes and update .env ----------------------------------------
GW_ROUTE=$(oc get route guardrails-orchestrator-gateway -n "$NAMESPACE" \
  -o jsonpath='{.spec.host}' 2>/dev/null || echo "")
ORCH_ROUTE=$(oc get route guardrails-orchestrator -n "$NAMESPACE" \
  -o jsonpath='{.spec.host}' 2>/dev/null || echo "")
HEALTH_ROUTE=$(oc get route guardrails-orchestrator-health -n "$NAMESPACE" \
  -o jsonpath='{.spec.host}' 2>/dev/null || echo "")

echo "Guardrails Orchestrator deployed."
echo ""
echo "Routes:"
echo "  Gateway : https://${GW_ROUTE}"
echo "  Health  : https://${HEALTH_ROUTE}"
echo ""

# Update .env with discovered routes
ENV_FILE="$SCRIPT_DIR/../../../.env"
if [[ -f "$ENV_FILE" ]]; then
  # Update or append route values
  for pair in \
    "ORCHESTRATOR_ROUTE=https://${ORCH_ROUTE}" \
    "GATEWAY_ROUTE=https://${GW_ROUTE}" \
    "HEALTH_ROUTE=https://${HEALTH_ROUTE}"; do
    KEY="${pair%%=*}"
    if grep -q "^${KEY}=" "$ENV_FILE"; then
      sed -i.bak "s|^${KEY}=.*|${pair}|" "$ENV_FILE"
    else
      echo "$pair" >> "$ENV_FILE"
    fi
  done
  rm -f "${ENV_FILE}.bak"
  echo "Updated .env with route URLs."
fi
echo ""

echo "Available gateway routes (regex-based):"
echo "  /pii/v1/chat/completions         — PII detection (CPF, CNPJ, email, CC)"
echo "  /safety/v1/chat/completions      — full safety pipeline"
echo "  /injection/v1/chat/completions   — prompt injection detection"
echo "  /secrets/v1/chat/completions     — API key / secret detection"
echo "  /passthrough/v1/chat/completions — no detectors (baseline)"
echo ""
echo "Next step: deploy ML-based detectors (HAP + Prompt Injection):"
echo "  ./scripts/03-deploy-ml-detectors.sh"
