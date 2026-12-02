# Deployment Scenarios

All scenarios are executed by `scripts/ci/deployment_simulate.py` and selected via
`workflow_dispatch` input `scenario` on **Deployment Simulation**.

Push to `main` always runs the **success** path only.

| Scenario | Reproducible failure mechanism | Expected job result |
|---|---|---|
| `success` | Full happy path | Success |
| `fail_unit_tests` | Controlled `sys.exit(1)` unit step | Failure (`failed_step=unit_tests`) |
| `fail_integration_tests` | Controlled failing integration step | Failure |
| `missing_config` | Requires absent `DEPLOY_CLOUD_CREDENTIALS` key | Failure (`config_validation`) |
| `dependency_install_failure` | `pip install --dry-run` nonexistent package | Failure |
| `health_check_failure` | Controlled health probe failure | Failure |
| `smoke_test_failure` | Controlled smoke failure after deploy record + rollback attempt | Failure |
| `rollback_success` | Simulated post-deploy issue then successful rollback | Success (`deployment_outcome=rolled_back`) |

## Local reproduction

```powershell
python scripts/ci/deployment_simulate.py --scenario success
python scripts/ci/deployment_simulate.py --scenario fail_unit_tests; echo EXIT:$LASTEXITCODE
python scripts/ci/deployment_simulate.py --scenario missing_config; echo EXIT:$LASTEXITCODE
python scripts/ci/deployment_simulate.py --scenario rollback_success
```

Reports write to `artifacts/deployment/report.json` (gitignored).

## GitHub-side verification (after push)

These commands require the workflows to exist on the remote default branch:

```powershell
gh workflow list
gh workflow run "Deployment Simulation" -f scenario=success -f environment=simulation
gh workflow run "Deployment Simulation" -f scenario=fail_unit_tests -f environment=simulation
gh run list --workflow="Deployment Simulation" --limit 10
gh run view <RUN_ID> --log-failed
gh api repos/<owner>/<repo>/deployments --jq '.[0:5]'
```

Do not claim GitHub execution until these runs complete on GitHub Actions.
