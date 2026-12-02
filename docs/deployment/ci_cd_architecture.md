# CI/CD Architecture

Local-only GitHub Actions design for **nexora-demo-commerce**. No real cloud deployment targets.

## Workflows

| Workflow | File | Triggers | Purpose |
|---|---|---|---|
| CI | `.github/workflows/ci.yml` | PR/push to `main`, dispatch | Lint, unit/integration/regression tests, coverage, artifacts |
| Security | `.github/workflows/security.yml` | PR/push to `main`, dispatch, weekly cron | pip-audit, bandit, secret pattern scan |
| Integration Tests | `.github/workflows/integration-tests.yml` | PR/push to `main`, dispatch | API, faults, observability, simulation/recovery |
| Deployment Simulation | `.github/workflows/deployment-simulation.yml` | push to `main` (success path), dispatch with scenario input | Build/config/test/health/smoke + GitHub Deployment records |

## Security posture

- `permissions` are least-privilege (`contents: read` by default; deployments workflow adds `deployments: write`).
- Third-party actions pinned to full commit SHAs.
- No production credentials; no secrets logged.
- PR workflows do not receive privileged cloud credentials.
- Controlled failure scenarios are explicit `workflow_dispatch` inputs — normal CI does not fail randomly.

## Local equivalents

```powershell
python scripts/ci/validate_workflows.py
python -m ruff check app tests scripts
python -m pytest tests -q --cov=app
python scripts/ci/scan_secrets.py
python scripts/ci/deployment_simulate.py --scenario success
```

## Artifacts

| Workflow | Artifact prefix | Contents |
|---|---|---|
| CI | `ci-test-results-<run_id>` | JUnit XML, coverage.xml |
| Security | `security-reports-<run_id>` | pip-audit JSON, bandit JSON, secret-scan text |
| Integration | `integration-results-<run_id>` | JUnit XML per suite |
| Deployment | `deployment-simulation-<scenario>-<run_id>` | report.json, deployment-record.json, workflow-metadata.json, GitHub deployment payload |
