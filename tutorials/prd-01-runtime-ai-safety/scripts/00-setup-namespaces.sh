#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$SCRIPT_DIR/config.sh"

echo "============================================================"
echo " PRD-01 | Step 0: Verify Prerequisites"
echo "============================================================"
echo ""

if ! oc whoami &>/dev/null; then
  echo "ERROR: Not logged in to OpenShift. Run 'oc login' first."
  exit 1
fi
echo "Logged in as: $(oc whoami)"
echo "Server:       $(oc whoami --show-server)"
echo ""

echo "Checking namespace '$NAMESPACE'..."
if oc get namespace "$NAMESPACE" &>/dev/null; then
  echo "  Namespace exists."
else
  echo "  Creating namespace '$NAMESPACE'..."
  oc create namespace "$NAMESPACE"
fi
echo ""

echo "Checking model '$MODEL_NAME'..."
if oc get inferenceservice "$MODEL_NAME" -n "$NAMESPACE" &>/dev/null; then
  IS_READY=$(oc get inferenceservice "$MODEL_NAME" -n "$NAMESPACE" \
    -o jsonpath='{.status.conditions[?(@.type=="Ready")].status}' 2>/dev/null || echo "")
  echo "  InferenceService found. Ready: ${IS_READY:-unknown}"
else
  echo "  WARNING: InferenceService '$MODEL_NAME' not found in '$NAMESPACE'."
  echo "  Deploy a model first, then re-run this script."
  exit 1
fi
echo ""

echo "Checking TrustyAI CRDs..."
if oc get crd guardrailsorchestrators.trustyai.opendatahub.io &>/dev/null; then
  echo "  GuardrailsOrchestrator CRD found."
else
  echo "  ERROR: GuardrailsOrchestrator CRD not found."
  echo "  Ensure TrustyAI is enabled in DataScienceCluster (managementState: Managed)."
  exit 1
fi
echo ""

echo "Prerequisites verified."
