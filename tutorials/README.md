# AI Security PoC - Tutorials

Hands-on tutorials for demonstrating AI security capabilities on OpenShift AI.
Each tutorial maps directly to a PRD and its acceptance criteria.

## Structure

Each PRD has its own folder with:

- `scripts/` — Infrastructure deployment scripts (run these first)
- `notebooks/` — Jupyter notebooks for demonstrating and verifying acceptance criteria

## Prerequisites

- OpenShift cluster (4.16+) with OpenShift AI (2.19+)
- `oc` CLI installed and logged in with cluster-admin privileges
- GPU node(s) available for model serving
- S3-compatible storage (MinIO) for model artifacts
- TrustyAI Operator installed from OperatorHub

## Tutorials

| PRD | Title | Folder | ACs |
|-----|-------|--------|-----|
| 01 | Runtime AI Safety (Guardrails & Shields) | [prd-01-runtime-ai-safety](prd-01-runtime-ai-safety/) | 11 |
| 02 | Agent & Tool Security (Llama Stack) | [prd-02-agent-tool-security](prd-02-agent-tool-security/) | 10 |

## Getting Started

1. Navigate to the PRD folder you want to work on
2. Edit `scripts/config.sh` with your cluster-specific values
3. Run the deployment scripts in order (`00-`, `01-`, `02-`)
4. Run `99-verify.sh` to confirm infrastructure is ready
5. Open the notebooks in an OpenShift AI workbench or local Jupyter
