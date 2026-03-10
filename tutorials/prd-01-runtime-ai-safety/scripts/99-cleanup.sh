#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$SCRIPT_DIR/config.sh"

echo "============================================================"
echo " PRD-01 | Cleanup Guardrails Infrastructure"
echo "============================================================"
echo ""
echo "This removes ALL guardrails components from '$NAMESPACE':"
echo "  - GuardrailsOrchestrator CR + ConfigMaps"
echo "  - ML detector InferenceServices + ServingRuntimes"
echo "  - MinIO detector model storage + PVC + Secret"
echo ""
echo "The LLM InferenceService ($MODEL_NAME) is NOT deleted."
echo ""

read -rp "Continue? (y/N) " confirm
if [[ "$confirm" != "y" && "$confirm" != "Y" ]]; then
  echo "Aborted."
  exit 0
fi

echo ""

# ── Guardrails Orchestrator ──────────────────────────────────────────────────

echo "── Deleting GuardrailsOrchestrator CR ──"
oc delete guardrailsorchestrator "$ORCHESTRATOR_NAME" -n "$NAMESPACE" --ignore-not-found
echo ""

echo "── Deleting orchestrator ConfigMaps ──"
oc delete configmap "$ORCHESTRATOR_CONFIG_NAME" -n "$NAMESPACE" --ignore-not-found
oc delete configmap "$GATEWAY_CONFIG_NAME" -n "$NAMESPACE" --ignore-not-found
echo ""

# ── ML Detector InferenceServices + ServingRuntimes ──────────────────────────

echo "── Deleting ML detector InferenceServices ──"
for ISVC in hap-detector prompt-injection-detector; do
  oc delete inferenceservice "$ISVC" -n "$NAMESPACE" --ignore-not-found
done
echo ""

echo "── Deleting ML detector ServingRuntimes ──"
for SR in guardrails-detector-runtime-hap guardrails-detector-runtime-prompt-injection; do
  oc delete servingruntime "$SR" -n "$NAMESPACE" --ignore-not-found
done
echo ""

# ── MinIO Detector Model Storage ─────────────────────────────────────────────

echo "── Deleting MinIO detector model storage ──"
oc delete deployment minio-detector-models -n "$NAMESPACE" --ignore-not-found
oc delete service minio-detector-models -n "$NAMESPACE" --ignore-not-found
oc delete pvc minio-detector-models-pvc -n "$NAMESPACE" --ignore-not-found
oc delete secret aws-connection-detector-models -n "$NAMESPACE" --ignore-not-found
echo ""

# ── Wait for cleanup ─────────────────────────────────────────────────────────

echo "Waiting for pods to terminate..."
sleep 10

REMAINING=$(oc get pods -n "$NAMESPACE" --no-headers 2>/dev/null | grep -v "$MODEL_NAME" | wc -l | tr -d ' ')
if [[ "$REMAINING" -gt 0 ]]; then
  echo "Remaining non-model pods:"
  oc get pods -n "$NAMESPACE" --no-headers 2>/dev/null | grep -v "$MODEL_NAME" || true
  echo ""
  echo "These may still be terminating. Re-check in a moment."
else
  echo "All guardrails pods terminated."
fi
echo ""

echo "============================================================"
echo " Cleanup Complete"
echo "============================================================"
echo ""
echo "To redeploy everything:"
echo "  ./02-deploy-guardrails.sh   # Orchestrator + regex"
echo "  ./03-deploy-ml-detectors.sh # ML detectors (HAP + Prompt Injection)"
echo ""
