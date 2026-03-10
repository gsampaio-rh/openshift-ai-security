#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$SCRIPT_DIR/config.sh"

echo "============================================================"
echo " PRD-02 | Step 2: Deploy External Secrets"
echo "============================================================"
echo ""

# -- Check ESO operator -------------------------------------------------------
echo "Checking External Secrets Operator..."
if ! oc get csv -n openshift-operators 2>/dev/null | grep -qi external-secret; then
  echo "WARNING: External Secrets Operator not found."
  echo "Install it from OperatorHub before proceeding:"
  echo "  OperatorHub -> Search 'External Secrets Operator' -> Install"
  echo ""
  read -rp "Continue anyway? (y/N) " confirm
  if [[ "$confirm" != "y" && "$confirm" != "Y" ]]; then
    exit 1
  fi
else
  echo "  External Secrets Operator found."
fi
echo ""

# -- SecretStore ---------------------------------------------------------------
echo "Deploying SecretStore (Vault backend)..."
oc apply -f "$SCRIPT_DIR/manifests/secret-store.yaml"
echo ""

# -- ExternalSecret ------------------------------------------------------------
echo "Deploying ExternalSecret (ai-agent-credentials)..."
oc apply -f "$SCRIPT_DIR/manifests/external-secret.yaml"
echo ""

# -- Wait for sync -------------------------------------------------------------
echo "Waiting for ExternalSecret to sync..."
sleep 5
ES_STATUS=$(oc get externalsecret "$EXTERNAL_SECRET_NAME" \
  -n "$NAMESPACE_AGENTS" \
  -o jsonpath='{.status.conditions[?(@.type=="Ready")].status}' 2>/dev/null || echo "Unknown")

if [[ "$ES_STATUS" == "True" ]]; then
  echo "  ExternalSecret synced successfully."
else
  echo "  ExternalSecret status: $ES_STATUS"
  echo "  This may take a moment. Check with:"
  echo "    oc get externalsecret $EXTERNAL_SECRET_NAME -n $NAMESPACE_AGENTS"
fi
echo ""

# -- Verify K8s Secret was created ---------------------------------------------
if oc get secret ai-agent-credentials -n "$NAMESPACE_AGENTS" &>/dev/null; then
  echo "  K8s Secret 'ai-agent-credentials' created successfully."
else
  echo "  K8s Secret not yet created. ESO may still be syncing."
fi
echo ""
echo "Done. External Secrets integration configured."
echo "Next step: deploy Llama Stack → ./scripts/03-deploy-llama-stack.sh"
