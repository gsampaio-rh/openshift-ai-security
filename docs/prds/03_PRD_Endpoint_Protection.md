# PRD-03: Endpoint Protection & DoS Prevention

**Customer:** Acme Corp | **PoC Area:** 3 of 10 | **Version:** 1.0

**AI-IDs Covered:** AI-084, AI-091, AI-115, AI-116


---


## 1. Objective

Demonstrate that every model inference endpoint in OpenShift AI is protected by authentication, rate limiting, network isolation, and abuse prevention. The customer must see unauthenticated requests rejected, rate limits enforced per user, cross-namespace traffic denied, mTLS encrypted, and suspicious scraping patterns detected -- all without modifying the model serving code.


---


## 2. Scope

| AI-ID | Customer Question |
|-------|-------------------|
| AI-084 | Aplica rate limit, quotas por usuario, e restringe prompts abusivos? |
| AI-091 | Aplica RBAC/MFA/segregacao para registries e endpoints de modelos? |
| AI-115 | Protege contra extracao/roubo de modelo (scraping, limites de consulta, watermarking)? |
| AI-116 | Integra controles de acesso e postura para endpoints e registries (RBAC, MFA/SSO, segregacao, logging)? |


---


## 3. Components Required

| Component | Version / Source | Role |
|-----------|-----------------|------|
| KServe | OpenShift AI built-in | Model serving with InferenceService |
| Authorino Operator | OperatorHub | Token-based endpoint authentication |
| OpenShift Service Mesh (Istio) | OperatorHub | mTLS, rate limiting, AuthorizationPolicy |
| vLLM | Serving runtime | Model inference with token caps |
| Keycloak | On-cluster | OIDC provider for SSO demo |
| Prometheus + Alertmanager | Built-in | Anomaly detection alerts |


---


## 4. Infrastructure Prerequisites

- OpenShift Service Mesh installed and configured
- Authorino Operator installed
- Keycloak deployed with at least 2 users (normal user, batch service account)
- Namespaces `ai-production`, `ai-staging`, `ai-dev` created and added to ServiceMeshMemberRoll
- Demo model deployed via KServe InferenceService in `ai-production`
- GPU node available for model serving


---


## 5. Dependencies on Other PRDs

**None.** This is a foundation PRD. Other PRDs depend on it:
- PRD-07 depends on endpoint logs and traces being generated
- PRD-09 depends on namespace isolation and RBAC being in place


---


## 6. Deliverables

### 6.1 Authenticated Model Endpoint

- InferenceService deployed with label `security.opendatahub.io/enable-auth: "true"`
- Authorino AuthConfig linked to Keycloak OIDC provider
- Two Keycloak users: `analyst@example.com` (normal) and `service-account-batch` (elevated limits)

### 6.2 Rate Limiting Configuration

**Service Mesh Level:**
- EnvoyFilter with local rate limit: 100 requests/min per pod (global protection)
- Rate limit service configuration with per-user descriptors extracted from JWT claims:
  - Default users: 50 req/min
  - Batch service accounts: 500 req/min

**vLLM Level:**
- `max_new_tokens` hard cap (e.g., 4096) to prevent token exhaustion attacks
- `max_num_seqs` set to 64 (concurrent request limit per vLLM instance)
- `max_num_batched_tokens` set to 16384 (prevents GPU monopolization)

### 6.3 Resource Quotas

- ResourceQuota per namespace limiting GPU, CPU, memory, and pod count
- Example: `ai-dev` gets 1 GPU, 8 CPU, 32Gi memory; `ai-production` gets 2 GPU, 16 CPU, 64Gi

### 6.4 Network Isolation

- **PeerAuthentication** in STRICT mode for `ai-production` namespace (mutual TLS required)
- **AuthorizationPolicy** allowing only `ai-guardrails` namespace to reach `ai-production` model endpoints
- **NetworkPolicy** preventing `ai-dev` from accessing `ai-production` pods directly

### 6.5 Model Theft Protection

- Prometheus alert rule: fire when single source IP exceeds 1000 req/min
- Prometheus alert rule: fire when single user token makes requests across unusual hours
- Network egress policy: model pods cannot initiate outbound connections to external IPs

### 6.6 RBAC Configuration

- OpenShift AI Dashboard roles assigned:
  - `mlops@example.com`: admin on `ai-production` (can deploy models)
  - `datascientist@example.com`: editor on `ai-dev` and `ai-staging` (cannot access production)
  - `auditor@example.com`: viewer on all namespaces (read-only)
- Model Registry roles: data scientists can register; only ML Ops can promote to production


---


## 7. Demonstration Flow

1. **Unauthenticated request.** Send a curl request to the model endpoint without an Authorization header. Show the 401 Unauthorized response.

2. **Authenticated request.** Obtain an SSO token from Keycloak for `analyst@example.com`. Send the same request with the Bearer token. Show the 200 OK response with model output.

3. **Rate limit enforcement.** Send a burst of 60 requests within one minute using the analyst token. Show that requests beyond 50 receive 429 Too Many Requests. Then send 60 requests with the batch service account token -- all succeed (500 req/min limit).

4. **Token cap enforcement.** Send a request with `max_tokens: 128000`. Show that vLLM caps the response to 4096 tokens regardless.

5. **Cross-namespace isolation.** From a pod in `ai-dev`, attempt to curl the model endpoint in `ai-production`. Show the connection is refused by NetworkPolicy. From `ai-guardrails`, the same request succeeds.

6. **mTLS verification.** Show the PeerAuthentication resource in STRICT mode. Attempt a plaintext HTTP connection to the model endpoint -- it fails. Show the mutual TLS handshake in the Istio proxy logs.

7. **ResourceQuota enforcement.** Attempt to request 3 GPUs in a namespace with a quota of 2. Show the request is rejected by the ResourceQuota admission controller.

8. **Scraping detection.** Simulate >1000 requests/min from a single IP. Show the Prometheus alert firing. Show the alert in Alertmanager with the source IP and request count.

9. **RBAC demonstration.** Log in as `datascientist@example.com` and attempt to deploy a model in `ai-production`. Show access denied. Log in as `mlops@example.com` and perform the same action successfully.

10. **Model Registry access control.** Show that the data scientist can register a model but cannot promote it to production. The ML Ops user performs the promotion.


---


## 8. Acceptance Criteria

- [ ] **AC-3.1** Call inference endpoint without authentication token -- returns 401 Unauthorized (AI-091)
- [ ] **AC-3.2** Call inference endpoint with valid SSO token -- returns 200 OK with model response (AI-091)
- [ ] **AC-3.3** User with "Viewer" role attempts to deploy a model -- access denied (AI-091, AI-116)
- [ ] **AC-3.4** Send requests exceeding rate limit (e.g., >100/min) -- excess requests receive 429 Too Many Requests (AI-084)
- [ ] **AC-3.5** Verify per-user rate limiting: User A at 50 req/min is throttled while User B (batch SA) at 500 req/min is not (AI-084)
- [ ] **AC-3.6** Request with `max_tokens=128000` -- vLLM caps response to configured max (e.g., 4096 tokens) (AI-084)
- [ ] **AC-3.7** Namespace `ai-dev` cannot reach endpoints in namespace `ai-production` (verify with curl from dev pod) (AI-091, AI-116)
- [ ] **AC-3.8** mTLS is enforced in STRICT mode -- traffic without mutual certificate is rejected (AI-116)
- [ ] **AC-3.9** Simulate >1000 requests/min from single IP -- Prometheus alert fires for suspicious scraping pattern (AI-115)
- [ ] **AC-3.10** Verify ResourceQuota prevents namespace from exceeding GPU allocation (e.g., request 3 GPUs when quota is 2 -- rejected) (AI-084)


---


## 9. Risks & Mitigations

| Risk | Impact | Mitigation |
|------|--------|------------|
| Service Mesh adds latency to every inference request | Customer perceives performance impact | Measure baseline latency with/without mesh; document overhead (typically <5ms) |
| EnvoyFilter rate limiting is per-pod, not global | Rate limits scale with replicas | Use external rate limit service with Redis for global enforcement; or document per-pod behavior |
| Keycloak setup for PoC is not production-grade | Security concerns | Clarify PoC scope; production uses customer's existing IdP (Azure AD, Okta) |
| Watermarking/fingerprinting is not natively available | Partial gap for AI-115 | Document as custom implementation opportunity; focus demo on detection and rate limiting aspects |


---


## 10. Open Questions

1. Does the customer already have an OIDC provider (Azure AD, Okta) they want to integrate, or should we deploy Keycloak?
2. What are the desired rate limits per user class (analysts, batch jobs, service accounts)?
3. Is the customer using a specific SIEM where scraping alerts should be forwarded?
4. Should the mTLS demo extend to cross-cluster communication, or is intra-cluster sufficient?
