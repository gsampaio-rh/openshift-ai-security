#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$SCRIPT_DIR/config.sh"

echo "============================================================"
echo " PRD-01 | Step 3: Deploy ML-Based Detectors"
echo "============================================================"
echo ""
echo "This script deploys two ML detectors:"
echo "  1. Granite Guardian HAP 38M     (hate/abuse/profanity)  — CPU"
echo "  2. DeBERTa Prompt Injection v2  (injection/jailbreak)   — CPU"
echo ""

# ── Step 1: Deploy MinIO model storage ──────────────────────────────────────

echo "── Step 1/4: Deploy MinIO model storage ──"

if oc get deployment minio-detector-models -n "$NAMESPACE" &>/dev/null; then
  echo "MinIO deployment already exists."
else
  echo "Creating MinIO storage and downloading detector models..."
  oc apply -n "$NAMESPACE" -f "$SCRIPT_DIR/manifests/detector-model-storage.yaml"
fi

echo "Waiting for MinIO pod to be ready (model download may take 10-20 min)..."
oc wait --for=condition=Available \
  deployment/minio-detector-models \
  -n "$NAMESPACE" \
  --timeout=1800s 2>/dev/null || {
    echo "MinIO pod not ready yet. Checking init container status..."
    oc get pods -n "$NAMESPACE" -l app=minio-detector-models -o wide
    echo ""
    echo "Monitor download progress with:"
    echo "  oc logs -n $NAMESPACE -l app=minio-detector-models -c download-models -f"
    echo ""
    echo "Re-run this script after downloads complete."
    exit 1
  }
echo "MinIO is ready."
echo ""

# ── Step 2: Deploy HAP detector ──────────────────────────────────────────────

echo "── Step 2/4: Deploy HAP detector (CPU) ──"

if oc get inferenceservice hap-detector -n "$NAMESPACE" &>/dev/null; then
  echo "HAP detector already exists."
else
  oc apply -n "$NAMESPACE" -f "$SCRIPT_DIR/manifests/hap-detector.yaml"
  echo "HAP detector deployed."
fi
echo ""

# ── Step 3: Deploy Prompt Injection detector ─────────────────────────────────

echo "── Step 3/4: Deploy Prompt Injection detector (CPU) ──"

if oc get inferenceservice prompt-injection-detector -n "$NAMESPACE" &>/dev/null; then
  echo "Prompt Injection detector already exists."
else
  oc apply -n "$NAMESPACE" -f "$SCRIPT_DIR/manifests/prompt-injection-detector.yaml"
  echo "Prompt Injection detector deployed."
fi
echo ""

# ── Step 4: Update orchestrator with ML detectors ────────────────────────────

echo "── Step 4/4: Update orchestrator config ──"

MODEL_HOSTNAME="${MODEL_NAME}-predictor.${NAMESPACE}.svc.cluster.local"

sed -e "s|__MODEL_HOSTNAME__|${MODEL_HOSTNAME}|g" \
    -e "s|__MODEL_PORT__|${MODEL_PORT}|g" \
    "$SCRIPT_DIR/manifests/orchestrator-config.yaml" \
  | oc apply -n "$NAMESPACE" -f -

oc apply -n "$NAMESPACE" -f "$SCRIPT_DIR/manifests/gateway-config.yaml"

echo "Restarting orchestrator to pick up new detectors..."
oc rollout restart deployment/"${ORCHESTRATOR_NAME}" -n "$NAMESPACE" 2>/dev/null || \
  oc delete pod -l "app=${ORCHESTRATOR_NAME}" -n "$NAMESPACE" 2>/dev/null || true
echo ""

# ── Wait for everything to come up ──────────────────────────────────────────

echo "Waiting for all detector pods to be ready..."
echo ""

for SVC in hap-detector prompt-injection-detector; do
  echo -n "  ${SVC}: "
  if oc wait --for=condition=Ready pod \
    -l "serving.kserve.io/inferenceservice=${SVC}" \
    -n "$NAMESPACE" \
    --timeout=300s &>/dev/null; then
    echo "READY"
  else
    echo "NOT READY (may still be loading model)"
  fi
done

echo -n "  orchestrator: "
if oc wait --for=condition=Ready pod \
  -l "app=${ORCHESTRATOR_NAME}" \
  -n "$NAMESPACE" \
  --timeout=300s &>/dev/null; then
  echo "READY"
else
  echo "NOT READY"
fi

echo ""

# ── Verify health ───────────────────────────────────────────────────────────

HEALTH_ROUTE=$(oc get route guardrails-orchestrator-health -n "$NAMESPACE" \
  -o jsonpath='{.spec.host}' 2>/dev/null || echo "")

if [[ -n "$HEALTH_ROUTE" ]]; then
  echo "Orchestrator health check:"
  curl -sk "https://${HEALTH_ROUTE}/info" 2>/dev/null | python3 -m json.tool 2>/dev/null || echo "  (health endpoint not responding yet)"
fi

echo ""
echo "============================================================"
echo " ML Detectors Deployed"
echo "============================================================"
echo ""
echo "New gateway routes:"
echo "  /ml-safety/v1/chat/completions     — HAP + Prompt Injection (ML)"
echo "  /ml-injection/v1/chat/completions  — ML Prompt Injection only"
echo "  /full-safety/v1/chat/completions   — Regex + ML combined"
echo ""
echo "Existing routes still work:"
echo "  /pii, /safety, /injection, /secrets, /passthrough"
echo ""
