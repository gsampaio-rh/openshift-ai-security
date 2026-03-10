# PRD-04: Model Lifecycle & Registry

**Customer:** Acme Corp | **PoC Area:** 4 of 10 | **Version:** 1.0

**AI-IDs Covered:** AI-006, AI-007, AI-018, AI-115, AI-127


---


## 1. Objective

Demonstrate that OpenShift AI provides a centralized Model Registry that catalogues AI assets with rich metadata, enforces a governed promotion workflow across environments, validates model integrity via image signing, and preserves a complete audit trail of every lifecycle event. The customer must see models registered, tagged, promoted through approval gates, and unsigned artifacts rejected.


---


## 2. Scope

| AI-ID | Customer Question |
|-------|-------------------|
| AI-006 | Diferencia tecnologia (LangChain) de instancia (versoes/endpoints) e permite catalogar recursos de IA? |
| AI-007 | Categoriza recursos por tipo (PaaS, Modelos, Servicos, Libs) e permite customizacao da taxonomia? |
| AI-018 | Permite delecao com remediacao automatica e preservacao de historico/auditoria? |
| AI-115 | Protege contra extracao/roubo de modelo (controles de integridade)? |
| AI-127 | Suporta controles de integridade/proveniencia de modelos (assinatura, hash, atestacao/provenance)? |


---


## 3. Components Required

| Component | Version / Source | Role |
|-----------|-----------------|------|
| Model Registry | OpenShift AI built-in | Central model catalog and governance |
| cosign / sigstore | CLI tooling | OCI image signing and verification |
| S3-compatible storage | MinIO (on-cluster) | Model artifact storage |
| OpenShift admission controller | Built-in | Reject unsigned container images |


---


## 4. Infrastructure Prerequisites

- OpenShift AI with Model Registry enabled
- S3-compatible storage (MinIO) configured as model artifact backend
- cosign installed and a signing key pair generated for the PoC
- At least two user accounts with different RBAC roles (data scientist, ML Ops)
- Namespaces for dev, staging, production environments


---


## 5. Dependencies on Other PRDs

**None.** This is a foundation PRD. Other PRDs depend on it:
- PRD-05 depends on Model Registry for pipeline gate validation
- PRD-06 depends on Model Registry for storing evaluation results
- PRD-09 depends on Model Registry for governance and compliance audits
- PRD-10 depends on Model Registry API for sanction status queries


---


## 6. Deliverables

### 6.1 Model Registration

Register at least 2 models with different versions:

| Model | Versions | Purpose |
|-------|----------|---------|
| `llama-3-acme` | v1.0, v1.1 | Primary chat model |
| `granite-finance` | v1.0 | Financial domain model |

Each registration includes:
- Model definition (framework, architecture, base model)
- Model version (specific trained artifact, S3 URI, hash)
- Endpoint reference (serving runtime, namespace, URL)

### 6.2 Custom Taxonomy and Labels

- Custom labels applied to models: `domain: finance`, `risk-level: high`, `team: ml-core`
- Custom metadata fields: `training_data_source`, `evaluation_score`, `approved_by`
- Demonstrate filtering/searching by labels via dashboard and API

### 6.3 Promotion Workflow

Define three lifecycle stages with RBAC separation:

| Stage | Who Can Promote | RBAC Role |
|-------|----------------|-----------|
| Development | Data scientists register models here | `editor` on `ai-dev` |
| Staging | ML Engineers promote from dev | `editor` on `ai-staging` |
| Production | AI Governance team promotes from staging | `admin` on `ai-production` |

Each transition:
- Requires explicit action by a user with the appropriate role
- Logs the approver identity, timestamp, and justification in the registry audit trail
- Can be rejected (model stays in current stage)

### 6.4 Model Integrity and Provenance

- Package demo models as OCI images
- Sign images with cosign using the PoC signing key
- Configure OpenShift admission policy to reject unsigned images in `ai-production`
- Populate provenance metadata in Model Registry:
  - Training data reference (S3 URI or dataset name)
  - Hyperparameters used
  - Evaluation results (accuracy, safety scores from LM-Eval)
  - Git commit hash of training code

### 6.5 Deletion and Archival

- Archive a model version (mark as archived, retain all metadata and audit history)
- Delete a model from active use (associated InferenceServices cleaned up)
- Verify audit trail shows who deleted/archived, when, and why
- Verify deleted model's history is preserved and queryable

### 6.6 Audit Trail

- Every registry operation emits an audit event:
  - `model.registered`, `model.version.created`, `model.promoted`, `model.archived`, `model.deleted`
  - Each event includes: user identity, timestamp, model ID, version, source stage, target stage
- Events forwarded to OpenShift Logging for SIEM integration (consumed by PRD-07)


---


## 7. Demonstration Flow

1. **Register a model.** Log in as `datascientist@example.com`. Register `llama-3-acme` v1.0 in Model Registry. Add labels (`domain: finance`, `team: ml-core`). Show the model appears in the dashboard with metadata.

2. **Add a second version.** Register v1.1 of the same model. Show both versions coexist with independent metadata.

3. **Search by labels.** Filter models by `domain: finance`. Show only matching models appear.

4. **Attempt unauthorized promotion.** As `datascientist@example.com`, try to promote the model from Development to Production. Show access denied.

5. **Staged promotion.** Log in as ML Engineer, promote from Development to Staging. Log in as AI Governance (`mlops@example.com`), promote from Staging to Production. Each step logged with approver identity.

6. **Show provenance.** Open the model version detail. Show training data reference, hyperparameters, evaluation scores, and Git commit hash.

7. **Image signing.** Show the cosign signature on the model's OCI image. Deploy the signed image to `ai-production` -- succeeds. Attempt to deploy an unsigned image -- rejected by admission controller.

8. **Archival.** Archive `llama-3-acme` v1.0 (superseded by v1.1). Show the model is marked as archived but its full history remains queryable.

9. **Deletion.** Delete the `granite-finance` model. Show that associated InferenceService is removed. Show the audit trail records who deleted it, when, and that the historical metadata is preserved.

10. **Audit trail.** Open the audit log for `llama-3-acme`. Show the complete timeline: registered, version added, promoted to staging, promoted to production, v1.0 archived -- all with timestamps and user identities.


---


## 8. Acceptance Criteria

- [ ] **AC-4.1** Register a model in Model Registry -- model definition, version, and endpoint are tracked as separate entities (AI-006)
- [ ] **AC-4.2** Add custom labels/tags to a model (e.g., `category: RAG-Pipeline`) -- labels are searchable and filterable (AI-007)
- [ ] **AC-4.3** Promote model from Development to Staging to Production -- each transition requires approval from different RBAC role (AI-018)
- [ ] **AC-4.4** Delete/archive a model -- audit history is preserved (who, when, action) and associated deployments are cleaned up (AI-018)
- [ ] **AC-4.5** Deploy a model image signed with cosign -- deployment succeeds; deploy unsigned image -- deployment is blocked (AI-127)
- [ ] **AC-4.6** Model Registry shows provenance metadata: training data reference, hyperparameters, evaluation scores (AI-127)
- [ ] **AC-4.7** Every registry operation (register, promote, archive) generates an audit log entry with user identity and timestamp (AI-006, AI-018)


---


## 9. Risks & Mitigations

| Risk | Impact | Mitigation |
|------|--------|------------|
| Model Registry promotion workflow may not have built-in approval gates | Promotion is a simple state change without enforcement | Implement approval via RBAC separation (only specific roles can change state) + audit trail as evidence |
| OCI image signing requires packaging models as container images | Not all model formats are easily containerized | Use vLLM serving runtime which already uses container images; pre-package demo models |
| Provenance metadata fields may not be natively structured | Metadata stored as free-form key-value | Define a standard schema for the PoC and populate via API; propose as best practice |


---


## 10. Open Questions

1. Does the customer use a specific model artifact format (GGUF, SafeTensors, ONNX) that needs special handling?
2. Should the promotion workflow include automated evaluation gates (e.g., must pass LM-Eval threshold), or is RBAC-based manual approval sufficient for the PoC?
3. Does the customer have existing model signing infrastructure (cosign keys, Fulcio CA), or should we generate PoC-specific keys?
4. What retention period should archived model metadata have?
