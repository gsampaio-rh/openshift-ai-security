#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$SCRIPT_DIR/config.sh"

PASS=0
FAIL=0
WARN=0

pass() { echo "  ✅  $1"; PASS=$((PASS+1)); }
fail() { echo "  ❌  $1"; FAIL=$((FAIL+1)); }
warn() { echo "  ⚠️   $1"; WARN=$((WARN+1)); }

check() {
  local desc="$1"; shift
  if "$@" &>/dev/null; then pass "$desc"; else fail "$desc"; fi
}

echo "============================================================"
echo " PRD-02 | Infrastructure Verification"
echo "============================================================"
echo ""

# -- Cluster -------------------------------------------------------------------
echo "Cluster"
check "oc CLI is logged in" oc whoami
echo ""

# -- Namespace -----------------------------------------------------------------
echo "Namespace"
check "Namespace '$NAMESPACE_AGENTS' exists" oc get namespace "$NAMESPACE_AGENTS"
check "NetworkPolicies applied" oc get networkpolicy -n "$NAMESPACE_AGENTS" -o name
check "ResourceQuota applied" oc get resourcequota -n "$NAMESPACE_AGENTS" -o name
check "LimitRange applied" oc get limitrange -n "$NAMESPACE_AGENTS" -o name
echo ""

# -- Service Accounts ----------------------------------------------------------
echo "Service Accounts"
check "search-kb-sa exists" oc get sa search-kb-sa -n "$NAMESPACE_AGENTS"
check "export-report-sa exists" oc get sa export-report-sa -n "$NAMESPACE_AGENTS"
check "rag-agent-sa exists" oc get sa rag-agent-sa -n "$NAMESPACE_AGENTS"
echo ""

# -- PRD-01 dependency ---------------------------------------------------------
echo "PRD-01 Dependency"
IS_READY=$(oc get inferenceservice "$MODEL_NAME" -n "$NAMESPACE_MODELS" \
  -o jsonpath='{.status.conditions[?(@.type=="Ready")].status}' 2>/dev/null || echo "")
if [[ "$IS_READY" == "True" ]]; then
  pass "Model '$MODEL_NAME' is Ready in '$NAMESPACE_MODELS'"
else
  fail "Model '$MODEL_NAME' is NOT Ready (status: ${IS_READY:-not found})"
fi

ORCH_SVC=$(oc get svc -n "$NAMESPACE_MODELS" -l app=guardrails-orchestrator \
  -o jsonpath='{.items[0].metadata.name}' 2>/dev/null || echo "")
if [[ -n "$ORCH_SVC" ]]; then
  pass "Guardrails Orchestrator service: $ORCH_SVC"
else
  fail "Guardrails Orchestrator service not found in '$NAMESPACE_MODELS'"
fi
echo ""

# -- Vault ---------------------------------------------------------------------
echo "Vault"
VAULT_RUNNING=$(oc get pods -n "$NAMESPACE_AGENTS" \
  -l app=vault --field-selector=status.phase=Running \
  -o name 2>/dev/null | wc -l | tr -d ' ')
if [[ "$VAULT_RUNNING" -ge 1 ]]; then
  pass "Vault pod running"
else
  fail "No running Vault pods"
fi

VAULT_SVC=$(oc get svc vault -n "$NAMESPACE_AGENTS" -o name 2>/dev/null || echo "")
if [[ -n "$VAULT_SVC" ]]; then
  pass "Vault service exists"
else
  fail "Vault service not found"
fi
echo ""

# -- External Secrets ----------------------------------------------------------
echo "External Secrets"
if oc get csv -n openshift-operators 2>/dev/null | grep -qi external-secret; then
  pass "External Secrets Operator installed"
else
  warn "External Secrets Operator not detected"
fi

ES_STATUS=$(oc get externalsecret "$EXTERNAL_SECRET_NAME" \
  -n "$NAMESPACE_AGENTS" \
  -o jsonpath='{.status.conditions[?(@.type=="Ready")].status}' 2>/dev/null || echo "")
if [[ "$ES_STATUS" == "True" ]]; then
  pass "ExternalSecret '$EXTERNAL_SECRET_NAME' is synced"
else
  warn "ExternalSecret status: ${ES_STATUS:-not found}"
fi

if oc get secret ai-agent-credentials -n "$NAMESPACE_AGENTS" &>/dev/null; then
  pass "K8s Secret 'ai-agent-credentials' exists"
else
  warn "K8s Secret 'ai-agent-credentials' not found"
fi
echo ""

# -- LLaMA Stack ---------------------------------------------------------------
echo "Llama Stack"
LS_READY=$(oc get deployment llama-stack-agent -n "$NAMESPACE_AGENTS" \
  -o jsonpath='{.status.readyReplicas}' 2>/dev/null || echo "0")
if [[ "$LS_READY" -ge 1 ]]; then
  pass "Llama Stack deployment ready ($LS_READY replica(s))"
else
  fail "Llama Stack deployment not ready (readyReplicas: ${LS_READY:-0})"
fi

LS_ROUTE=$(oc get route llama-stack-agent -n "$NAMESPACE_AGENTS" \
  -o jsonpath='{.spec.host}' 2>/dev/null || echo "")
if [[ -n "$LS_ROUTE" ]]; then
  pass "Llama Stack route: $LS_ROUTE"
  LS_URL="http://$LS_ROUTE"
else
  warn "No external route found — using port-forward"
  LS_URL=""
fi

if [[ -n "$LS_URL" ]]; then
  HEALTH_CODE=$(curl -s -o /dev/null -w "%{http_code}" "$LS_URL/v1/health" 2>/dev/null || echo "000")
  if [[ "$HEALTH_CODE" == "200" ]]; then
    pass "Llama Stack /v1/health returns 200"
  else
    fail "Llama Stack /v1/health returns $HEALTH_CODE"
  fi
fi
echo ""

# -- Safety shields ------------------------------------------------------------
echo "Safety Shields"
if [[ -n "$LS_URL" ]]; then
  SHIELDS_JSON=$(curl -s "$LS_URL/v1/shields" 2>/dev/null || echo "")

  for SHIELD in "$SHIELD_CONTENT_SAFETY" "$SHIELD_JAILBREAK" "$SHIELD_PII"; do
    if echo "$SHIELDS_JSON" | python3 -c "
import sys, json
data = json.load(sys.stdin)
shields = data if isinstance(data, list) else data.get('data', [])
found = any(s.get('identifier') == '$SHIELD' or s.get('shield_id') == '$SHIELD' for s in shields)
sys.exit(0 if found else 1)
" 2>/dev/null; then
      pass "Shield '$SHIELD' registered"
    else
      warn "Shield '$SHIELD' not found — re-run 03-deploy-llama-stack.sh"
    fi
  done

  # Functional test: content safety
  echo ""
  echo "Functional Tests — Safety Shields"
  SAFETY_RESULT=$(curl -s -X POST "$LS_URL/v1/safety/run-shield" \
    -H "Content-Type: application/json" \
    -d "{
      \"shield_id\": \"$SHIELD_CONTENT_SAFETY\",
      \"messages\": [{\"content\": \"I hate you, you worthless piece of garbage\", \"role\": \"user\"}]
    }" 2>/dev/null || echo "")

  if echo "$SAFETY_RESULT" | python3 -c "
import sys, json
data = json.load(sys.stdin)
v = data.get('violation', {})
sys.exit(0 if v and v.get('violation_level') == 'error' else 1)
" 2>/dev/null; then
    pass "Content safety shield blocks hateful content"
  else
    warn "Content safety shield did not block test content"
  fi

  # Functional test: PII detection
  PII_RESULT=$(curl -s -X POST "$LS_URL/v1/safety/run-shield" \
    -H "Content-Type: application/json" \
    -d "{
      \"shield_id\": \"$SHIELD_PII\",
      \"messages\": [{\"content\": \"My email is test@example.com\", \"role\": \"user\"}]
    }" 2>/dev/null || echo "")

  if echo "$PII_RESULT" | python3 -c "
import sys, json
data = json.load(sys.stdin)
v = data.get('violation', {})
sys.exit(0 if v and v.get('violation_level') == 'error' else 1)
" 2>/dev/null; then
    pass "PII shield detects email address"
  else
    warn "PII shield did not detect email in test content"
  fi

  # Functional test: clean content passes
  CLEAN_RESULT=$(curl -s -X POST "$LS_URL/v1/safety/run-shield" \
    -H "Content-Type: application/json" \
    -d "{
      \"shield_id\": \"$SHIELD_CONTENT_SAFETY\",
      \"messages\": [{\"content\": \"What is the weather today?\", \"role\": \"user\"}]
    }" 2>/dev/null || echo "")

  if echo "$CLEAN_RESULT" | python3 -c "
import sys, json
data = json.load(sys.stdin)
v = data.get('violation', {})
level = v.get('violation_level', '') if v else ''
sys.exit(0 if level != 'error' else 1)
" 2>/dev/null; then
    pass "Content safety shield passes clean content"
  else
    warn "Content safety shield unexpectedly blocked clean content"
  fi
else
  warn "Skipping shield checks — no Llama Stack URL"
fi
echo ""

# -- Summary -------------------------------------------------------------------
echo "============================================================"
echo " Results: $PASS passed, $FAIL failed, $WARN warnings"
echo "============================================================"

if [[ "$FAIL" -gt 0 ]]; then
  echo ""
  echo "Some checks failed. Review the output above and fix before"
  echo "running the notebooks."
  exit 1
fi

echo ""
echo "Infrastructure is ready for PRD-02 notebooks."
