#!/usr/bin/env python3
"""Controlled deployment simulation for Nexora Deployment Risk demos.

Runs entirely in the local/CI environment. Never deploys to real cloud infra.
Failures are produced by real validation steps selected via --scenario.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

SCENARIOS = (
    "success",
    "fail_unit_tests",
    "fail_integration_tests",
    "missing_config",
    "dependency_install_failure",
    "health_check_failure",
    "smoke_test_failure",
    "rollback_success",
)

REQUIRED_CONFIG_KEYS = ("APP_NAME", "APP_ENV", "APP_VERSION", "DATABASE_URL")


@dataclass
class StepResult:
    name: str
    status: str
    detail: str = ""


@dataclass
class DeploymentReport:
    scenario: str
    repository: str
    branch: str
    commit_sha: str
    workflow_name: str
    run_id: str
    environment: str
    deployment_version: str
    build_result: str = "not_run"
    deployment_outcome: str = "not_run"
    rollback_outcome: str = "not_applicable"
    failed_step: str | None = None
    steps: list[StepResult] = field(default_factory=list)
    test_summary: dict = field(default_factory=dict)

    def add(self, name: str, ok: bool, detail: str = "") -> bool:
        self.steps.append(StepResult(name=name, status="success" if ok else "failure", detail=detail))
        if not ok and self.failed_step is None:
            self.failed_step = name
        return ok


def _env(name: str, default: str = "") -> str:
    return os.environ.get(name, default)


def _run(cmd: list[str], cwd: Path | None = None) -> subprocess.CompletedProcess:
    return subprocess.run(
        cmd,
        cwd=str(cwd or ROOT),
        capture_output=True,
        text=True,
        check=False,
    )


def step_build(report: DeploymentReport) -> bool:
    # Syntax/import build check — no Docker/cloud required.
    result = _run([sys.executable, "-c", "from app.main import app; print(app.title)"])
    ok = result.returncode == 0
    report.build_result = "success" if ok else "failure"
    return report.add("build", ok, (result.stdout or result.stderr).strip()[:500])


def step_config_validation(report: DeploymentReport, *, force_missing: bool) -> bool:
    example = ROOT / ".env.example"
    if not example.exists():
        return report.add("config_validation", False, ".env.example missing")
    content = example.read_text(encoding="utf-8")
    present = {line.split("=", 1)[0] for line in content.splitlines() if "=" in line and not line.startswith("#")}
    missing = [k for k in REQUIRED_CONFIG_KEYS if k not in present]
    if force_missing:
        # Reproducible controlled failure: require a key that is intentionally absent.
        missing.append("DEPLOY_CLOUD_CREDENTIALS")
    ok = not missing
    return report.add(
        "config_validation",
        ok,
        "ok" if ok else f"missing keys: {', '.join(missing)}",
    )


def step_dependency_install(report: DeploymentReport, *, force_failure: bool) -> bool:
    if force_failure:
        # Reproducible failure via a package that does not exist on PyPI.
        result = _run(
            [
                sys.executable,
                "-m",
                "pip",
                "install",
                "--dry-run",
                "nexora-demo-commerce-nonexistent-package==0.0.0",
            ]
        )
        ok = result.returncode == 0
        return report.add(
            "dependency_install",
            ok,
            "unexpected success" if ok else "controlled dependency resolution failure",
        )
    result = _run([sys.executable, "-m", "pip", "check"])
    ok = result.returncode == 0
    return report.add("dependency_install", ok, (result.stdout or result.stderr).strip()[:300] or "pip check ok")


def step_unit_tests(report: DeploymentReport, *, force_failure: bool) -> bool:
    if force_failure:
        code = "import sys; print('controlled unit failure'); sys.exit(1)"
        result = _run([sys.executable, "-c", code])
        report.test_summary["unit"] = "failed(controlled)"
        return report.add("unit_tests", False, "controlled failing unit assertion")
    # Keep deploy-sim fast: full suites run in ci.yml / integration-tests.yml.
    result = _run(
        [sys.executable, "-m", "pytest", "tests/unit/test_checkout.py", "tests/test_health.py", "-q"]
    )
    ok = result.returncode == 0
    report.test_summary["unit"] = "passed" if ok else "failed"
    return report.add("unit_tests", ok, (result.stdout or result.stderr).strip()[-400:])


def step_integration_tests(report: DeploymentReport, *, force_failure: bool) -> bool:
    if force_failure:
        report.test_summary["integration"] = "failed(controlled)"
        return report.add("integration_tests", False, "controlled failing integration assertion")
    # Avoid slow payment_timeout / incident loops here; those belong to integration-tests.yml.
    result = _run(
        [
            sys.executable,
            "-m",
            "pytest",
            "tests/integration/test_checkout_api.py",
            "tests/integration/test_auth_api.py",
            "tests/regression/test_order_path_regression.py",
            "-q",
        ]
    )
    ok = result.returncode == 0
    report.test_summary["integration"] = "passed" if ok else "failed"
    return report.add("integration_tests", ok, (result.stdout or result.stderr).strip()[-400:])


def step_health_check(report: DeploymentReport, *, force_failure: bool) -> bool:
    if force_failure:
        return report.add("health_check", False, "controlled health-check failure: simulated probe timeout")
    try:
        from fastapi.testclient import TestClient

        from app.main import app

        with TestClient(app) as client:
            response = client.get("/health")
            ready = client.get("/ready")
        ok = response.status_code == 200 and ready.status_code == 200
        return report.add(
            "health_check",
            ok,
            f"health={response.status_code} ready={ready.status_code}",
        )
    except Exception as exc:
        return report.add("health_check", False, str(exc))


def step_smoke_tests(report: DeploymentReport, *, force_failure: bool) -> bool:
    if force_failure:
        return report.add("smoke_tests", False, "controlled smoke failure: checkout preview returned unexpected status")
    try:
        from fastapi.testclient import TestClient

        from app.main import app

        with TestClient(app) as client:
            products = client.get("/products")
            metrics = client.get("/metrics")
            whoami = client.get("/auth/whoami")
        ok = (
            products.status_code == 200
            and metrics.status_code == 200
            and whoami.status_code == 200
        )
        return report.add(
            "smoke_tests",
            ok,
            f"products={products.status_code} metrics={metrics.status_code} whoami={whoami.status_code}",
        )
    except Exception as exc:
        return report.add("smoke_tests", False, str(exc))


def step_deploy_record(report: DeploymentReport, *, success: bool) -> bool:
    report.deployment_outcome = "success" if success else "failure"
    artifact_dir = Path(os.environ.get("DEPLOY_ARTIFACT_DIR", str(ROOT / "artifacts" / "deployment")))
    artifact_dir.mkdir(parents=True, exist_ok=True)
    record = {
        "environment": report.environment,
        "deployment_version": report.deployment_version,
        "commit_sha": report.commit_sha,
        "outcome": report.deployment_outcome,
        "timestamp": time.time(),
        "simulated": True,
    }
    path = artifact_dir / "deployment-record.json"
    path.write_text(json.dumps(record, indent=2), encoding="utf-8")
    return report.add("deployment_record", True, f"wrote {path}")


def step_rollback(report: DeploymentReport) -> bool:
    # Simulated rollback: restore previous version marker and re-run health.
    previous = os.environ.get("PREVIOUS_APP_VERSION", "1.0.0")
    artifact_dir = Path(os.environ.get("DEPLOY_ARTIFACT_DIR", str(ROOT / "artifacts" / "deployment")))
    artifact_dir.mkdir(parents=True, exist_ok=True)
    rollback = {
        "action": "rollback",
        "from_version": report.deployment_version,
        "to_version": previous,
        "commit_sha": report.commit_sha,
        "simulated": True,
    }
    (artifact_dir / "rollback-record.json").write_text(json.dumps(rollback, indent=2), encoding="utf-8")
    health_ok = step_health_check(report, force_failure=False)
    report.rollback_outcome = "success" if health_ok else "failure"
    return report.add("rollback", health_ok, f"rolled back to {previous}")


def run_scenario(scenario: str) -> DeploymentReport:
    if scenario not in SCENARIOS:
        raise ValueError(f"unknown scenario {scenario}")

    report = DeploymentReport(
        scenario=scenario,
        repository=_env("GITHUB_REPOSITORY", "local/nexora-demo-commerce"),
        branch=_env("GITHUB_REF_NAME", "main"),
        commit_sha=_env("GITHUB_SHA", "local-dev"),
        workflow_name=_env("GITHUB_WORKFLOW", "deployment-simulation-local"),
        run_id=_env("GITHUB_RUN_ID", "local"),
        environment=_env("DEPLOY_ENVIRONMENT", "simulation"),
        deployment_version=_env("APP_VERSION", "1.0.0"),
    )

    # Ordered pipeline — controlled failures stop subsequent deploy steps.
    if not step_build(report):
        report.deployment_outcome = "failure"
        return report

    if not step_config_validation(report, force_missing=(scenario == "missing_config")):
        report.deployment_outcome = "failure"
        return report

    if not step_dependency_install(report, force_failure=(scenario == "dependency_install_failure")):
        report.deployment_outcome = "failure"
        return report

    if not step_unit_tests(report, force_failure=(scenario == "fail_unit_tests")):
        report.deployment_outcome = "failure"
        return report

    if not step_integration_tests(report, force_failure=(scenario == "fail_integration_tests")):
        report.deployment_outcome = "failure"
        return report

    if not step_health_check(report, force_failure=(scenario == "health_check_failure")):
        report.deployment_outcome = "failure"
        return report

    if scenario == "smoke_test_failure":
        step_deploy_record(report, success=True)
        step_smoke_tests(report, force_failure=True)
        report.deployment_outcome = "failure"
        # Automatic rollback simulation after post-deploy smoke failure.
        step_rollback(report)
        return report

    if scenario == "rollback_success":
        step_deploy_record(report, success=True)
        # Simulate a detected post-deploy issue then successful rollback.
        report.add("post_deploy_issue_detected", True, "simulated transient fault requiring rollback")
        step_rollback(report)
        report.deployment_outcome = "rolled_back"
        return report

    # success path
    step_deploy_record(report, success=True)
    if not step_smoke_tests(report, force_failure=False):
        report.deployment_outcome = "failure"
        step_rollback(report)
        return report
    report.deployment_outcome = "success"
    return report


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Simulate deployment outcomes for Nexora demos")
    parser.add_argument("--scenario", choices=SCENARIOS, default="success")
    parser.add_argument(
        "--output",
        default="",
        help="Optional path for JSON report (default: artifacts/deployment/report.json)",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    report = run_scenario(args.scenario)
    out = Path(args.output) if args.output else ROOT / "artifacts" / "deployment" / "report.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    payload = asdict(report)
    out.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(json.dumps(payload, indent=2))
    # Non-zero exit for failed deployment outcomes (except intentional rollback success).
    if report.scenario == "rollback_success" and report.rollback_outcome == "success":
        return 0
    if report.deployment_outcome in {"failure"}:
        return 1
    if report.failed_step and report.scenario != "success":
        return 1
    return 0 if report.deployment_outcome == "success" else 1


if __name__ == "__main__":
    raise SystemExit(main())
