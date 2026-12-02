# Workflow Data Mapping (Deployment Risk ↔ Nexora)

How GitHub Actions / Deployments evidence maps to Nexora **Deployment Risk Intelligence**
and correlates with PR Intelligence / RCA / Production Intelligence.

## Event fields

| Field | GitHub source | Artifact / API | Engines |
|---|---|---|---|
| Repository | `GITHUB_REPOSITORY` | workflow-metadata.json | Deployment Risk, RCA |
| Branch | `GITHUB_REF_NAME` | workflow-metadata.json | PR Intel, Deployment Risk |
| Commit SHA | `GITHUB_SHA` | deployment-record.json, Deployments API | All change engines |
| Workflow name | `GITHUB_WORKFLOW` | Actions run | Deployment Risk |
| Run ID | `GITHUB_RUN_ID` | artifact names, log URL | Deployment Risk, RCA |
| Job status | Actions job conclusion | Actions API | Deployment Risk |
| Failed step | `report.json.failed_step` | deployment artifact | Deployment Risk, RCA |
| Test summary | `report.json.test_summary` + JUnit | CI/integration artifacts | Deployment Risk |
| Build result | `report.json.build_result` | deployment artifact | Deployment Risk |
| Deployment version | `APP_VERSION` / SHA | deployment-record.json | Deployment Risk, Production, RCA |
| Environment | `DEPLOY_ENVIRONMENT` | Deployments API + artifacts | Deployment Risk, Production |
| Deployment outcome | Deployments status + report | GitHub Deployments statuses | Deployment Risk, RCA |
| Rollback outcome | `report.json.rollback_outcome` | rollback-record.json | Deployment Risk, AI Fix validation |

## Correlation guidance

1. **PR → Commit → Workflow run**  
   PR head SHA equals `GITHUB_SHA` on PR-triggered CI; Deployment Risk joins on SHA.

2. **Workflow run → Deployment record**  
   `deployment-simulation` creates a GitHub Deployment for `environment=simulation` (or input)
   and posts success/failure status with `log_url` pointing at the Actions run.

3. **Deployment → Runtime telemetry**  
   Production Intelligence uses `deployment_version` / `APP_VERSION` and service name from
   metrics/logs/traces. These are **runtime** signals — not present inside PR metadata.

4. **Failure → RCA**  
   RCA should join: failing run ID + `failed_step` + commit/PR that introduced the change +
   subsequent production incident simulation (Phase 3 scripts), without hardcoded conclusions.

## Distinguishing data planes

| Plane | Examples | Must not be confused with |
|---|---|---|
| Engineering | Branches, commits, PRs, reviews | Metrics/logs/traces |
| CI/CD | Workflow runs, artifacts, Deployments API | Application Prometheus series |
| Runtime | `/metrics`, JSON logs, OTel spans | GitHub check annotations |
| Simulated | `simulated: true` in deployment artifacts | Real customer production traffic |

## Missing-data behaviour

| Missing signal | Expected behaviour |
|---|---|
| No Deployments API permission | Artifact report still produced; document gap |
| OTel disabled | CI/integration still pass; traces absent |
| Workflow not yet run on GitHub | Local simulation + YAML validation only |
