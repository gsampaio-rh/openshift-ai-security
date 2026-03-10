# PRD-10: Shadow IT Detection

**Customer:** Acme Corp | **PoC Area:** 10 of 10 | **Version:** 1.0

**AI-IDs Covered:** AI-004, AI-019, AI-020


---


## 1. Objective

Demonstrate that OpenShift AI provides a mechanism to identify whether an AI model or endpoint is sanctioned (approved) or unsanctioned (shadow IT). The customer must see a clear query that distinguishes between registered/approved models and unknown/unapproved ones, enabling governance teams to detect unauthorized AI deployments and take corrective action.


---


## 2. Scope

| AI-ID | Customer Question |
|-------|-------------------|
| AI-004 | Governa servicos de IA com politicas para prevenir shadow IT e uso nao autorizado? |
| AI-019 | Permite consultar base de recursos de IA para verificar status (ativo, descomissionado, aprovado, nao-autorizado)? |
| AI-020 | Integra com ferramentas de descoberta para identificar recursos de IA nao catalogados? |


---


## 3. Components Required

| Component | Version / Source | Role |
|-----------|-----------------|------|
| Model Registry | OpenShift AI built-in | Single source of truth for approved models |
| Model Registry REST API | Built-in | Programmatic status queries |
| ACS (Stackrox) | OperatorHub (optional) | Network and image policy enforcement |
| Prometheus | Built-in | Metrics on unknown endpoint activity |


---


## 4. Infrastructure Prerequisites

- PRD-04 completed (Model Registry populated with approved models)
- Model Registry API accessible
- At least 2 models registered (approved status)
- At least 1 "unapproved" model deployed outside the registry workflow (for detection demo)


---


## 5. Dependencies on Other PRDs

| PRD | Dependency |
|-----|-----------|
| PRD-04 | Model Registry must be operational with registered models and lifecycle states |


---


## 6. Deliverables

### 6.1 Model Registry Status Schema

Define lifecycle states in Model Registry:

| State | Meaning | Who Sets It |
|-------|---------|-------------|
| `active` | Model is approved and serving in production | ML Ops (via promotion workflow) |
| `staging` | Model is under validation, not yet approved for production | ML Engineer |
| `development` | Model is in development, not exposed | Data Scientist |
| `archived` | Model was previously approved but is now retired | ML Ops |
| `unauthorized` | Model was detected but is not in the registry | Governance team |

### 6.2 Status Query Script

A Python/shell script that queries the Model Registry API to check a model's sanction status:

- Input: model name or endpoint URL
- Output: one of `active`, `staging`, `development`, `archived`, `not_found`
- `not_found` indicates an unsanctioned model (not in registry = potential shadow IT)

Query flow:
1. Receive model name or endpoint identifier
2. Call Model Registry API: `GET /api/model_registry/v1alpha3/registered_models?name={model_name}`
3. If found: return lifecycle state
4. If not found: return `not_found` (flag as shadow IT)

### 6.3 Unsanctioned Endpoint Test Scenario

Deploy a model endpoint outside the normal governance flow:
- Deploy a vLLM instance directly in a developer namespace (`ai-dev`) without registering in Model Registry
- This simulates shadow IT -- a model serving traffic without governance oversight

### 6.4 Discovery Integration Pattern

Document a reference architecture for integrating with network discovery tools:
- ACS network policies can detect pods serving on inference ports (8080, 8000) that are not listed in Model Registry
- Prometheus metrics can identify active model-serving pods by scraping vLLM metrics from unlabeled endpoints
- Script that cross-references running InferenceServices with Model Registry entries, flagging unregistered ones

### 6.5 Alerting for Shadow IT

- PrometheusRule: alert when a pod matching vLLM/KServe patterns is detected in a namespace not in the approved list
- ACS deployment policy: alert when a container image matching model-serving patterns (e.g., `vllm-openai`, `kserve`) is deployed without the `model-registry-id` label

### 6.6 Remediation Workflow

When an unsanctioned model is detected:
1. Alert generated with pod/deployment details
2. Jira ticket created (via PRD-09 GRC integration)
3. Options:
   - Register the model in Model Registry (bring into governance)
   - Scale deployment to 0 and notify the owner
   - Block network access via NetworkPolicy


---


## 7. Demonstration Flow

1. **Query approved model.** Run the status query script against `llama-3-acme` (a registered, active model). Show the API response: `state: active`, with metadata (registered by, date, version, labels).

2. **Query unknown model.** Run the same script against `unregistered-model-xyz` (a model not in the registry). Show the API response: `not_found`. Explain this indicates potential shadow IT.

3. **Deployed shadow model.** Show the vLLM instance running in `ai-dev` without registry entry. Run the cross-reference script that compares running InferenceServices with registry entries. Show the script flagging the unregistered deployment.

4. **ACS detection.** Show ACS identifying a pod serving on port 8000 without the `model-registry-id` label. Show the ACS violation alert.

5. **Remediation options.** Show the governance team's choices: register (bring into compliance), scale down (remove), or isolate (NetworkPolicy). Demonstrate one option (e.g., register the model, then re-run the status query -- it now returns `active`).


---


## 8. Acceptance Criteria

- [ ] **AC-10.1** Query Model Registry for an approved model -- returns `active` with metadata (registered by, date, version) (AI-019)
- [ ] **AC-10.2** Query Model Registry for an unknown model -- returns `not_found`, indicating unsanctioned (AI-019, AI-020)
- [ ] **AC-10.3** Cross-reference running InferenceServices with registry entries -- unregistered deployment is flagged as shadow IT (AI-004, AI-020)


---


## 9. Risks & Mitigations

| Risk | Impact | Mitigation |
|------|--------|------------|
| Model Registry API may not expose lifecycle state natively | Cannot query status programmatically | Use custom labels on RegisteredModel objects as a workaround |
| Shadow IT detection via ACS requires comprehensive network visibility | Missed detections if ACS is not scanning all namespaces | Ensure ACS SecuredCluster covers all namespaces, including developer environments |
| Real shadow IT may use non-standard ports or custom serving frameworks | Detection patterns miss unknown frameworks | Document detection as a governance layer, not a complete solution; recommend network-level controls |


---


## 10. Open Questions

1. Does the customer have existing network discovery tools (CMDB, ServiceNow Discovery) that should be integrated?
2. Should the cross-reference script run as a scheduled job (e.g., daily), or on-demand only?
3. Are there specific container images or ports the customer wants to monitor for unauthorized AI workloads?
4. Should remediation be automated (scale to 0) or manual (ticket + notification)?
