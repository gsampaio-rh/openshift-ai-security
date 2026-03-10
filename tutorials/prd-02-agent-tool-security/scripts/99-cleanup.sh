#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$SCRIPT_DIR/config.sh"

echo "============================================================"
echo " PRD-02 | Cleanup"
echo "============================================================"
echo ""
echo "This will delete ALL PRD-02 resources in '$NAMESPACE_AGENTS'."
echo "PRD-01 resources in '$NAMESPACE_MODELS' are NOT affected."
echo ""

read -rp "Continue? (y/N) " confirm
if [[ "$confirm" != "y" && "$confirm" != "Y" ]]; then
  echo "Aborted."
  exit 0
fi
echo ""

# -- Llama Stack ---------------------------------------------------------------
echo "Deleting Llama Stack..."
oc delete route llama-stack-agent -n "$NAMESPACE_AGENTS" --ignore-not-found
oc delete deployment llama-stack-agent -n "$NAMESPACE_AGENTS" --ignore-not-found
oc delete svc llama-stack-agent -n "$NAMESPACE_AGENTS" --ignore-not-found
oc delete configmap llama-stack-config -n "$NAMESPACE_AGENTS" --ignore-not-found
echo ""

# -- Vault ---------------------------------------------------------------------
echo "Deleting Vault..."
oc delete deployment vault -n "$NAMESPACE_AGENTS" --ignore-not-found
oc delete svc vault -n "$NAMESPACE_AGENTS" --ignore-not-found
echo ""

# -- External Secrets ----------------------------------------------------------
echo "Deleting External Secrets resources..."
oc delete externalsecret "$EXTERNAL_SECRET_NAME" -n "$NAMESPACE_AGENTS" --ignore-not-found 2>/dev/null || true
oc delete secretstore "$SECRET_STORE_NAME" -n "$NAMESPACE_AGENTS" --ignore-not-found 2>/dev/null || true
oc delete secret ai-agent-credentials -n "$NAMESPACE_AGENTS" --ignore-not-found
echo ""

# -- Service Accounts, NetworkPolicies, etc. -----------------------------------
echo "Deleting ServiceAccounts and RBAC..."
oc delete -f "$SCRIPT_DIR/manifests/agent-service-accounts.yaml" --ignore-not-found 2>/dev/null || true
echo ""

echo "Deleting NetworkPolicies..."
oc delete networkpolicy --all -n "$NAMESPACE_AGENTS" --ignore-not-found
echo ""

echo "Deleting ResourceQuota and LimitRange..."
oc delete resourcequota --all -n "$NAMESPACE_AGENTS" --ignore-not-found
oc delete limitrange --all -n "$NAMESPACE_AGENTS" --ignore-not-found
echo ""

# -- Wait and verify -----------------------------------------------------------
sleep 5
echo "Remaining pods in $NAMESPACE_AGENTS:"
oc get pods -n "$NAMESPACE_AGENTS" --no-headers 2>/dev/null || echo "  (none)"
echo ""

echo "============================================================"
echo " Cleanup complete."
echo "============================================================"
echo ""
echo "To redeploy:"
echo "  ./scripts/00-setup-namespace.sh"
echo "  ./scripts/01-deploy-vault.sh"
echo "  ./scripts/02-deploy-external-secrets.sh"
echo "  ./scripts/build/build-image.sh   # (if image not yet built)"
echo "  ./scripts/03-deploy-llama-stack.sh"
echo "  ./scripts/99-verify.sh"
