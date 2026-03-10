#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$SCRIPT_DIR/config.sh"

echo "============================================================"
echo " PRD-02 | Step 3: Deploy Llama Stack with Safety Shields"
echo "============================================================"
echo ""
echo " Safety providers:"
echo "   • TrustyAI FMS → PRD-01 Guardrails Orchestrator"
echo "     - HAP detector  → Llama Guard (content safety)"
echo "     - Prompt Injection detector → Prompt Guard (jailbreak)"
echo "     - Regex detector → PII detection"
echo ""

# ==========================================================================
# Step 1/5: Verify PRD-01 dependencies
# ==========================================================================
echo "--- Step 1/5: Verify PRD-01 dependencies ---"

echo "Checking model server '$MODEL_NAME' in '$NAMESPACE_MODELS'..."
IS_READY=$(oc get inferenceservice "$MODEL_NAME" -n "$NAMESPACE_MODELS" \
  -o jsonpath='{.status.conditions[?(@.type=="Ready")].status}' 2>/dev/null || echo "")
if [[ "$IS_READY" != "True" ]]; then
  echo "WARNING: InferenceService '$MODEL_NAME' is not Ready (status: ${IS_READY:-not found})."
  echo "PRD-01 must be deployed first."
  read -rp "Continue anyway? (y/N) " confirm
  [[ "$confirm" == "y" || "$confirm" == "Y" ]] || exit 1
else
  echo "  Model '$MODEL_NAME' is Ready."
fi

echo "Checking Guardrails Orchestrator in '$NAMESPACE_MODELS'..."
ORCH_SVC=$(oc get svc -n "$NAMESPACE_MODELS" -l app=guardrails-orchestrator \
  -o jsonpath='{.items[0].metadata.name}' 2>/dev/null || echo "")
if [[ -z "$ORCH_SVC" ]]; then
  echo "WARNING: Guardrails Orchestrator not found."
  echo "PRD-01 guardrails must be deployed for safety shields."
  read -rp "Continue anyway? (y/N) " confirm
  [[ "$confirm" == "y" || "$confirm" == "Y" ]] || exit 1
else
  echo "  Orchestrator service: $ORCH_SVC"
fi
echo ""

# Orchestrator URL: use the HTTPS route from .env (port 8032 with re-encrypt TLS).
# The internal service port 8034 is health-only; the API is exposed via the route.
if [[ -z "$ORCHESTRATOR_URL" ]]; then
  ORCH_ROUTE=$(oc get route -n "$NAMESPACE_MODELS" -l app=guardrails-orchestrator \
    -o jsonpath='{.items[0].spec.host}' 2>/dev/null || echo "")
  if [[ -n "$ORCH_ROUTE" ]]; then
    ORCHESTRATOR_URL="https://$ORCH_ROUTE"
    echo "  Auto-detected orchestrator route: $ORCHESTRATOR_URL"
    update_env "ORCHESTRATOR_ROUTE" "$ORCHESTRATOR_URL"
  else
    echo "ERROR: ORCHESTRATOR_ROUTE not set in .env and no route found."
    echo "Set it with: ORCHESTRATOR_ROUTE=https://<orchestrator-route-host>"
    exit 1
  fi
fi

MODEL_INTERNAL_URL="${MODEL_ENDPOINT:-http://${MODEL_NAME}-predictor.${NAMESPACE_MODELS}.svc.cluster.local}"
echo "  Orchestrator URL: $ORCHESTRATOR_URL"
echo "  Model URL:        $MODEL_INTERNAL_URL"
echo ""

# ==========================================================================
# Step 2/5: Deploy Llama Stack ConfigMap
# ==========================================================================
echo "--- Step 2/5: Deploy Llama Stack ConfigMap ---"

sed -e "s|__MODEL_ENDPOINT__|${MODEL_INTERNAL_URL}|g" \
    -e "s|__MODEL_NAME__|${MODEL_NAME}|g" \
    -e "s|__ORCHESTRATOR_URL__|${ORCHESTRATOR_URL}|g" \
    "$SCRIPT_DIR/manifests/llama-stack-config.yaml" \
  | oc apply -f -
echo ""

# ==========================================================================
# Step 3/5: Deploy Llama Stack Deployment + Service
# ==========================================================================
echo "--- Step 3/5: Deploy Llama Stack ---"

sed -e "s|__LLAMA_STACK_IMAGE__|${LLAMA_STACK_IMAGE}|g" \
    -e "s|__MODEL_NAME__|${MODEL_NAME}|g" \
    -e "s|__ORCHESTRATOR_URL__|${ORCHESTRATOR_URL}|g" \
    "$SCRIPT_DIR/manifests/llama-stack-deployment.yaml" \
  | oc apply -f -
echo ""

echo "Waiting for Llama Stack pod (timeout: $LLAMA_STACK_READY_TIMEOUT)..."
oc rollout status deployment/llama-stack-agent \
  -n "$NAMESPACE_AGENTS" \
  --timeout="$LLAMA_STACK_READY_TIMEOUT" 2>/dev/null || {
    echo "Waiting for pod readiness..."
    sleep 30
    oc get pods -n "$NAMESPACE_AGENTS" -l app=llama-stack-agent --no-headers
  }
echo ""

# ==========================================================================
# Step 4/5: Create route
# ==========================================================================
echo "--- Step 4/5: Create route ---"

oc expose svc/llama-stack-agent \
  -n "$NAMESPACE_AGENTS" \
  --port=8321 2>/dev/null || echo "  Route already exists."

LS_ROUTE=$(oc get route llama-stack-agent \
  -n "$NAMESPACE_AGENTS" \
  -o jsonpath='{.spec.host}' 2>/dev/null || echo "")

if [[ -n "$LS_ROUTE" ]]; then
  LLAMA_STACK_URL="http://$LS_ROUTE"
  echo "  Route: $LLAMA_STACK_URL"
  update_env "LLAMA_STACK_URL" "$LLAMA_STACK_URL"
else
  echo "  No route found. Use port-forward:"
  echo "  oc port-forward svc/llama-stack-agent $LLAMA_STACK_PORT:8321 -n $NAMESPACE_AGENTS"
  LLAMA_STACK_URL="http://localhost:$LLAMA_STACK_PORT"
fi
echo ""

# ==========================================================================
# Step 5/5: Register safety shields
# ==========================================================================
echo "--- Step 5/5: Register safety shields ---"

# Wait for health endpoint
echo "Waiting for Llama Stack to be ready..."
for i in $(seq 1 30); do
  HEALTH=$(curl -s -o /dev/null -w "%{http_code}" "$LLAMA_STACK_URL/v1/health" 2>/dev/null || echo "000")
  if [[ "$HEALTH" == "200" ]]; then
    echo "  Llama Stack is ready."
    break
  fi
  sleep 5
done

if [[ "$HEALTH" != "200" ]]; then
  echo "WARNING: Llama Stack not reachable ($HEALTH). Shields may not register."
  echo "  You can register them manually from the notebooks."
fi
echo ""

# Shield 1: Llama Guard (content safety via HAP detector)
echo "Registering shield: $SHIELD_CONTENT_SAFETY (content safety via HAP)..."
curl -s -X POST "$LLAMA_STACK_URL/v1/shields" \
  -H "Content-Type: application/json" \
  -d "{
    \"shield_id\": \"$SHIELD_CONTENT_SAFETY\",
    \"provider_shield_id\": \"$SHIELD_CONTENT_SAFETY\",
    \"provider_id\": \"trustyai_fms\",
    \"params\": {
      \"type\": \"content\",
      \"confidence_threshold\": 0.5,
      \"message_types\": [\"user\", \"system\", \"completion\"],
      \"detectors\": {
        \"hap\": {
          \"detector_params\": {}
        }
      }
    }
  }" | python3 -m json.tool 2>/dev/null || echo "  (registration sent)"
echo ""

# Shield 2: Prompt Guard (jailbreak detection via prompt injection detector)
echo "Registering shield: $SHIELD_JAILBREAK (jailbreak via prompt injection)..."
curl -s -X POST "$LLAMA_STACK_URL/v1/shields" \
  -H "Content-Type: application/json" \
  -d "{
    \"shield_id\": \"$SHIELD_JAILBREAK\",
    \"provider_shield_id\": \"$SHIELD_JAILBREAK\",
    \"provider_id\": \"trustyai_fms\",
    \"params\": {
      \"type\": \"content\",
      \"confidence_threshold\": 0.5,
      \"message_types\": [\"user\"],
      \"detectors\": {
        \"prompt_injection\": {
          \"detector_params\": {}
        }
      }
    }
  }" | python3 -m json.tool 2>/dev/null || echo "  (registration sent)"
echo ""

# Shield 3: PII detection (regex detector)
echo "Registering shield: $SHIELD_PII (PII via regex)..."
curl -s -X POST "$LLAMA_STACK_URL/v1/shields" \
  -H "Content-Type: application/json" \
  -d "{
    \"shield_id\": \"$SHIELD_PII\",
    \"provider_shield_id\": \"$SHIELD_PII\",
    \"provider_id\": \"trustyai_fms\",
    \"params\": {
      \"type\": \"content\",
      \"confidence_threshold\": 0.5,
      \"message_types\": [\"user\", \"completion\"],
      \"detectors\": {
        \"regex\": {
          \"detector_params\": {
            \"regex\": [\"email\", \"ssn\", \"credit-card\"]
          }
        }
      }
    }
  }" | python3 -m json.tool 2>/dev/null || echo "  (registration sent)"
echo ""

# Verify shields
echo "Verifying registered shields..."
curl -s "$LLAMA_STACK_URL/v1/shields" | python3 -m json.tool 2>/dev/null || echo "  Could not list shields."
echo ""

echo "============================================================"
echo " Llama Stack deployed with safety shields"
echo "============================================================"
echo ""
echo " Endpoint:    $LLAMA_STACK_URL"
echo " Shields:"
echo "   $SHIELD_CONTENT_SAFETY  → HAP detector (content safety ≈ Llama Guard)"
echo "   $SHIELD_JAILBREAK       → Prompt injection detector (≈ Prompt Guard)"
echo "   $SHIELD_PII             → Regex detector (PII patterns)"
echo ""
echo " These shields are backed by PRD-01's Guardrails Orchestrator."
echo " HAP covers Llama Guard's S1-S13 content categories."
echo " Prompt injection covers Prompt Guard's jailbreak detection."
echo ""
echo "Next step: verify all infrastructure → ./scripts/99-verify.sh"
