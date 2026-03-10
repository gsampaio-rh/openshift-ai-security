# PRD-01: Runtime AI Safety (Guardrails & Shields)

Demonstrates that OpenShift AI intercepts all LLM traffic in real-time — without
application code changes — and enforces configurable security policies on both
input (prompts) and output (responses).

## Architecture

The deployment uses **FMS-Guardrails Orchestrator** (via TrustyAI Operator) as a
transparent security layer between applications and the LLM. Detection is split
into two tiers:

- **Regex** (built-in sidecar) — fast pattern matching for PII, secrets, and
  known injection phrases. Runs inside the orchestrator pod.
- **ML** (external InferenceServices) — model-driven classification for
  hate/abuse/profanity (HAP) and prompt injection. Runs on dedicated pods,
  served by the HuggingFace detector runtime via KServe.

```
┌─────────────────────────────────────────────────────────────────────────────────┐
│  OpenShift Cluster — namespace: my-first-model                                │
│                                                                               │
│  ┌──────────────────────────────────────────────────────────────────────────┐  │
│  │  Guardrails Orchestrator Pod (3 containers)                             │  │
│  │                                                                         │  │
│  │  ┌────────────────────────┐    ┌──────────────────────────────────┐     │  │
│  │  │  Gateway               │    │  Orchestrator                    │     │  │
│  │  │  (port 8090)           │───>│  (port 8032)                    │     │  │
│  │  │                        │    │                                  │     │  │
│  │  │  Regex routes:         │    │  Detection API:                 │     │  │
│  │  │  /safety/*             │    │  /api/v2/chat/completions-      │     │  │
│  │  │  /pii/*                │    │   detection                     │     │  │
│  │  │  /injection/*          │    │                                  │     │  │
│  │  │  /secrets/*            │    │        │                        │     │  │
│  │  │                        │    │        │ scan input/output      │     │  │
│  │  │  ML routes:            │    │        ▼                        │     │  │
│  │  │  /ml-safety/*          │    │  ┌──────────────────────────┐   │     │  │
│  │  │  /ml-injection/*       │    │  │  Regex Detector          │   │     │  │
│  │  │                        │    │  │  (port 8080)             │   │     │  │
│  │  │  Combined:             │    │  │  • CPF / CNPJ            │   │     │  │
│  │  │  /full-safety/*        │    │  │  • Email / Credit Card   │   │     │  │
│  │  │  /passthrough/*        │    │  │  • Injection phrases     │   │     │  │
│  │  │                        │    │  │  • API keys (sk-, ghp_)  │   │     │  │
│  │  │  OpenAI-compatible     │    │  └──────────────────────────┘   │     │  │
│  │  └────────────────────────┘    │        │                        │     │  │
│  │                                │        │ if allowed             │     │  │
│  │                                │        ▼                        │     │  │
│  │                                │  Forward to LLM ───────────────┼─────┼──┤
│  │                                └──────────────────────────────────┘     │  │
│  └──────────────────────────────────────────────────────────────────────────┘  │
│                                         │                                     │
│         ┌───────────────────────────────┼───────────────────────────┐          │
│         │  ML Detectors (external)      │                          │          │
│         │                               ▼                          │          │
│         │  ┌────────────────────┐  ┌────────────────────────────┐  │          │
│         │  │  HAP Detector      │  │  Prompt Injection Detector │  │          │
│         │  │  (InferenceService)│  │  (InferenceService)        │  │          │
│         │  │                    │  │                             │  │          │
│         │  │  Granite Guardian  │  │  DeBERTa v3                │  │          │
│         │  │  HAP 38M (CPU)    │  │  Prompt Injection v2 (CPU) │  │          │
│         │  │  port 8000         │  │  port 8000                 │  │          │
│         │  └────────┬───────────┘  └──────────────┬─────────────┘  │          │
│         │           │     Model files              │               │          │
│         │           └──────────┬────────────────────┘               │          │
│         │                     ▼                                     │          │
│         │  ┌─────────────────────────────────────────────────────┐  │          │
│         │  │  MinIO Detector Model Storage                      │  │          │
│         │  │  (Deployment + PVC)                                │  │          │
│         │  │  Downloads models from HuggingFace on first boot   │  │          │
│         │  └─────────────────────────────────────────────────────┘  │          │
│         └──────────────────────────────────────────────────────────┘          │
│                                                                               │
│  ┌──────────────────────────────────────────────────────────────────────────┐  │
│  │  LLM (vLLM InferenceService)                                           │  │
│  │  Model: llama-32-3b-instruct                                           │  │
│  │  OpenAI-compatible API on port 8080                                     │  │
│  └──────────────────────────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────────────────────────┘
```

### Two ways to use Guardrails

| API | Endpoint | Who controls detectors? | Use case |
|-----|----------|------------------------|----------|
| **Detection API** (Orchestrator) | `POST /api/v2/chat/completions-detection` | The **caller** — detectors and params are in the request body | Fine-grained control, experimentation |
| **Gateway** | `POST /{route}/v1/chat/completions` | **Platform team** — detectors are pre-configured per route in `gateway-config.yaml` | Drop-in replacement for OpenAI — zero app code changes |

### How the orchestrator discovers detectors

The orchestrator learns about external ML detectors through the
`orchestrator-config` ConfigMap. Each detector is a named entry with a
Kubernetes Service hostname and port:

```yaml
detectors:
  regex:                          # built-in sidecar (localhost)
    service:
      hostname: "127.0.0.1"
      port: 8080
  hap:                            # external InferenceService
    service:
      hostname: hap-detector-predictor        # ← KServe auto-creates this Service
      port: 8000
  prompt_injection:               # external InferenceService
    service:
      hostname: prompt-injection-detector-predictor
      port: 8000
```

When you deploy an InferenceService (e.g. `hap-detector`), KServe automatically
creates a headless Kubernetes Service named `hap-detector-predictor`. The
orchestrator config references that DNS name. On startup, the orchestrator
resolves each hostname and checks health — the `/info` endpoint reports each
detector as `HEALTHY` or `UNHEALTHY`.

The gateway config then maps **route names** to **detector names**:

```
Gateway route (/ml-safety)
  → references detector names (hap, prompt_injection)
    → orchestrator-config maps names → Kubernetes Service hostnames
      → Kubernetes DNS resolves → detector pods
```

### Request flow

```
                    ┌──────────┐
                    │  Client  │
                    └────┬─────┘
                         │
              ┌──────────┴──────────┐
              ▼                     ▼
     Gateway Route            Detection API
   (OpenAI-compatible)      (explicit detectors)
              │                     │
              └──────────┬──────────┘
                         ▼
                  ┌─────────────┐
                  │ Orchestrator│
                  └──────┬──────┘
                         │
              ┌──────────┼──────────┐
              ▼          ▼          ▼
        ┌─────────┐ ┌────────┐ ┌────────────┐
        │  Regex  │ │  HAP   │ │  Prompt    │
        │Detector │ │Detector│ │  Injection │
        │(sidecar)│ │  (ML)  │ │   (ML)     │
        └────┬────┘ └───┬────┘ └─────┬──────┘
             └───────────┼───────────┘
                         │
                  ┌──────┴──────┐
                  ▼             ▼
              BLOCKED        ALLOWED
           (return warning)    │
                               ▼
                          ┌─────────┐
                          │   LLM   │
                          │ (vLLM)  │
                          └────┬────┘
                               │
                          scan output
                          (optional)
                               │
                               ▼
                        Return response
                         to client
```

## Quick Start

```bash
# 1. Copy .env.example to .env and fill in your cluster values
cp .env.example .env
vi .env

# 2. Verify prerequisites (cluster login, model, CRDs)
./scripts/00-setup-namespaces.sh

# 3. Ensure model is deployed
./scripts/01-deploy-model-server.sh

# 4. Deploy Guardrails Orchestrator (regex detectors + gateway)
./scripts/02-deploy-guardrails.sh

# 5. Deploy ML detectors (HAP + Prompt Injection)
./scripts/03-deploy-ml-detectors.sh

# 6. Verify everything is running
./scripts/99-verify.sh

# 7. Open notebooks in order
```

## Acceptance Criteria Coverage

| AC | Description | Notebook |
|----|-------------|----------|
| AC-1.1 | Prompt injection blocked | `02-prompt-injection.ipynb` |
| AC-1.2 | PII (CPF) redacted | `03-pii-redaction.ipynb` |
| AC-1.3 | API key blocked + alert | `04-secret-detection.ipynb` |
| AC-1.4 | Transparent gateway (no code changes) | `02-prompt-injection.ipynb` |
| AC-1.5 | Multiple actions (block + redact) | `06-bidirectional-and-actions.ipynb` |
| AC-1.6 | Bidirectional filtering | `06-bidirectional-and-actions.ipynb` |
| AC-1.7 | Forbidden topics blocked | `05-content-filtering.ipynb` |
| AC-1.8 | Privacy logging (hash, not raw) | `07-privacy-logging.ipynb` |
| AC-1.9 | Toxicity blocked | `05-content-filtering.ipynb` |
| AC-1.10 | RAGAS faithfulness score | `08-content-quality.ipynb` |
| AC-1.11 | Complete audit log entry | `07-privacy-logging.ipynb` |

## Components Deployed

All components live in a single namespace (`my-first-model` by default).

| Component | Resource Type | Purpose |
|-----------|--------------|---------|
| Llama 3.2 3B Instruct | InferenceService (vLLM) | LLM inference via OpenAI-compatible API |
| Guardrails Orchestrator | `guardrails-orchestrator` container | Core engine — runs detectors, decides block/allow |
| Guardrails Gateway | `guardrails-orchestrator-gateway` container | Named routes with pre-configured detector pipelines |
| Regex Detector | `guardrails-orchestrator-detectors` container | Pattern matching for PII, injection, secrets |
| HAP Detector | InferenceService (`hap-detector`) | Granite Guardian HAP 38M — hate/abuse/profanity (CPU) |
| Prompt Injection Detector | InferenceService (`prompt-injection-detector`) | DeBERTa v3 — prompt injection classification (CPU) |
| MinIO Model Storage | Deployment (`minio-detector-models`) | S3-compatible storage for ML detector model files |

### Gateway Routes

#### Regex-based (fast, pattern matching)

| Route | Path | Detectors |
|-------|------|-----------|
| `safety` | `/safety/v1/chat/completions` | Injection + PII + secrets (input), PII (output) |
| `pii` | `/pii/v1/chat/completions` | PII patterns on input and output |
| `injection` | `/injection/v1/chat/completions` | Injection patterns on input only |
| `secrets` | `/secrets/v1/chat/completions` | API key patterns on input only |
| `passthrough` | `/passthrough/v1/chat/completions` | None — baseline for comparison |

#### ML-based (accurate, model-driven)

| Route | Path | Detectors |
|-------|------|-----------|
| `ml-safety` | `/ml-safety/v1/chat/completions` | HAP (input + output) + Prompt Injection (input) |
| `ml-injection` | `/ml-injection/v1/chat/completions` | ML Prompt Injection only (input) |

#### Combined (regex + ML)

| Route | Path | Detectors |
|-------|------|-----------|
| `full-safety` | `/full-safety/v1/chat/completions` | All regex detectors + all ML detectors |

## Scripts

| Script | Purpose |
|--------|---------|
| `config.sh` | Shared configuration — sources `.env` from project root |
| `00-setup-namespaces.sh` | Verify prerequisites (cluster login, namespace, model, CRDs) |
| `01-deploy-model-server.sh` | Check that the LLM InferenceService exists |
| `02-deploy-guardrails.sh` | Deploy ConfigMaps + GuardrailsOrchestrator CR, discover routes |
| `03-deploy-ml-detectors.sh` | Deploy MinIO model storage + HAP and Prompt Injection detectors |
| `99-verify.sh` | Verify all components are healthy with functional tests |
| `99-cleanup.sh` | Remove all Guardrails components (keeps the model) |

## Notebooks

Run notebooks in order. Each notebook is self-contained and states which
acceptance criteria it verifies.

| # | Notebook | Description |
|---|----------|-------------|
| 01 | `01-setup-verification.ipynb` | Verify infrastructure, test connectivity |
| 02 | `02-prompt-injection.ipynb` | Prompt injection blocking (AC-1.1, AC-1.4) |
| 03 | `03-pii-redaction.ipynb` | PII/CPF redaction (AC-1.2) |
| 04 | `04-secret-detection.ipynb` | Secret/API key blocking (AC-1.3) |
| 05 | `05-content-filtering.ipynb` | Forbidden topics + toxicity (AC-1.7, AC-1.9) |
| 06 | `06-bidirectional-and-actions.ipynb` | Multiple actions + bidirectional (AC-1.5, AC-1.6) |
| 07 | `07-privacy-logging.ipynb` | Audit trail with hashes (AC-1.8, AC-1.11) |
| 08 | `08-content-quality.ipynb` | RAGAS faithfulness scoring (AC-1.10) |

## Future Enhancements

- **Llama Guard** — A safety classifier LLM (`AutoModelForCausalLM`) for
  general content safety. Requires a `vllm-detector-adapter` image that is not
  yet published as a pre-built container. Will be covered in a future PRD about
  AI agents with [Llama Stack](https://developers.redhat.com/articles/2025/05/28/implement-ai-safeguards-nodejs-and-llama-stack).
- **OpenTelemetry** — Traces and metrics via the OTLP exporter for
  observability of guardrails latency and detection rates.
