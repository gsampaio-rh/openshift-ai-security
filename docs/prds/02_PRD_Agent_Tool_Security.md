# PRD-02: Agent & Tool Security (LLaMA Stack)

**Customer:** Acme Corp | **PoC Area:** 2 of 10 | **Version:** 1.0

**AI-IDs Covered:** AI-106, AI-109, AI-110, AI-111, AI-112


---


## 1. Objective

Demonstrate that OpenShift AI governs AI agents and their tools with enterprise-grade security controls: tool allowlists prevent unauthorized operations, parameter validation blocks malicious inputs, human-in-the-loop approval gates sensitive actions, and ephemeral credentials ensure agents never hold long-lived secrets. The customer must see an agent blocked from calling an unapproved tool, paused while awaiting human approval for a risky action, and credentials automatically revoked after task completion.


---


## 2. Scope

| AI-ID | Customer Question |
|-------|-------------------|
| AI-106 | Impor politicas de allowlist/denylist para modelos, plugins e conectores externos? |
| AI-109 | Governa plugins/tools com controles de seguranca (permissoes minimas, validacao de parametros, isolamento, timeouts)? |
| AI-110 | Suporta avaliacao de risco de plugins/tools (scanning, revisao de permissoes, testes adversariais) antes de habilitar? |
| AI-111 | Permite restringir autonomia de agentes e exigir human-in-the-loop para acoes de alto risco? |
| AI-112 | Integra com IAM/segredos para credenciais efemeras e permissoes minimas por tarefa/tempo? |


---


## 3. Components Required

| Component | Version / Source | Role |
|-----------|-----------------|------|
| LLaMA Stack | Tech Preview (OpenShift AI 3.2+) | Agent runtime with tool management |
| FMS-Guardrails Orchestrator | TrustyAI Operator | Function-call monitoring |
| External Secrets Operator (ESO) | OperatorHub (latest) | Vault integration for dynamic secrets |
| HashiCorp Vault | Dev mode (on-cluster) | Dynamic secret generation, credential TTL |
| cosign | CLI tool | Container image signing |
| Advanced Cluster Security (ACS) | OperatorHub | Image vulnerability scanning |


---


## 4. Infrastructure Prerequisites

- PRD-01 completed (LLaMA Stack and Guardrails Orchestrator operational)
- Namespace `ai-agents` created with restricted NetworkPolicies
- Vault instance deployed in dev mode with Kubernetes auth backend configured
- External Secrets Operator installed and SecretStore pointing to Vault
- cosign installed on build nodes for image signing
- Slack or email webhook configured for approval notifications


---


## 5. Dependencies on Other PRDs

| PRD | Dependency |
|-----|-----------|
| PRD-01 | LLaMA Stack runtime must be deployed and shields operational |
| PRD-01 | FMS-Guardrails function-call monitoring detector available |


---


## 6. Deliverables

### 6.1 Demo Agent with Three Tool Profiles

Build a LLaMA Stack agent ("ai-assistant") with three tools representing different security postures:

| Tool | Risk Level | Behavior |
|------|-----------|----------|
| `search_knowledge_base` | Low | Always allowed, no approval needed |
| `export_customer_report` | High | Requires human approval before execution |
| `delete_database_records` | Critical | Blocked entirely (not in allowlist) |

### 6.2 Tool Allowlist Configuration

- LLaMA Stack agent config defining `allowed_actions` and `forbidden_actions`
- Guardrails function-call monitor with denylist rules for `delete_*` and `transfer_funds`

### 6.3 Infrastructure Security Manifests

- **NetworkPolicy** for `ai-agents` namespace: tool pods can only reach approved internal services (S3, knowledge base), no external internet access
- **SecurityContextConstraints**: tools run as non-root, read-only filesystem, no privilege escalation
- **ResourceLimits**: CPU/memory quotas and execution timeouts per tool (e.g., 500m CPU, 512Mi memory, 30s timeout)
- **Dedicated ServiceAccount** per tool with minimal RBAC (only access to required resources)

### 6.4 Human-in-the-Loop Approval Workflow

- `export_customer_report` tool configured with `requires_human_approval: true`
- Approval request generates notification via webhook (Slack or email)
- Approval/rejection decision logged with approver identity, timestamp, justification
- Agent execution pauses until approval or timeout (configurable, e.g., 24h)

### 6.5 Ephemeral Credentials Setup

**Vault Dynamic Secrets:**
- Vault path `aws/creds/ai-agent-readonly` configured with 1-hour TTL
- ExternalSecret in `ai-agents` namespace referencing Vault path, refreshInterval 1h
- Kubernetes Secret auto-created and refreshed

**Service Account Tokens:**
- Dedicated SA `rag-agent-sa` with minimal RBAC (get configmaps, get one specific secret)
- Token TTL configured (default 1h, auto-rotated)

**Task-Specific Credentials:**
- LLaMA Stack tool config with `credential_ttl: 15m` and `on_task_complete: revoke`
- Post-task revocation call to Vault lease revoke API

### 6.6 Image Signing Pipeline

- Tekton task that signs tool container images with cosign before push to registry
- OpenShift admission policy rejecting unsigned images in `ai-agents` namespace
- ACS deployment policy scanning tool images for CVEs before allowing deployment

### 6.7 Observability Configuration

- OpenTelemetry instrumentation on LLaMA Stack for tool call tracing
- Structured JSON log format for every tool invocation (user, agent, tool, params, result, trace_id)
- Prometheus metrics: `tool_invocations_total`, `tool_execution_duration_seconds`, `tool_failures_total`


---


## 7. Demonstration Flow

1. **Show agent configuration.** Display the agent's allowed/forbidden tool lists. Explain the three-tier security model (allowed, approval-required, blocked).

2. **Blocked tool test.** Ask the agent to perform a task that requires `delete_database_records`. Show LLaMA Stack blocks the call with "Tool not in allowlist for this project." Show the alert sent to the security team and the audit log entry.

3. **Approved tool test.** Ask the agent a question that triggers `search_knowledge_base`. Show the tool executes immediately with no approval gate. Show the structured log with trace_id.

4. **Human approval test.** Ask the agent to export a customer report. Show the agent pauses with "Pending approval." Show the notification arriving in Slack/email. Approve the request. Show the tool executes and the approval is logged with approver identity.

5. **Approval rejection test.** Trigger the same export request. This time, reject it. Show the agent receives the rejection and does not execute the tool.

6. **Parameter validation test.** Manually craft a tool call with a path traversal parameter (`../../etc/passwd`). Show LLaMA Stack rejects the parameter before execution.

7. **Pod security test.** Run `oc describe pod` on a running tool pod. Show it runs as non-root, read-only filesystem, no privilege escalation.

8. **Timeout test.** Configure a tool with a 5-second timeout and trigger a slow operation. Show execution is terminated after the timeout.

9. **Ephemeral credentials test.** Show the Vault audit log as the agent requests credentials. Show the credential TTL (15 minutes). After the task completes, show the credential is immediately revoked (lease no longer valid). Attempt to reuse the credential -- it fails.

10. **Image signing test.** Attempt to deploy a tool container image without a cosign signature. Show OpenShift rejects the deployment.


---


## 8. Acceptance Criteria

- [ ] **AC-2.1** Agent attempts to call a tool not in its allowlist -- LLaMA Stack blocks execution and logs the attempt (AI-106, AI-109)
- [ ] **AC-2.2** Agent calls an approved tool with a path traversal parameter (e.g., `../../etc/passwd`) -- parameter validation rejects it (AI-109)
- [ ] **AC-2.3** Tool pod runs as non-root, read-only filesystem, no privilege escalation (verify via `oc describe pod`) (AI-109)
- [ ] **AC-2.4** Agent attempts a high-risk action (e.g., `export_confidential_data`) -- execution pauses and notification is sent to approver (AI-111)
- [ ] **AC-2.5** Approver rejects the request -- agent receives rejection and does not execute the tool (AI-111)
- [ ] **AC-2.6** Agent accesses S3 using ESO/Vault credentials -- credentials expire after configured TTL (e.g., 1 hour) and new ones are issued automatically (AI-112)
- [ ] **AC-2.7** After a tool task completes with `on_task_complete: revoke` -- credentials are revoked immediately (verify in Vault audit log) (AI-112)
- [ ] **AC-2.8** Submit a new tool image without cosign signature -- OpenShift blocks deployment (AI-110)
- [ ] **AC-2.9** Every tool call produces a structured log with: user, agent, tool, parameters, result, trace_id (AI-109)
- [ ] **AC-2.10** Tool execution exceeds configured timeout (e.g., 30s) -- execution is terminated (AI-109)


---


## 9. Risks & Mitigations

| Risk | Impact | Mitigation |
|------|--------|------------|
| LLaMA Stack is Tech Preview -- API may change | Demo scripts may break with updates | Pin to specific LLaMA Stack version for PoC; document version used |
| Vault dev mode is not production-grade | Customer may question security of Vault itself | Clarify that dev mode is for PoC only; production deployment uses HA Vault with TLS |
| Human approval workflow is custom (not built into LLaMA Stack UI) | Requires webhook integration work | Build a minimal approval endpoint (or use Slack interactive messages) for the demo |
| cosign image signing requires build pipeline changes | Additional setup time | Pre-sign demo images; show the verification step only |


---


## 10. Open Questions

1. Does the customer have a Slack workspace available, or should we use email for approval notifications?
2. Are there specific tool categories (database, file system, API) that the customer wants to see in the demo?
3. Should the Vault integration demo use AWS dynamic secrets (IRSA) or generic key-value secrets?
4. Is ACS already deployed in the customer's environment, or should we include it in the PoC cluster?
