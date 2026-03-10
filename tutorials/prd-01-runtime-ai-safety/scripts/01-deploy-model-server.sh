#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$SCRIPT_DIR/config.sh"

echo "============================================================"
echo " PRD-01 | Step 1: Model Server (skip if already deployed)"
echo "============================================================"
echo ""

if oc get inferenceservice "$MODEL_NAME" -n "$NAMESPACE" &>/dev/null; then
  IS_READY=$(oc get inferenceservice "$MODEL_NAME" -n "$NAMESPACE" \
    -o jsonpath='{.status.conditions[?(@.type=="Ready")].status}' 2>/dev/null || echo "")
  echo "InferenceService '$MODEL_NAME' already exists. Ready: ${IS_READY:-unknown}"
  echo ""
  echo "Skipping model deployment."
  echo "If you need to redeploy, delete it first:"
  echo "  oc delete inferenceservice $MODEL_NAME -n $NAMESPACE"
  exit 0
fi

echo "No InferenceService '$MODEL_NAME' found in '$NAMESPACE'."
echo ""
echo "Deploy a model via the OpenShift AI Dashboard:"
echo "  1. Open the OpenShift AI Dashboard"
echo "  2. Create a new model server (vLLM runtime)"
echo "  3. Deploy your model (e.g., llama-32-3b-instruct)"
echo "  4. Wait for the model to become Ready"
echo ""
echo "Once deployed, re-run this script to verify."
exit 1
