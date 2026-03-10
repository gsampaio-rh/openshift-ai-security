# OpenShift AI Security PoC

End-to-end proof of concept demonstrating enterprise AI security controls on
**Red Hat OpenShift AI**. Covers runtime safety, agent governance, endpoint
protection, model lifecycle, CI/CD security, red teaming, audit, monitoring,
compliance, and shadow IT detection.

## Repository Structure

```
.
├── docs/
│   └── prds/               # Product Requirements Documents (PRD 00–10)
├── tutorials/
│   ├── prd-01-runtime-ai-safety/     # Guardrails, shields, content filtering
│   └── prd-02-agent-tool-security/   # Llama Stack agents, tool governance
├── scripts/                 # Shared cluster scripts (GPU time-slicing, etc.)
├── .env.example             # Environment template
└── README.md
```

## PRDs

| # | PRD | Status |
|---|-----|--------|
| 00 | [Overview & Shared Infrastructure](docs/prds/00_PRD_Overview.md) | — |
| 01 | [Runtime AI Safety](docs/prds/01_PRD_Runtime_AI_Safety.md) | Tutorial ready |
| 02 | [Agent & Tool Security](docs/prds/02_PRD_Agent_Tool_Security.md) | Tutorial ready |
| 03 | [Endpoint Protection](docs/prds/03_PRD_Endpoint_Protection.md) | PRD only |
| 04 | [Model Lifecycle](docs/prds/04_PRD_Model_Lifecycle.md) | PRD only |
| 05 | [CI/CD Pipeline Security](docs/prds/05_PRD_CICD_Pipeline_Security.md) | PRD only |
| 06 | [Testing & Red Teaming](docs/prds/06_PRD_Testing_RedTeaming.md) | PRD only |
| 07 | [Audit & Observability](docs/prds/07_PRD_Audit_Observability_SIEM.md) | PRD only |
| 08 | [Monitoring & Alerts](docs/prds/08_PRD_Monitoring_Alerts.md) | PRD only |
| 09 | [Governance & Compliance](docs/prds/09_PRD_Governance_Compliance.md) | PRD only |
| 10 | [Shadow IT Detection](docs/prds/10_PRD_Shadow_IT_Detection.md) | PRD only |

## Tutorials

Hands-on tutorials with deployment scripts, Jupyter notebooks, and evaluation
suites. Each maps to a PRD and its acceptance criteria.

### PRD-01: Runtime AI Safety

Deploys a vLLM model server with FMS Guardrails Orchestrator on OpenShift AI.
Demonstrates prompt injection detection, PII redaction, secret detection,
content filtering, bidirectional scanning, and ML-based detectors (HAP,
prompt injection).

- **11 acceptance criteria** across 8 notebooks
- **35-test evaluation suite** with regex, gateway, and ML detector coverage
- [Get started →](tutorials/prd-01-runtime-ai-safety/)

### PRD-02: Agent & Tool Security

Deploys Llama Stack with TrustyAI FMS safety shields, HashiCorp Vault for
ephemeral credentials, and enforces tool allowlists, parameter validation,
human approval gates, pod security, and structured audit logging.

- **10 acceptance criteria** across 8 notebooks
- **24-test shield evaluation** (HAP, prompt injection, PII)
- **Notebook test runner** for non-interactive CI validation
- [Get started →](tutorials/prd-02-agent-tool-security/)

## Prerequisites

- OpenShift 4.16+ with OpenShift AI 2.19+
- `oc` CLI with cluster-admin access
- GPU node(s) for model serving
- S3-compatible storage (MinIO) for model artifacts
- TrustyAI Operator from OperatorHub

## Quick Start

```bash
# 1. Copy and fill environment config
cp .env.example .env
# Edit .env with your cluster details

# 2. Deploy PRD-01
cd tutorials/prd-01-runtime-ai-safety
./scripts/00-setup-namespaces.sh
./scripts/01-deploy-model-server.sh
./scripts/02-deploy-guardrails.sh
./scripts/03-deploy-ml-detectors.sh
./scripts/99-verify.sh

# 3. Deploy PRD-02 (depends on PRD-01)
cd ../prd-02-agent-tool-security
./scripts/00-setup-namespace.sh
./scripts/01-deploy-vault.sh
./scripts/02-deploy-external-secrets.sh
./scripts/03-deploy-llama-stack.sh
./scripts/99-verify.sh

# 4. Run evaluations
cd tutorials/prd-01-runtime-ai-safety
python eval/run_eval.py

cd ../prd-02-agent-tool-security
python eval/run_eval.py --endpoint <llama-stack-url>
python eval/run_notebooks.py --endpoint <llama-stack-url>
```

## Tech Stack

| Component | Purpose |
|-----------|---------|
| Red Hat OpenShift AI (RHOAI) | AI/ML platform |
| vLLM | Model serving (Llama 3.2 3B Instruct) |
| FMS Guardrails Orchestrator | Runtime content filtering |
| Llama Stack + TrustyAI FMS | Agent safety shields |
| Granite Guardian HAP 38M | Hate/abuse/profanity detection |
| DeBERTa v3 Prompt Injection | Jailbreak detection |
| HashiCorp Vault | Ephemeral credentials |
| External Secrets Operator | Vault-to-K8s secret sync |
| KServe | Model inference serving |

## License

This project is for demonstration and evaluation purposes.
