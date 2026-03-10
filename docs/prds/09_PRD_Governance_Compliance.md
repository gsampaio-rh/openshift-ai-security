# PRD-09: Governance & Compliance

**Customer:** Acme Corp | **PoC Area:** 9 of 10 | **Version:** 1.0

**AI-IDs Covered:** AI-001, AI-004, AI-005, AI-033, AI-034, AI-069, AI-070, AI-074, AI-120


---


## 1. Objective

Demonstrate that OpenShift AI enforces organizational governance policies for AI workloads: multi-tenant project isolation with RBAC, global security policies (e.g., disabling prompt logging company-wide), security posture monitoring with drift detection and alerting, ACS-based vulnerability scanning, audit workflows for periodic compliance checks, and automated ticket creation for compliance findings. The customer must see RBAC enforcement between teams, a drift alert when a security control is removed, a vulnerability scan blocking an insecure deployment, and a Jira ticket created automatically from a compliance finding.


---


## 2. Scope

| AI-ID | Customer Question |
|-------|-------------------|
| AI-001 | Permite criar projetos/ambientes isolados com RBAC e politicas independentes? |
| AI-004 | Governa servicos de IA com politicas para prevenir shadow IT e uso nao autorizado? |
| AI-005 | Define politicas globais (ex: desativar gravacao de prompts) replicadas em todos os projetos? |
| AI-033 | Oferece mecanismo de verificacao de postura (policies, compliance) e detecta drift em tempo real? |
| AI-034 | Integra com GRC (Archer, Jira) para exportar achados/tarefas de remediacao? |
| AI-069 | Oferece runbooks ou workflows automatizados para resposta a incidentes? |
| AI-070 | Suporta ciclo de auditoria (agendamento periodico, verificacao, remediacao, evidencia)? |
| AI-074 | Integra com GRC para exportar achados e criar tarefas de remediacao automaticamente? |
| AI-120 | Suporta acoes corretivas automaticas (ex: desabilitar endpoint, isolar container, alertar) quando detectada violacao? |


---


## 3. Components Required

| Component | Version / Source | Role |
|-----------|-----------------|------|
| OpenShift RBAC | Built-in | Project isolation, role assignment |
| OpenShift AI Dashboard | Built-in | Project management, role assignment UI |
| Red Hat ACS (Stackrox) | OperatorHub | Image scanning, deployment policies, drift detection |
| Kubeflow Pipelines (KFP) | OpenShift AI built-in | Scheduled compliance workflows |
| Webhook endpoint | Jira / RequestBin | GRC integration for ticket creation |
| Alertmanager | Built-in | Drift and compliance alerts |


---


## 4. Infrastructure Prerequisites

- PRD-03 completed (namespace isolation and RBAC in place)
- PRD-04 completed (Model Registry operational for governance)
- PRD-07 completed (audit logging operational for evidence collection)
- ACS operator installed and initialized (Central + SecuredCluster)
- At least 2 OpenShift AI projects created (`team-a`, `team-b`)
- At least 2 user accounts with different roles
- Jira instance or RequestBin endpoint for webhook demo


---


## 5. Dependencies on Other PRDs

| PRD | Dependency |
|-----|-----------|
| PRD-03 | Namespace isolation (NetworkPolicies, mTLS) must be in place |
| PRD-04 | Model Registry for model governance and promotion tracking |
| PRD-07 | Audit logging infrastructure for evidence collection and storage |


---


## 6. Deliverables

### 6.1 Multi-Tenant Project Configuration

- Two OpenShift AI projects:
  - `team-a`: Finance LLM workloads (2 users: admin, data scientist)
  - `team-b`: Customer service LLM workloads (2 users: admin, data scientist)
- RBAC assignment:
  - Team A admin manages only Team A resources
  - Team B admin manages only Team B resources
  - Auditor has read-only access to both
  - Neither team can see or access the other's models, pipelines, or data
- NetworkPolicy: pods in `team-a` cannot communicate with pods in `team-b`

### 6.2 Global Security Policies

- Cluster-wide policy: prompt logging disabled by default (guardrails log hashes only)
- Cluster-wide policy: all model endpoints must have Authorino authentication enabled
- Cluster-wide policy: all model images must be signed (cosign)
- Policies enforced via:
  - OpenShift AI Dashboard settings (where available)
  - ACS deployment policies (for image signing, base image compliance)
  - Guardrails Orchestrator default config (for prompt logging)

### 6.3 Security Posture Monitoring and Drift Detection

**ACS Deployment Policies:**
- Policy: "No model endpoint without authentication" -- alerts if an InferenceService is created without the `security.opendatahub.io/enable-auth: "true"` label
- Policy: "No unsigned model images" -- blocks deployment of unsigned container images
- Policy: "No privileged containers in AI namespaces" -- blocks pods with `privileged: true`

**Drift Detection:**
- ACS runtime policy: alert if a running deployment loses its authentication label (drift)
- Custom PrometheusRule: alert if guardrail detectors are disabled or removed
- Alertmanager routing: drift alerts go to security team channel (critical severity)

### 6.4 Automated Corrective Actions

When a violation is detected:
1. Alert generated (Alertmanager)
2. ACS can optionally scale down the violating deployment to 0 replicas
3. Webhook fires to Jira creating a remediation ticket
4. Guardrails Orchestrator blocks traffic to the unprotected endpoint

### 6.5 ACS Vulnerability Scanning

- ACS configured to scan all container images in AI namespaces
- Deployment policy: block images with known CVEs above CVSS 7.0
- Scan results available in ACS dashboard and exportable

### 6.6 Compliance Audit Workflow (KFP)

A Kubeflow Pipeline that runs on a configurable schedule (e.g., weekly):

| Step | Action | Output |
|------|--------|--------|
| 1 | Verify all endpoints have authentication | Pass/fail list |
| 2 | Verify all model images are signed | Pass/fail list |
| 3 | Verify guardrails are active on all production endpoints | Pass/fail list |
| 4 | Verify RBAC roles match approved list | Drift report |
| 5 | Verify log retention policies are applied | Compliance check |
| 6 | Generate compliance report | HTML + JSON |
| 7 | Create Jira ticket for any findings | Ticket link |
| 8 | Store evidence in WORM storage | S3 WORM reference |

### 6.7 GRC Integration (Jira Webhook)

- Webhook endpoint configured in Alertmanager and KFP pipeline
- On compliance finding or drift alert:
  - Create Jira ticket with: finding description, severity, affected resource, remediation steps, evidence link
  - Ticket assigned to appropriate team based on namespace/resource owner

### 6.8 Incident Response Runbook (Automated)

For the demo, create an automated response for "unauthenticated model endpoint detected":
1. Alert fires (ACS/Prometheus)
2. Automated NetworkPolicy applied to isolate the endpoint
3. Jira ticket created with severity "Critical"
4. Slack notification sent to security team
5. Evidence collected (current RBAC, endpoint config, audit logs for last 1 hour)

All steps logged and auditable.


---


## 7. Demonstration Flow

1. **RBAC enforcement.** Log in as `team-a-admin`. Show Team A's models, pipelines, and resources. Attempt to access Team B's namespace -- access denied.

2. **Cross-team isolation.** From Team A's pod, attempt to reach Team B's model endpoint -- NetworkPolicy blocks it.

3. **Global policy.** Show the global setting: prompt logging disabled. Verify that all guardrail events across all projects log hashes instead of raw prompts.

4. **Deploy without auth.** Create an InferenceService without the authentication label in `ai-staging`. Show ACS detecting the violation and alerting. Show the alert in Alertmanager.

5. **Drift detection.** Remove the authentication label from a running deployment in `ai-production`. Show ACS detecting the drift in real-time. Show the alert firing and the Slack notification.

6. **Automated corrective action.** Show the violating deployment being scaled to 0 (ACS enforcement) and the guardrails blocking traffic to the endpoint.

7. **Jira ticket.** Show the Jira ticket created automatically from the drift alert. Verify it contains: finding description, affected resource, severity, remediation steps.

8. **ACS image scan.** Deploy a container image with a known CVE above 7.0. Show ACS blocking the deployment with the vulnerability report.

9. **Compliance audit workflow.** Trigger the KFP compliance pipeline manually. Show it running through all steps: auth check, signing check, guardrails check, RBAC check. Show the generated report. Show the evidence stored in WORM.

10. **Incident response runbook.** Deploy an unauthenticated endpoint. Show the automated response: NetworkPolicy isolation, Jira ticket, Slack notification, evidence collection -- all within 60 seconds.


---


## 8. Acceptance Criteria

- [ ] **AC-9.1** Create two OpenShift AI projects -- each team can only access their own project resources, not the other's (AI-001)
- [ ] **AC-9.2** Apply a global policy (e.g., "disable prompt logging") -- verify it applies across all projects (AI-005)
- [ ] **AC-9.3** Remove authentication from a running deployment -- ACS detects drift within 5 minutes and alerts (AI-033)
- [ ] **AC-9.4** ACS blocks deployment of container image with known CVE > 7.0 -- deployment fails with vulnerability report (AI-033)
- [ ] **AC-9.5** Drift alert automatically creates Jira ticket with finding description, severity, and remediation steps (AI-034, AI-074)
- [ ] **AC-9.6** Weekly compliance pipeline runs all checks and generates pass/fail report with evidence stored in WORM (AI-070)
- [ ] **AC-9.7** Automated corrective action: unauthenticated endpoint is isolated (NetworkPolicy applied, traffic blocked) within 60 seconds (AI-120)
- [ ] **AC-9.8** Incident response runbook executes: alert -> isolate -> ticket -> notify -> collect evidence -- all steps logged (AI-069)
- [ ] **AC-9.9** Model Registry enforces that only approved models are deployed in production -- unapproved models are blocked (AI-004)


---


## 9. Risks & Mitigations

| Risk | Impact | Mitigation |
|------|--------|------------|
| ACS runtime policies may add overhead to pod scheduling | Slight increase in deployment time | Measure overhead; acceptable for security-critical namespaces |
| Automated corrective actions (scale to 0) are destructive | Could disrupt service in a real environment | PoC demonstrates capability; production deployment uses alert-only first, then escalates to corrective |
| Jira webhook requires endpoint configuration | Integration complexity | Fall back to RequestBin for PoC if Jira is not available; show the payload format |
| KFP compliance pipeline requires all PRD dependencies to be operational | Late-phase deliverable | Schedule compliance pipeline creation after PRDs 01, 03, 04, 07 are validated |


---


## 10. Open Questions

1. Does the customer have a GRC tool (Archer, ServiceNow, Jira) they want to integrate with, or is a generic webhook demo sufficient?
2. What BACEN/CVM compliance frameworks must the audit workflow align with?
3. Should automated corrective actions (scale to 0) be demonstrated, or just alert-and-ticket?
4. How many teams/projects should the multi-tenant demo include (2 is planned, more may be needed)?
5. Does the customer have existing ACS policies that should be extended, or is this a greenfield deployment?
