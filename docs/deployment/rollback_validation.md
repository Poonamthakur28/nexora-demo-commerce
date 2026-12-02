# Rollback Validation

## What “rollback” means here

A **simulated** rollback inside the GitHub Actions runner / local Python process:

1. Write `rollback-record.json` with `from_version` → `to_version` (`PREVIOUS_APP_VERSION`, default `1.0.0`).
2. Re-run in-process `/health` and `/ready` checks.
3. Set `rollback_outcome` to `success` or `failure`.
4. Upload artifacts; update GitHub Deployment status when running on Actions.

No cloud resources are destroyed or recreated.

## Scenarios that exercise rollback

| Scenario | Behaviour |
|---|---|
| `smoke_test_failure` | Deploy record written → smoke fails → rollback attempted → job fails |
| `rollback_success` | Deploy record → simulated issue → rollback succeeds → job succeeds (`deployment_outcome=rolled_back`) |

## Validation checklist

- [ ] `artifacts/deployment/rollback-record.json` exists after rollback scenarios
- [ ] `report.json.rollback_outcome` is `success` for `rollback_success`
- [ ] Health checks pass after rollback simulation
- [ ] GitHub Deployment status (when on Actions) references the Actions `log_url`
- [ ] No production credentials appear in logs or artifacts

## Local command

```powershell
python scripts/ci/deployment_simulate.py --scenario rollback_success
Get-Content artifacts/deployment/rollback-record.json
Get-Content artifacts/deployment/report.json
```
