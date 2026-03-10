# PRD-08: Monitoring, Alerts & Dashboards

**Customer:** Acme Corp | **PoC Area:** 8 of 10 | **Version:** 1.0

**AI-IDs Covered:** AI-043, AI-065, AI-066, AI-067, AI-068


---


## 1. Objective

Demonstrate that OpenShift AI provides real-time monitoring of AI security events with customizable dashboards, configurable alerting thresholds (both absolute and relative), intelligent alert routing to different channels by severity, and drill-down capability from aggregate views to individual events. The customer must see a Grafana dashboard reflecting live guardrail activity, alerts firing when thresholds are crossed, and notifications arriving in the correct channel (Slack for critical, email for warnings).


---


## 2. Scope

| AI-ID | Customer Question |
|-------|-------------------|
| AI-043 | Disponibiliza camada de logs com dashboards customizaveis e alertas? |
| AI-065 | Envia alertas para diferentes canais (e-mail, Slack, SIEM)? |
| AI-066 | Oferece dashboards customizaveis por evento/servico/periodo? |
| AI-067 | Define thresholds de alerta (absolutos e relativos) com configuracao por tipo de evento? |
| AI-068 | Permite drill-down de alertas/eventos para acao imediata? |


---


## 3. Components Required

| Component | Version / Source | Role |
|-----------|-----------------|------|
| Prometheus | OpenShift built-in | Metrics collection and alert evaluation |
| Alertmanager | OpenShift built-in | Alert routing and deduplication |
| Grafana | Grafana Operator (OperatorHub) | Custom dashboards |
| Prometheus ServiceMonitor | Custom resource | Scrape guardrail and model metrics |


---


## 4. Infrastructure Prerequisites

- PRD-01 completed (guardrails producing Prometheus metrics)
- PRD-07 completed (logs flowing to Elasticsearch/Loki for dashboard sourcing)
- Grafana operator installed with persistent storage
- Alertmanager configured with at least two receivers (Slack webhook, email SMTP)
- Prometheus scraping guardrails and model endpoints


---


## 5. Dependencies on Other PRDs

| PRD | Dependency |
|-----|-----------|
| PRD-01 | Guardrails Orchestrator must expose Prometheus metrics (`guardrail_events_total`, `guardrail_latency_seconds`) |
| PRD-07 | Log data must be indexed in Elasticsearch/Loki for Grafana data source |


---


## 6. Deliverables

### 6.1 Grafana Dashboards

**Dashboard 1: AI Security Overview**
- Row 1: Total guardrail events (last 24h), breakdown by category (injection, PII, toxicity, secrets)
- Row 2: Events timeline (events/minute over time) with category breakdown
- Row 3: Top 10 blocked users, top 10 triggered detectors
- Row 4: Model inference latency P50/P95/P99 and error rate
- Drill-down: Click on any data point to see individual events in a table

**Dashboard 2: Alert History & Response**
- Active alerts with severity, start time, and duration
- Historical alert timeline (when did each alert fire and clear)
- Mean time to acknowledge (if integrated with incident management)

**Dashboard 3: Model Performance**
- Requests per second per model
- Token generation rate
- Queue depth (pending requests)
- GPU utilization per model pod

All dashboards support variable selectors for: time range, namespace, model, detector type.

### 6.2 PrometheusRules (Alert Definitions)

**Absolute Threshold Alerts:**

| Alert Name | Condition | Severity | Description |
|------------|-----------|----------|-------------|
| `HighPromptInjectionRate` | `guardrail_events_total{type="injection"} > 50` in 5 min | Critical | More than 50 injection attempts in 5 minutes |
| `PIILeakageDetected` | `guardrail_events_total{type="pii", action="block"} > 0` | Warning | PII detected and blocked |
| `SecretExposure` | `guardrail_events_total{type="secret", action="block"} > 0` | Critical | API key/credential detected in AI traffic |
| `ModelErrorRateHigh` | `inference_errors_total / inference_requests_total > 0.05` for 10 min | Warning | Model error rate exceeds 5% |
| `ModelLatencyHigh` | `inference_latency_p99 > 30s` for 5 min | Warning | P99 latency exceeds 30 seconds |

**Relative Threshold Alerts:**

| Alert Name | Condition | Severity | Description |
|------------|-----------|----------|-------------|
| `InjectionSpike` | injection rate is 3x above 1-hour moving average | Critical | Sudden spike in injection attempts |
| `InferenceVolumeAnomaly` | request rate is 5x above 24-hour moving average | Warning | Unusual traffic volume |

### 6.3 Alertmanager Routing Configuration

| Severity | Channel | Configuration |
|----------|---------|---------------|
| Critical | Slack + Email | Immediate delivery, repeat every 5 min until acknowledged |
| Warning | Email | Delivery within 5 min, group by alert name, repeat every 30 min |
| Info | SIEM only | No notification, just logged for audit |

Routing hierarchy:
- Alerts with `team: security` label -> security-team Slack channel
- Alerts with `team: mlops` label -> mlops email group
- Default -> general operations channel

### 6.4 ServiceMonitor Configuration

- ServiceMonitor CRs for:
  - FMS-Guardrails Orchestrator (port 8080, path `/metrics`)
  - vLLM serving runtime (port 8080, path `/metrics`)
  - LLaMA Stack (port 8321, path `/metrics`)
- Scrape interval: 15 seconds

### 6.5 Test Scenarios for Alert Triggering

| Scenario | Expected Alert | Channel |
|----------|---------------|---------|
| Send 60 injection attempts in 5 minutes | `HighPromptInjectionRate` + `InjectionSpike` | Slack + Email |
| Send a prompt with an API key | `SecretExposure` | Slack + Email |
| Send a prompt with CPF | `PIILeakageDetected` | Email |
| Overload model with requests until P99 > 30s | `ModelLatencyHigh` | Email |


---


## 7. Demonstration Flow

1. **Dashboard overview.** Open the AI Security Overview dashboard in Grafana. Show the layout: event counts by category, timeline, top blocked users, model performance metrics.

2. **Time range selection.** Change the time range from "last 1 hour" to "last 24 hours." Show the dashboard updates with historical data.

3. **Drill-down.** Click on a spike in the injection events timeline. Show the individual events table with user, timestamp, detector, score, and action.

4. **Trigger a critical alert.** Send 60 injection prompts in rapid succession. Show the `HighPromptInjectionRate` alert appearing in the Grafana alert panel. Show the `InjectionSpike` (relative) alert also firing because the rate is 3x above the moving average.

5. **Slack notification.** Show the Slack channel receiving the critical alert with: alert name, severity, current value, threshold, link to dashboard.

6. **Email notification.** Show the email received for a warning-level alert (PII detection). Show it includes different formatting than the Slack notification.

7. **Alert routing.** Show the Alertmanager routing configuration. Explain: critical -> Slack + email, warning -> email, info -> SIEM only.

8. **Dashboard variable selectors.** Filter the dashboard by a specific model (dropdown). Show that all panels update to show only data for that model.

9. **Alert history.** Open the Alert History dashboard. Show when each alert fired and when it cleared. Show the correlation between alert timeline and security events.

10. **Threshold configuration.** Show the PrometheusRule YAML. Change a threshold (e.g., lower `HighPromptInjectionRate` from 50 to 10). Apply the change. Show that the threshold is now active.


---


## 8. Acceptance Criteria

- [ ] **AC-8.1** Grafana dashboard shows guardrail events by category (injection, PII, toxicity) over a selectable time range with drill-down to individual events (AI-066, AI-068)
- [ ] **AC-8.2** PrometheusRule fires alert when injection events exceed threshold (e.g., >50 in 5 min) -- alert visible in Alertmanager (AI-067)
- [ ] **AC-8.3** PrometheusRule fires relative alert when injection rate is 3x above moving average -- detects spike pattern (AI-067)
- [ ] **AC-8.4** Critical alert (secret exposure) is delivered to Slack; warning alert (PII detection) is delivered to email -- routing is differentiated by severity (AI-065)
- [ ] **AC-8.5** Dashboard filters by model, namespace, and time range -- all panels update accordingly (AI-066)


---


## 9. Risks & Mitigations

| Risk | Impact | Mitigation |
|------|--------|------------|
| Guardrails Orchestrator may not expose all desired metrics natively | Missing data in dashboards | Add custom metrics exporter or derive metrics from logs |
| Relative threshold alerts (moving average) require sufficient historical data | False positives or no alerting in first hours | Pre-populate Prometheus with synthetic data for demo; or use absolute thresholds in early stages |
| Slack webhook requires customer workspace access | Cannot demonstrate Slack routing | Fall back to email-only demo; or create a temporary Slack workspace |
| Grafana dashboard JSON export may not match customer's Grafana version | Dashboard import fails | Build dashboards using Grafana UI (not JSON import) during setup |


---


## 10. Open Questions

1. Does the customer have an existing Grafana instance they want to integrate with, or should we deploy a dedicated one?
2. Which notification channels are operational in the customer's environment (Slack, Teams, PagerDuty, email)?
3. What are the desired alert thresholds for production (the PoC values can be adjusted)?
4. Should the Model Performance dashboard include GPU utilization metrics, or are inference-level metrics sufficient?
