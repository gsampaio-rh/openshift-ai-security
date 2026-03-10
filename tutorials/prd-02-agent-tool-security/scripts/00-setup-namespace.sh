#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$SCRIPT_DIR/config.sh"

echo "============================================================"
echo " PRD-02 | Step 0: Setup Namespace"
echo "============================================================"
echo ""

if ! oc whoami &>/dev/null; then
  echo "ERROR: Not logged in to OpenShift. Run 'oc login' first."
  exit 1
fi
echo "Logged in as: $(oc whoami)"
echo ""

# -- Namespace ----------------------------------------------------------------
echo "Creating namespace $NAMESPACE_AGENTS..."
oc apply -f "$SCRIPT_DIR/manifests/namespace-ai-agents.yaml"
echo ""

# -- NetworkPolicies ----------------------------------------------------------
echo "Applying NetworkPolicies..."
sed -e "s|__NAMESPACE_MODELS__|${NAMESPACE_MODELS}|g" \
  "$SCRIPT_DIR/manifests/network-policy.yaml" \
  | oc apply -f -
echo ""

# -- ResourceQuota + LimitRange -----------------------------------------------
echo "Applying ResourceQuota and LimitRange..."
oc apply -f "$SCRIPT_DIR/manifests/resource-quota.yaml"
echo ""

# -- Service Accounts with minimal RBAC ---------------------------------------
echo "Creating per-tool ServiceAccounts..."
oc apply -f "$SCRIPT_DIR/manifests/agent-service-accounts.yaml"
echo ""

# -- Verify -------------------------------------------------------------------
echo "Verifying namespace..."
oc get namespace "$NAMESPACE_AGENTS" -o name
oc get networkpolicy -n "$NAMESPACE_AGENTS" --no-headers | while read -r line; do
  echo "  NetworkPolicy: $line"
done
oc get resourcequota -n "$NAMESPACE_AGENTS" --no-headers | while read -r line; do
  echo "  ResourceQuota: $line"
done
oc get serviceaccount -n "$NAMESPACE_AGENTS" --no-headers | while read -r line; do
  echo "  ServiceAccount: $line"
done
echo ""
echo "Done. Namespace $NAMESPACE_AGENTS is ready."
echo "Next step: deploy Vault → ./scripts/01-deploy-vault.sh"
