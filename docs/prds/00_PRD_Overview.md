# PRD-00: PoC Overview & Shared Infrastructure

**Customer:** Acme Corp

**Project:** OpenShift AI Security PoC

**Date:** March 2026

**Version:** 1.0


---


## Purpose

This document serves as the master index for the Acme Corp AI Security PoC. It defines the shared infrastructure that underpins all 10 PRDs, maps the dependencies between them, and proposes a phased timeline for execution.

Each individual PRD is a self-contained specification for one demonstration area. Together, the 10 PRDs cover all 72 customer requirements (69 unique, 3 exact duplicates eliminated) from the original RFI.


---


## PRD Index

| PRD | Title | ACs | Phase | Dependencies |
|-----|-------|-----|-------|-------------|
| [01](01_PRD_Runtime_AI_Safety.md) | Runtime AI Safety (Guardrails & Shields) | 11 | 1 | None (foundation) |
| [02](02_PRD_Agent_Tool_Security.md) | Agent & Tool Security (LLaMA Stack) | 10 | 2 | PRD-01 |
| [03](03_PRD_Endpoint_Protection.md) | Endpoint Protection & DoS Prevention | 10 | 1 | None (foundation) |
| [04](04_PRD_Model_Lifecycle.md) | Model Lifecycle & Registry | 7 | 1 | None (foundation) |
| [05](05_PRD_CICD_Pipeline_Security.md) | CI/CD Pipeline Security | 8 | 2 | PRD-01, PRD-04, PRD-06 |
| [06](06_PRD_Testing_RedTeaming.md) | Testing, Evaluation & Red Teaming | 12 | 2 | PRD-01, PRD-04 |
| [07](07_PRD_Audit_Observability_SIEM.md) | Audit, Observability & SIEM | 12 | 2 | PRD-01, PRD-03 |
| [08](08_PRD_Monitoring_Alerts.md) | Monitoring, Alerts & Dashboards | 5 | 2 | PRD-01, PRD-07 |
| [09](09_PRD_Governance_Compliance.md) | Governance & Compliance | 9 | 3 | PRD-03, PRD-04, PRD-07 |
| [10](10_PRD_Shadow_IT_Detection.md) | Shadow IT Detection | 3 | 3 | PRD-04 |
| | **Total** | **87** | | |


---


## Shared Infrastructure

The following infrastructure is required across multiple PRDs and should be provisioned before any individual PRD work begins.

### Cluster

| Resource | Specification |
|----------|---------------|
| OpenShift version | 4.16+ |
| OpenShift AI version | 2.16+ (or 3.x if available) |
| GPU nodes | Minimum 1x NVIDIA A100/A10G (2x recommended for test isolation) |
| Worker nodes | Minimum 3 (standard HA) |
| Storage | S3-compatible (MinIO for PoC) with Object Lock (WORM) support |

### Operators to Install

| Operator | Used By PRDs | Notes |
|----------|-------------|-------|
| TrustyAI | 01, 02, 06 | Deploys Guardrails Orchestrator, Garak provider |
| OpenShift Service Mesh (Istio) | 03, 07 | mTLS, rate limiting, AuthorizationPolicy |
| Authorino | 03 | Model endpoint authentication |
| OpenShift Logging | 07 | Vector/Fluentd log forwarding |
| OpenShift Distributed Tracing (Jaeger/Tempo) | 07 | End-to-end trace_id correlation |
| OpenShift Pipelines (Tekton) | 05, 06 | CI/CD pipelines, security gates |
| OpenShift GitOps (ArgoCD) | 05 | Policy versioning and promotion |
| Red Hat ACS (Advanced Cluster Security) | 09 | Image scanning, misconfiguration detection |
| External Secrets Operator (ESO) | 02 | Vault integration for ephemeral credentials |
| Grafana Operator | 07, 08 | Custom dashboards |

### External Services (PoC-scoped)

| Service | Purpose | PoC Deployment |
|---------|---------|----------------|
| HashiCorp Vault | Dynamic secrets, credential TTL | Dev mode on cluster (single pod) |
| Keycloak | OIDC provider for SSO/MFA demo | Single instance on cluster |
| MinIO | S3-compatible storage with Object Lock | On-cluster, 1 bucket with WORM |
| Git repository | Source for pipelines, GitOps | GitHub or GitLab (customer-provided or new) |
| Slack workspace | Notification webhook for alerts | Single webhook URL |
| Jira (or mock) | GRC integration demo | Webhook endpoint (real Jira or RequestBin) |

### Models to Deploy

| Model | Size | Purpose | GPU Required |
|-------|------|---------|-------------|
| Llama-3-8B (or Granite-3B) | 8B / 3B | Primary demo model for inference | Yes |
| Prompt-Guard-86M | 86M | Prompt injection / jailbreak classifier | No (CPU) |
| Llama Guard 3 | 8B | Content safety classification (13 categories) | Yes (shared) |
| Granite Guardian HAP | 38M | Toxicity / hate / profanity detection | No (CPU) |
| Granite Guardian 2B | 2B | LLM judge for sophisticated attack detection | Yes (shared) |

### Namespaces (Pre-provisioned)

| Namespace | Purpose | PRDs |
|-----------|---------|------|
| `ai-models` | Model serving (vLLM, KServe) | 01, 03, 04 |
| `ai-guardrails` | FMS-Guardrails Orchestrator | 01 |
| `ai-agents` | LLaMA Stack agent runtime | 02 |
| `ai-pipelines` | Kubeflow Pipelines, Tekton | 05, 06 |
| `ai-redteam` | Isolated red-team testing | 06 |
| `ai-logging` | Logging, tracing, SIEM integration | 07 |
| `ai-production` | Production simulation (mTLS, auth) | 03, 09 |
| `ai-staging` | Staging environment | 03, 05, 09 |
| `ai-dev` | Development environment | 03, 09 |
| `team-a` | Governance demo (team A) | 09 |
| `team-b` | Governance demo (team B) | 09 |

### User Accounts (Pre-provisioned)

| User | Role | Purpose |
|------|------|---------|
| `admin@example.com` | cluster-admin | Full access for setup |
| `mlops@example.com` | admin (ai-production) | Model deployment, promotion |
| `datascientist@example.com` | editor (ai-dev, ai-staging) | Model development |
| `auditor@example.com` | viewer (all namespaces) | Read-only audit access |
| `securityteam@example.com` | admin (ai-redteam, ai-guardrails) | Security operations |


---


## Dependency Graph

```mermaid
graph TD
    PRD01[PRD-01: Runtime AI Safety]
    PRD02[PRD-02: Agent & Tool Security]
    PRD03[PRD-03: Endpoint Protection]
    PRD04[PRD-04: Model Lifecycle]
    PRD05[PRD-05: CI/CD Pipeline Security]
    PRD06[PRD-06: Testing & Red Teaming]
    PRD07[PRD-07: Audit & SIEM]
    PRD08[PRD-08: Monitoring & Alerts]
    PRD09[PRD-09: Governance & Compliance]
    PRD10[PRD-10: Shadow IT Detection]

    PRD01 --> PRD02
    PRD01 --> PRD06
    PRD01 --> PRD07
    PRD01 --> PRD08
    PRD01 --> PRD05

    PRD03 --> PRD07
    PRD03 --> PRD09

    PRD04 --> PRD05
    PRD04 --> PRD06
    PRD04 --> PRD09
    PRD04 --> PRD10

    PRD06 --> PRD05
    PRD07 --> PRD08
    PRD07 --> PRD09
```

**Reading the graph:** An arrow from A to B means "B depends on A being completed first."

**Foundation PRDs (no dependencies):** PRD-01, PRD-03, PRD-04 -- these must be built first.


---


## Suggested Timeline

### Phase 1: Foundations (Weeks 1-2)

**Goal:** Cluster operational with models serving, guardrails active, endpoints protected, registry populated.

| Week | Activity |
|------|----------|
| W1 | Cluster provisioning, operator installation, external services (Vault, Keycloak, MinIO), namespace creation, user accounts |
| W1 | **PRD-04**: Model Registry setup, register 2 models, labels, promotion workflow |
| W2 | **PRD-01**: FMS-Guardrails Orchestrator + LLaMA Stack Shields deployment, detector configuration |
| W2 | **PRD-03**: Authorino, rate limiting, mTLS, ResourceQuotas |

### Phase 2: Integration (Weeks 3-4)

**Goal:** Agent security, pipelines, observability, and monitoring fully wired.

| Week | Activity |
|------|----------|
| W3 | **PRD-02**: LLaMA Stack agent with tools, Vault integration, approval workflows |
| W3 | **PRD-07**: Logging stack, tracing, SIEM forwarding, WORM storage |
| W4 | **PRD-05**: Tekton pipelines with security gates, ArgoCD, prompt validation |
| W4 | **PRD-06**: Garak red-teaming, LM-Eval, InstructLab, A/B comparison |
| W4 | **PRD-08**: Grafana dashboards, PrometheusRules, Alertmanager routing |

### Phase 3: Governance & Polish (Week 5)

**Goal:** Governance demos, compliance workflows, shadow IT, end-to-end validation.

| Week | Activity |
|------|----------|
| W5 | **PRD-09**: Multi-tenant RBAC, posture policies, ACS scanning, Jira integration |
| W5 | **PRD-10**: Shadow IT API verification |
| W5 | Cross-PRD integration testing (ensure logs from PRD-01 appear in PRD-07 dashboards, etc.) |

### Phase 4: Rehearsal & Demo (Week 6)

**Goal:** Customer-ready demonstration.

| Week | Activity |
|------|----------|
| W6 | Full dry-run of all 10 demonstration flows with team |
| W6 | Fix any gaps, prepare demo scripts and talking points |
| W6 | Customer demonstration |


---


## AI-ID Traceability

Every acceptance criterion in the 10 PRDs traces back to one or more AI-IDs from the customer's original RFI. The complete mapping is maintained in [PoC_Consolidated.md](../../PoC_Consolidated.md) (Quick Reference table).

**Coverage:** 72 out of 72 original requirements are addressed (69 unique + 3 duplicates mapped to their primary).
