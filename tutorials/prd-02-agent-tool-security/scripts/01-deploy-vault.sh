#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$SCRIPT_DIR/config.sh"

echo "============================================================"
echo " PRD-02 | Step 1: Deploy Vault (dev mode)"
echo "============================================================"
echo ""

# -- Deploy Vault -------------------------------------------------------------
echo "Deploying Vault..."
envsubst < "$SCRIPT_DIR/manifests/vault-deployment.yaml" | oc apply -f -
echo ""

echo "Waiting for Vault pod to be ready (timeout: $VAULT_READY_TIMEOUT)..."
oc wait --for=condition=Ready pod \
  -l app=vault \
  -n "$NAMESPACE_AGENTS" \
  --timeout="$VAULT_READY_TIMEOUT"
echo ""

# -- Configure Vault via API --------------------------------------------------
VAULT_POD=$(oc get pods -n "$NAMESPACE_AGENTS" -l app=vault -o jsonpath='{.items[0].metadata.name}')
VAULT_EXEC="oc exec -n $NAMESPACE_AGENTS $VAULT_POD -- env VAULT_ADDR=http://127.0.0.1:8200 VAULT_TOKEN=$VAULT_DEV_TOKEN"

echo "Enabling KV v2 secrets engine (default in dev mode)..."
$VAULT_EXEC vault secrets list | grep -q "^secret/" && echo "  Already enabled." || \
  $VAULT_EXEC vault secrets enable -path=secret kv-v2
echo ""

echo "Writing demo credentials to $VAULT_SECRET_PATH..."
$VAULT_EXEC vault kv put secret/ai-agent-readonly \
  aws_access_key_id=AKIAEXAMPLE123456 \
  aws_secret_access_key=wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLE \
  created_by=prd02-setup
echo ""

echo "Creating ai-agent-readonly policy..."
$VAULT_EXEC sh -c 'vault policy write ai-agent-readonly - <<POLICY
path "secret/data/ai-agent-readonly" {
  capabilities = ["read"]
}
path "secret/metadata/ai-agent-readonly" {
  capabilities = ["read", "list"]
}
POLICY'
echo ""

echo "Enabling Kubernetes auth backend..."
$VAULT_EXEC vault auth list | grep -q "^kubernetes/" && echo "  Already enabled." || \
  $VAULT_EXEC vault auth enable kubernetes

K8S_HOST="https://kubernetes.default.svc"
echo "Configuring Kubernetes auth (host: $K8S_HOST)..."
$VAULT_EXEC sh -c "vault write auth/kubernetes/config \
  kubernetes_host=$K8S_HOST"
echo ""

echo "Creating Kubernetes auth role 'ai-agent'..."
$VAULT_EXEC vault write auth/kubernetes/role/ai-agent \
  bound_service_account_names=rag-agent-sa \
  bound_service_account_namespaces="$NAMESPACE_AGENTS" \
  policies=ai-agent-readonly \
  ttl="$VAULT_CREDENTIAL_TTL"
echo ""

echo "Verifying Vault setup..."
$VAULT_EXEC vault kv get secret/ai-agent-readonly
echo ""
echo "Done. Vault is deployed and configured."
echo "Next step: deploy External Secrets → ./scripts/02-deploy-external-secrets.sh"
