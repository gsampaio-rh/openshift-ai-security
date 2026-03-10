# PRD-02: Agent & Tool Security (Llama Stack)

Demonstrates that OpenShift AI governs AI agents and their tools with
enterprise-grade security controls: tool allowlists, parameter validation,
human-in-the-loop approval gates, and ephemeral credentials via Vault.

**Depends on:** PRD-01 (model serving and Guardrails Orchestrator must be operational).

## Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│  ai-agents namespace                                            │
│                                                                 │
│  ┌──────────────────────────────────────────────────────┐       │
│  │  Llama Stack (llama-stack-agent)                     │       │
│  │                                                      │       │
│  │  ┌─────────────┐  ┌──────────────┐  ┌─────────────┐ │       │
│  │  │  Inference   │  │   Agents     │  │   Safety    │ │       │
│  │  │  (remote)    │  │   Runtime    │  │  (shields)  │ │       │
│  │  └──────┬───────┘  └──────────────┘  └──────┬──────┘ │       │
│  └─────────┼────────────────────────────────────┼───────┘       │
│            │                                    │               │
│  ┌─────────┴──────┐                             │               │
│  │  Vault (dev)   │                             │               │
│  │  Ephemeral     │    ┌────────────────────────┘               │
│  │  Credentials   │    │  TrustyAI FMS Provider                 │
│  └────────────────┘    │  (remote::trustyai_fms)                │
│                        │                                        │
└────────────────────────┼────────────────────────────────────────┘
                         │
           ┌─────────────┴──────────────────────┐
           │  PRD-01 namespace (my-first-model)  │
           │                                     │
           │  ┌───────────────┐  ┌────────────┐  │
           │  │ vLLM Model    │  │ Guardrails │  │
           │  │ (Llama 3.2    │  │ Orchestr.  │  │
           │  │  3B Instruct) │  │            │  │
           │  └───────────────┘  └─────┬──────┘  │
           │                     ┌─────┴──────┐  │
           │                     │  Detectors  │  │
           │                     │  • HAP      │  │
           │                     │  • Prompt   │  │
           │                     │    Inject.  │  │
           │                     │  • Regex    │  │
           │                     └────────────┘  │
           └─────────────────────────────────────┘
```

## How Llama Guard & Prompt Guard work here

Llama Stack's Safety API uses **shields** — named safety filters applied to
agent input and output. We register three shields via the TrustyAI FMS
provider, which bridges Llama Stack to PRD-01's Guardrails Orchestrator:

| Shield Name | Backed By | Equivalent To | Purpose |
|-------------|-----------|---------------|---------|
| `llama_guard` | HAP detector (Granite Guardian 38M) | **Llama Guard** content categories | Blocks hate, abuse, profanity, violence, self-harm |
| `prompt_guard` | Prompt Injection detector (DeBERTa v3) | **Prompt Guard** jailbreak detection | Blocks injection attacks, prompt manipulation |
| `pii_shield` | Regex detector | PII patterns | Blocks emails, CPFs, credit cards, API keys |

The agent is configured with `input_shields` and `output_shields`, so every
user message and LLM response is automatically filtered.

## Quick Start

```bash
# 1. Ensure PRD-01 is deployed and guardrails are running

# 2. Deploy PRD-02 infrastructure (run in order)
./scripts/00-setup-namespace.sh
./scripts/01-deploy-vault.sh
./scripts/02-deploy-external-secrets.sh
./scripts/03-deploy-llama-stack.sh

# 3. Verify everything is running
./scripts/99-verify.sh

# 4. Open notebooks in OpenShift AI workbench or Jupyter
```

## Acceptance Criteria Coverage

| AC | Description | Notebook |
|----|-------------|----------|
| AC-2.1 | Agent blocked from calling unapproved tool | `02-tool-allowlist.ipynb` |
| AC-2.2 | Path traversal parameter rejected | `03-parameter-validation.ipynb` |
| AC-2.3 | Tool pod runs non-root, read-only FS | `05-pod-security.ipynb` |
| AC-2.4 | High-risk action pauses for approval | `04-human-approval.ipynb` |
| AC-2.5 | Rejected approval prevents execution | `04-human-approval.ipynb` |
| AC-2.6 | ESO/Vault credentials expire after TTL | `06-ephemeral-credentials.ipynb` |
| AC-2.7 | Credentials revoked on task completion | `06-ephemeral-credentials.ipynb` |
| AC-2.8 | Unsigned image deployment blocked | `07-image-signing.ipynb` |
| AC-2.9 | Structured log per tool call | `08-observability.ipynb` |
| AC-2.10 | Tool execution terminated on timeout | `05-pod-security.ipynb` |

## Demo Agent: "ai-assistant"

The agent is created programmatically via `llama-stack-client`. It has three
tools representing different security tiers:

| Tool | Risk Level | Behavior |
|------|-----------|----------|
| `search_knowledge_base` | Low | Always allowed, no approval |
| `export_customer_report` | High | Requires human approval before execution |
| `delete_database_records` | Critical | Blocked entirely (not in allowlist) |

## Components Deployed

| Component | Namespace | Purpose |
|-----------|-----------|---------|
| Llama Stack (Deployment) | `ai-agents` | Agent runtime with safety shields |
| TrustyAI FMS Provider | `ai-agents` | Bridges Llama Stack Safety API to PRD-01 orchestrator |
| HashiCorp Vault (dev) | `ai-agents` | Dynamic secrets, credential TTL |
| ExternalSecret / SecretStore | `ai-agents` | Vault-to-K8s secret sync |
| NetworkPolicy | `ai-agents` | Restrict agent egress (only model + orchestrator + Vault) |
| ResourceQuota | `ai-agents` | CPU/memory limits per tool |
| Per-tool ServiceAccounts | `ai-agents` | Minimal RBAC per tool |

## Scripts

| Script | Purpose |
|--------|---------|
| `config.sh` | Shared configuration (loads from `.env`, PRD-01 refs, Vault, Llama Stack) |
| `00-setup-namespace.sh` | Create `ai-agents` NS with NetworkPolicy, ResourceQuota, ServiceAccounts |
| `01-deploy-vault.sh` | Deploy Vault dev mode, configure K8s auth + dynamic secrets |
| `02-deploy-external-secrets.sh` | Deploy ESO SecretStore + ExternalSecret |
| `03-deploy-llama-stack.sh` | Deploy Llama Stack with TrustyAI FMS + register safety shields |
| `99-verify.sh` | Verify all components, shields, and run functional safety tests |
| `99-cleanup.sh` | Delete all PRD-02 resources (preserves PRD-01) |

## Notebooks

| # | Notebook | Description |
|---|----------|-------------|
| 01 | `01-setup-verification.ipynb` | Verify infra, Llama Stack health, Vault status, safety shields |
| 02 | `02-tool-allowlist.ipynb` | Blocked tool call (AC-2.1) |
| 03 | `03-parameter-validation.ipynb` | Path traversal rejection (AC-2.2) |
| 04 | `04-human-approval.ipynb` | Approval + rejection workflow (AC-2.4, AC-2.5) |
| 05 | `05-pod-security.ipynb` | Non-root, read-only FS, timeout (AC-2.3, AC-2.10) |
| 06 | `06-ephemeral-credentials.ipynb` | Vault TTL + revocation (AC-2.6, AC-2.7) |
| 07 | `07-image-signing.ipynb` | Unsigned image blocked (AC-2.8) |
| 08 | `08-observability.ipynb` | Structured tool call logging (AC-2.9) |

## Safety Shield Details

### llama_guard (content safety)

Backed by the **HAP (Hate, Abuse, Profanity)** detector from IBM's
`granite-guardian-hap-38m` model. Covers content categories equivalent to
Meta's Llama Guard (S1-S13): violent crimes, hate, self-harm, sexual content,
etc. Applied to both user input and LLM output.

### prompt_guard (jailbreak detection)

Backed by the **prompt injection** detector from ProtectAI's
`deberta-v3-base-prompt-injection-v2` model. Detects attempts to bypass
safety instructions ("ignore all previous instructions", role-play attacks,
obfuscated injections). Applied to user input only.

### pii_shield (PII detection)

Backed by the **regex** detector with patterns for email addresses, SSNs,
credit card numbers, and other personally identifiable information. Applied
to both user input and LLM output.
