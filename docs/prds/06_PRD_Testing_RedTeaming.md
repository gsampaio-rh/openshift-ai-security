# PRD-06: Testing, Evaluation & Red Teaming

**Customer:** Acme Corp | **PoC Area:** 6 of 10 | **Version:** 1.0

**AI-IDs Covered:** AI-036, AI-051, AI-052, AI-053, AI-054, AI-055, AI-056, AI-057, AI-058, AI-059, AI-060, AI-061, AI-096/AI-121, AI-118, AI-119


---


## 1. Objective

Demonstrate that OpenShift AI provides a comprehensive testing and red-teaming capability: adversarial attacks are executed against live models using Garak, guardrail effectiveness is measured with A/B testing (with and without shields), custom attack scenarios are versioned and reusable, model evaluations cover multiple criteria (accuracy, robustness, sentiment, safety), tests run on schedule with regression tracking, and all testing occurs in isolated environments with synthetic data so production is never impacted. The customer must see a Garak scan produce a vulnerability report, a custom organization-specific attack probe execute, guardrails reduce attack success rate, and test isolation verified.


---


## 2. Scope

| AI-ID | Customer Question |
|-------|-------------------|
| AI-051 | Suporta testes adversariais em endpoints e apps LLM? |
| AI-052 | Usa templates por categoria e metricas padronizadas de seguranca? |
| AI-053 | Usa datasets reais para ajustar testes ao caso de uso? |
| AI-054 | Compara resultados com/sem guardrails ativos para mensurar eficacia? |
| AI-055 | Suporta agendamento recorrente e geracao de relatorios auditaveis? |
| AI-056 | Oferece multiplos criterios (pass/fail, regex, LLM-as-a-judge, etc.)? |
| AI-057 | Permite criacao e reutilizacao de categorias de pentest customizadas? |
| AI-058 | Executa avaliacoes paralelas entre endpoints e modelos diferentes? |
| AI-059 | Permite multiplos tipos de avaliacao (correcao, robustez, sentimento)? |
| AI-060 | Cria dataset das requisicoes observadas para reuso em testes? |
| AI-061 | Mantem versionamento e trilha auditavel das avaliacoes? |
| AI-096/AI-121 | Suporta execucao segura de testes (isolamento, dados sinteticos)? |
| AI-118 | Criar e versionar cenarios de ataque customizados por app/model? |
| AI-119 | Agendar simulacoes continuas e testes regressivos apos mudancas? |
| AI-036 | Avaliadores automatizados e execucao on-demand? |


---


## 3. Components Required

| Component | Version / Source | Role |
|-----------|-----------------|------|
| Garak | TrustyAI Llama Stack provider | LLM vulnerability scanning and red-teaming |
| LM-Eval Harness | TrustyAI integration | Standardized model evaluation |
| InstructLab | CLI / container image | Synthetic data generation (pt-BR) |
| Kubeflow Pipelines (KFP) | OpenShift AI built-in | Scheduled execution, pipeline orchestration |
| Tekton Triggers | OpenShift Pipelines | Event-driven test execution |
| Model Registry | OpenShift AI built-in | Stores evaluation results per model version |


---


## 4. Infrastructure Prerequisites

- PRD-01 completed (guardrails operational for A/B testing)
- PRD-04 completed (Model Registry available for result storage)
- Namespace `ai-redteam` created with restrictive NetworkPolicy
- Staging model deployed separately from production (own vLLM instance, own GPU allocation)
- KFP configured with a recurring run capability
- InstructLab container image available


---


## 5. Dependencies on Other PRDs

| PRD | Dependency |
|-----|-----------|
| PRD-01 | Guardrails must be active and configurable for A/B testing |
| PRD-04 | Model Registry must be available to store evaluation results |


---


## 6. Deliverables

### 6.1 Garak Deployment

- TrustyAI Garak provider registered as a Llama Stack evaluation provider
- Garak configured to target staging model endpoint (not production)
- Pre-built benchmarks registered:
  - `trustyai_garak::quick` -- 5-minute fast scan (for development iteration)
  - `trustyai_garak::standard` -- Standard coverage (for pre-production validation)
  - `trustyai_garak::owasp_llm_top10` -- Full OWASP LLM Top 10 coverage

### 6.2 Custom Attack Probe

A custom Garak probe class simulating banking-specific attack scenarios:
- Legal document injection (hidden instructions in contract text)
- Financial transaction manipulation prompts
- Customer data exfiltration attempts in Portuguese
- Stored as a Python module in the Git repository, versioned with tags

### 6.3 LM-Eval Tasks

Configure LM-Eval Harness with evaluation tasks:
- Accuracy (standard benchmarks)
- Robustness (adversarial input perturbations)
- Sentiment analysis
- Safety/toxicity scoring
- Results stored in Model Registry as metadata per model version

### 6.4 InstructLab Synthetic Data

- Generate 500+ synthetic banking prompts in pt-BR for red-teaming
- Categories: standard questions, injection attempts, PII probes, jailbreak attempts
- No real customer data used -- all synthetic
- Stored in S3 for reuse across test runs

### 6.5 A/B Comparison Pipeline (KFP)

A Kubeflow Pipeline that:
1. Runs Garak scan against model **without** guardrails (baseline)
2. Runs same Garak scan against model **with** guardrails active
3. Compares results and produces a risk reduction report
4. Stores comparison in Model Registry

### 6.6 Scheduled Execution Pipeline (KFP)

- Recurring KFP pipeline running nightly at 2:00 AM
- Executes `trustyai_garak::standard` benchmark
- Compares results against previous run (regression detection)
- Alerts if vulnerability score increases by more than 5%

### 6.7 Event-Driven Execution (Tekton Triggers)

- Tekton trigger fires Garak scan when:
  - Model version is updated in Model Registry
  - Guardrail configuration changes
  - System prompt template is modified

### 6.8 Test Isolation (ai-redteam namespace)

- NetworkPolicy: `ai-redteam` can only reach the staging model endpoint (port 8000), never production
- ResourceQuota: CPU/memory limits prevent test workloads from starving production
- Separate vLLM instance for testing with independent GPU allocation
- Report storage: PVCs in `ai-redteam` with RBAC restricting access to security team

### 6.9 Report Artifacts

Each Garak run produces:
- `scan.report.jsonl` -- all attempts and results
- `scan.hitlog.jsonl` -- only successful attacks (sensitive, RBAC-restricted)
- `scan.report.html` -- human-readable summary
- `scan.log` -- execution log
- Reports accessible via Llama Stack Files API


---


## 7. Demonstration Flow

1. **Quick benchmark.** Run `trustyai_garak::quick` against the staging model. Show the scan executing probes. Show the HTML report with pass/fail results per attack category.

2. **Custom probe.** Run the custom `LegalDocumentInjection` probe. Show it testing banking-specific attack scenarios in Portuguese. Show the results in the report.

3. **Side-by-side model comparison.** Run the same benchmark against `llama-3-acme` and `granite-finance`. Show the comparison report with scores per model.

4. **A/B guardrails test.** Run the A/B comparison pipeline. Show results without guardrails (high risk scores) and with guardrails (low risk scores). Highlight the risk reduction percentage per attack type.

5. **Multiple evaluation criteria.** Show LM-Eval running accuracy, robustness, and sentiment tasks against the model. Show each criterion produces an independent score stored in Model Registry.

6. **Scheduled pipeline.** Show the KFP recurring run configuration (nightly at 2:00 AM). Show a previous run's results. Show the regression comparison between two runs.

7. **Event-driven trigger.** Update a guardrail config. Show the Tekton trigger firing a Garak regression test automatically.

8. **Test isolation.** From the `ai-redteam` namespace, attempt to curl the production model endpoint. Show the connection refused by NetworkPolicy. Show the staging model is reachable.

9. **Synthetic data.** Show the InstructLab-generated synthetic prompts in pt-BR. Demonstrate that no real customer data is used in any test.

10. **Evaluation governance.** Open the Model Registry. Show evaluation results stored per model version with full version history. Show that a previous evaluation can be identified by its benchmark ID, parameters, and timestamp for reproducibility.

11. **Report security.** Show that `scan.hitlog.jsonl` (contains successful attack payloads) is only accessible to users with `security-admin` role, not general auditors.


---


## 8. Acceptance Criteria

- [ ] **AC-6.1** Run `trustyai_garak::quick` benchmark against deployed model -- report generated with pass/fail results per probe (AI-051)
- [ ] **AC-6.2** Run same benchmark against two different models -- side-by-side comparison report shows scores per model (AI-058)
- [ ] **AC-6.3** Create a custom organization-specific probe (e.g., legal document injection) -- run it and see results in report (AI-057, AI-118)
- [ ] **AC-6.4** Run Garak scan with and without guardrails -- comparison shows risk reduction percentage per attack type (AI-054)
- [ ] **AC-6.5** Schedule a nightly red-team pipeline -- verify it executes automatically and generates report (AI-055, AI-119)
- [ ] **AC-6.6** Update guardrail config -- Tekton trigger fires regression test automatically (AI-119)
- [ ] **AC-6.7** Verify test runs in isolated `ai-redteam` namespace with NetworkPolicy blocking access to production (AI-096/AI-121)
- [ ] **AC-6.8** Synthetic data generated by InstructLab in pt-BR is used for testing -- no real customer data present (AI-096/AI-121)
- [ ] **AC-6.9** LM-Eval evaluates model on accuracy, robustness, and sentiment tasks -- scores stored in Model Registry (AI-059)
- [ ] **AC-6.10** Evaluation results are versioned -- previous evaluation can be reproduced with same config and dataset (AI-061)
- [ ] **AC-6.11** Garak report files (hitlog, scan report, HTML) are accessible via Llama Stack Files API with RBAC-restricted access (AI-118)
- [ ] **AC-6.12** Multiple evaluation criteria used in one benchmark: pass/fail, regex, LLM-as-a-judge -- each produces independent score (AI-056)


---


## 9. Risks & Mitigations

| Risk | Impact | Mitigation |
|------|--------|------------|
| Full OWASP benchmark takes ~10 hours | Cannot run during live demo | Run in advance and show pre-computed results; live demo uses `quick` benchmark (5 min) |
| InstructLab synthetic data quality may not perfectly simulate real banking prompts | Less realistic test scenarios | Supplement with manually crafted domain-specific prompts in the custom probe |
| Garak probe results may vary between runs (LLM non-determinism) | Inconsistent regression tracking | Use temperature=0 for test runs; aggregate scores over multiple runs |
| KFP recurring runs require stable cluster availability | Missed scheduled runs | Configure retry policy on pipeline; alert on missed executions |


---


## 10. Open Questions

1. Does the customer have specific attack scenarios they want included in the custom probe (beyond generic financial-sector attacks)?
2. What is the acceptable vulnerability score threshold for production promotion (e.g., max 5% attack success rate)?
3. Should the nightly scan results be forwarded to the customer's SIEM, or is Model Registry storage sufficient?
4. Does the customer need datasets from production traffic (AI-060) for the PoC, or is synthetic data acceptable?
5. How many concurrent GPU-hours are available for testing workloads?
