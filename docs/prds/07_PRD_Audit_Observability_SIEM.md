# PRD-07: Audit, Observability & SIEM

**Customer:** Acme Corp | **PoC Area:** 7 of 10 | **Version:** 1.0

**AI-IDs Covered:** AI-003, AI-043, AI-044, AI-046, AI-048, AI-049, AI-050, AI-071, AI-073, AI-103/AI-128, AI-105/AI-130, AI-129


---


## 1. Objective

Demonstrate that OpenShift AI provides end-to-end observability of the AI stack: every security event, model inference, and tool call is captured with a correlatable trace_id, logs are forwarded to SIEM in real-time, evidence is preserved in immutable storage (WORM), retention policies enforce regulatory compliance, and data-level security ensures auditors see event metadata but not raw prompt content. The customer must see a guardrail block event flow from detection to SIEM, trace a full request across all components via trace_id, verify logs cannot be tampered with in WORM storage, and see different content based on RBAC role.


---


## 2. Scope

| AI-ID | Customer Question |
|-------|-------------------|
| AI-128/AI-103 | Registra eventos minimos para SOC (prompt/response hashes, politicas, tool-calls, bloqueios) e exporta para SIEM? |
| AI-129 | Fornece IDs de correlacao (trace_id/session_id) ponta a ponta? |
| AI-130/AI-105 | Protege logs/evidencias contra adulteracao (WORM/hashing/assinatura) ou integra com storage imutavel? |
| AI-003 | Registra acoes administrativas (mudancas de politicas, permissoes) com logs exportaveis? |
| AI-050 | Mantem trilha de auditoria de acoes e jobs agendados? |
| AI-043 | Disponibiliza camada de logs com dashboards customizaveis e alertas? |
| AI-044 | Define politicas de retencao (hot index + storage frio) conforme requisitos regulatorios? |
| AI-046 | Seleciona quais eventos serao enviados (inventario, gateway, posture)? |
| AI-048 | Exporta telemetria para plataformas externas (Datadog, New Relic)? |
| AI-049 | Implementa seguranca em nivel de dado (DLS) para restringir visibilidade? |
| AI-071 | Coleta automatica de evidencias durante o incidente? |
| AI-073 | Correlaciona incidentes com logs/telemetria para investigacao? |


---


## 3. Components Required

| Component | Version / Source | Role |
|-----------|-----------------|------|
| OpenShift Logging (Vector) | OperatorHub | Log collection and forwarding |
| ClusterLogForwarder | OpenShift Logging | Log routing and filtering |
| OpenTelemetry Collector | OperatorHub | Metrics and traces export |
| Jaeger or Tempo | OperatorHub | Distributed tracing backend |
| Grafana | OperatorHub | Custom dashboards |
| Elasticsearch or Loki | On-cluster or external | Log indexing (SIEM target for PoC) |
| MinIO (with Object Lock) | On-cluster | WORM storage for immutable evidence |


---


## 4. Infrastructure Prerequisites

- PRD-01 completed (guardrails producing security events)
- PRD-03 completed (endpoint traffic generating access logs)
- OpenShift Logging operator installed
- OpenShift Distributed Tracing operator installed (Jaeger or Tempo)
- Grafana operator installed
- MinIO deployed with at least one bucket with Object Lock (WORM) enabled
- Elasticsearch or Loki deployed as log indexing backend


---


## 5. Dependencies on Other PRDs

| PRD | Dependency |
|-----|-----------|
| PRD-01 | Guardrails Orchestrator must be producing security events (blocks, redactions, detections) |
| PRD-03 | Endpoint traffic must be generating access logs with authentication events |


---


## 6. Deliverables

### 6.1 Log Collection and Forwarding

- ClusterLogForwarder configured with three output pipelines:
  - **Security events** -> Elasticsearch/SIEM (guardrail blocks, auth failures, tool calls)
  - **Infrastructure logs** -> Cold storage (S3 bucket, 1-year retention)
  - **Audit logs** -> WORM storage (MinIO with Object Lock, 10-year retention)

### 6.2 Event Filtering Configuration

- Vector/Fluentd filters to route log types:
  - `event_type: guardrail_*` -> SIEM pipeline
  - `event_type: model_inference` -> Metrics pipeline
  - `event_type: admin_*` -> Audit pipeline
  - `event_type: infra_*` -> Cold storage pipeline
- Customer can select which event types go to which destination

### 6.3 Distributed Tracing

- OpenTelemetry instrumentation on:
  - OpenShift Route / Ingress (entry point)
  - FMS-Guardrails Orchestrator (each detector as a span)
  - vLLM inference (model execution span)
  - LLaMA Stack tool calls (tool execution span)
- Jaeger/Tempo backend for trace storage and visualization
- Trace propagation via `traceparent` HTTP header (W3C standard)

### 6.4 WORM Storage for Evidence

- MinIO bucket `audit-worm` configured with:
  - Object Lock enabled (Compliance mode)
  - Retention period: 10 years (configurable)
  - ClusterLogForwarder sends audit logs to this bucket in real-time
- SHA-256 hash chain: each log batch includes hash of previous batch for integrity
- Demonstrate: attempt to delete an object from the WORM bucket -- operation fails

### 6.5 Retention Policies

| Log Type | Hot Storage | Cold Storage | Total Retention |
|----------|------------|-------------|----------------|
| Security events (guardrails) | 90 days (Elasticsearch) | 10 years (S3 WORM) | 10 years |
| Model inference metrics | 30 days (Prometheus) | 1 year (S3) | 1 year |
| Infrastructure logs | 7 days (Elasticsearch) | 1 year (S3) | 1 year |
| Administrative audit | 90 days (Elasticsearch) | 10 years (S3 WORM) | 10 years |

### 6.6 Grafana Dashboards

- **AI Security Overview**: Guardrail events by category (injection, PII, toxicity) over time, with drill-down
- **Model Activity**: Inference requests per model, latency P50/P95/P99, error rates
- **Audit Timeline**: Administrative actions (RBAC changes, policy updates, model promotions) chronological view

### 6.7 Data-Level Security (DLS)

- Create two Elasticsearch/Loki roles:
  - `auditor`: Can see event metadata (timestamp, event_type, user, model, action, trace_id) but NOT prompt content or hitlog
  - `security-admin`: Full access including prompt content in hitlog and raw guardrail detection details
- RBAC mapped to OpenShift user groups

### 6.8 External Telemetry Export

- OpenTelemetry Collector configured with an additional exporter for Datadog/New Relic/Dynatrace (or generic OTLP endpoint)
- Demonstrates that the same telemetry feeding internal dashboards can simultaneously feed external observability platforms

### 6.9 Incident Evidence Collection

- When a guardrail blocks a request, the following are automatically captured:
  - Guardrail event with all detection details
  - Full distributed trace (request path through all components)
  - Model telemetry at time of event (latency, load)
  - User session context (who, from where, what model)
- All correlated via `trace_id` for SOC investigation


---


## 7. Demonstration Flow

1. **Trigger a security event.** Send a prompt injection to the model. Show the guardrail block event in the Elasticsearch/SIEM UI with all fields: user, model, detector, score, action, prompt_hash, trace_id.

2. **Trace correlation.** Copy the `trace_id` from the SIEM event. Open Jaeger. Paste the trace_id. Show the complete request path: Ingress -> Guardrails (regex span, classifier span, LLM judge span) -> vLLM inference -> Output check -> Response. All under one trace_id.

3. **Cross-namespace tracing.** Show that the trace_id is the same across `ai-guardrails`, `ai-models`, and `ai-agents` namespaces for a single request.

4. **Administrative audit.** Change an RBAC policy (add a user to a role). Show the event appearing in the audit log with the admin's identity, old value, new value, and timestamp.

5. **Job audit.** Show a scheduled pipeline execution (from PRD-06) logged with start time, steps, results, and duration.

6. **WORM immutability.** Open the MinIO console. Navigate to the `audit-worm` bucket. Show logs stored. Attempt to delete one object -- show the operation fails with "Object is locked." Show the retention period.

7. **Retention policies.** Show the ClusterLogForwarder configuration with different retention periods per log type. Show security events going to WORM (10 years) and infra logs to standard S3 (1 year).

8. **Event filtering.** Show the Vector filter configuration. Change which events go to the SIEM (add or remove a category). Show the change takes effect.

9. **Grafana dashboards.** Open the AI Security Overview dashboard. Show guardrail events by category, drill down into a specific time window, see individual events.

10. **External export.** Show the OpenTelemetry Collector config with a second exporter (OTLP endpoint). Show data arriving at the external platform (or show the collector logs confirming export).

11. **Data-level security.** Log in as `auditor@example.com`. Open the log viewer. Show events with metadata visible but prompt content masked/absent. Log in as `securityteam@example.com`. Show the same events with full content including hitlog details.

12. **Incident investigation.** Simulate a suspicious sequence (multiple guardrail blocks from the same user in 5 minutes). Show how a SOC analyst would: find the events in SIEM, use trace_id to pull the full request trace, correlate with model telemetry, and build an incident timeline -- all from the same correlated data.


---


## 8. Acceptance Criteria

- [ ] **AC-7.1** Trigger a guardrail block -- event appears in SIEM with: user, model, detector, score, action, prompt hash, trace_id (AI-128/AI-103)
- [ ] **AC-7.2** Use trace_id from a guardrail event -- query SIEM and see the full request chain (ingress -> guardrails -> inference -> output check) (AI-129)
- [ ] **AC-7.3** Verify trace_id is the same across guardrails namespace, model namespace, and tool namespace for a single request (AI-129, AI-073)
- [ ] **AC-7.4** Logs are forwarded to S3 bucket with Object Lock enabled -- attempt to modify/delete a shipped log -- operation fails (AI-130/AI-105)
- [ ] **AC-7.5** Change an RBAC policy -- event appears in audit log with: admin identity, old value, new value, timestamp (AI-003)
- [ ] **AC-7.6** Pipeline job executes on schedule -- execution is logged with start time, steps, result, duration (AI-050)
- [ ] **AC-7.7** Grafana dashboard shows guardrail events by category (injection, PII, toxicity) over a selectable time range (AI-043)
- [ ] **AC-7.8** Configure retention policy: security logs retained 10 years (WORM), infra logs 1 year (cold storage) -- verify policies applied (AI-044)
- [ ] **AC-7.9** Configure Vector to send only security events to SIEM and infra logs to cold storage -- verify filtering works (AI-046)
- [ ] **AC-7.10** OpenTelemetry Collector exports metrics to external platform (Datadog/New Relic) -- verify data arrives (AI-048)
- [ ] **AC-7.11** User with "auditor" role sees event metadata but NOT prompt content; user with "security-admin" role sees full hitlog including content (AI-049)
- [ ] **AC-7.12** During a simulated incident, logs, traces, and guardrail events are automatically collected and correlated via trace_id (AI-071, AI-073)


---


## 9. Risks & Mitigations

| Risk | Impact | Mitigation |
|------|--------|------------|
| MinIO Object Lock in Compliance mode cannot be overridden even by admin | Accidentally locked test data for 10 years | Use Governance mode for PoC (admin can override); explain Compliance mode as production option |
| OpenTelemetry trace propagation requires all components to forward headers | Broken traces if a component drops the header | Verify trace propagation end-to-end during setup; add explicit header forwarding in Guardrails config |
| Elasticsearch DLS requires careful role configuration | Misconfigured roles expose sensitive data | Test both roles before demo; create role templates for reuse |
| External telemetry export may require customer-specific endpoint setup | Cannot demo Datadog integration without customer account | Use a generic OTLP receiver (e.g., open-source collector) to demonstrate export capability |


---


## 10. Open Questions

1. Does the customer use Splunk, QRadar, Elasticsearch, or another SIEM? This determines the ClusterLogForwarder output format.
2. What is the required retention period for audit logs under BACEN regulations?
3. Does the customer want to test external telemetry export to their specific platform, or is a generic OTLP demo sufficient?
4. Should the WORM demo use MinIO (on-cluster) or the customer's existing S3-compatible storage?
5. What Grafana dashboard format does the SOC team prefer (existing templates or custom)?
