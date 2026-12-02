"""Validate workflow YAML structure and controlled deployment simulation locally."""
import json
from pathlib import Path

import yaml

from scripts.ci.deployment_simulate import SCENARIOS, run_scenario
from scripts.ci.validate_workflows import main as validate_workflows_main

ROOT = Path(__file__).resolve().parents[2]
WORKFLOWS = ROOT / ".github" / "workflows"


def test_all_required_workflows_exist_and_parse():
    assert validate_workflows_main() == 0
    for name in (
        "ci.yml",
        "security.yml",
        "integration-tests.yml",
        "deployment-simulation.yml",
    ):
        data = yaml.safe_load((WORKFLOWS / name).read_text(encoding="utf-8"))
        assert isinstance(data, dict)
        assert "jobs" in data


def test_actions_are_sha_pinned():
    for path in WORKFLOWS.glob("*.yml"):
        for line in path.read_text(encoding="utf-8").splitlines():
            stripped = line.strip()
            if not stripped.startswith("uses:"):
                continue
            ref = stripped.split("uses:", 1)[1].strip().split("#", 1)[0].strip()
            if ref.startswith("./"):
                continue
            pin = ref.split("@", 1)[1].strip()
            assert len(pin) >= 40
            assert all(c in "0123456789abcdef" for c in pin.lower())


def test_security_bandit_uses_consistent_severity_threshold():
    """Both bandit invocations must use -ll so JSON export cannot fail on lows alone."""
    text = (WORKFLOWS / "security.yml").read_text(encoding="utf-8")
    bandit_lines = [
        line.strip()
        for line in text.splitlines()
        if "bandit -r" in line and not line.strip().startswith("#")
    ]
    assert len(bandit_lines) >= 2
    for line in bandit_lines:
        assert "-ll" in line
        assert "|| true" not in line
        assert "||true" not in line


def test_deployment_success_scenario(tmp_path, monkeypatch):
    monkeypatch.setenv("DEPLOY_ARTIFACT_DIR", str(tmp_path))
    monkeypatch.setenv("APP_VERSION", "1.0.0-test")
    report = run_scenario("success")
    assert report.deployment_outcome == "success"
    assert report.failed_step is None
    assert (tmp_path / "deployment-record.json").exists()


def test_deployment_fail_unit_tests_is_reproducible(tmp_path, monkeypatch):
    monkeypatch.setenv("DEPLOY_ARTIFACT_DIR", str(tmp_path))
    report = run_scenario("fail_unit_tests")
    assert report.deployment_outcome == "failure"
    assert report.failed_step == "unit_tests"


def test_deployment_missing_config_fails(tmp_path, monkeypatch):
    monkeypatch.setenv("DEPLOY_ARTIFACT_DIR", str(tmp_path))
    report = run_scenario("missing_config")
    assert report.deployment_outcome == "failure"
    assert report.failed_step == "config_validation"


def test_rollback_success_scenario(tmp_path, monkeypatch):
    monkeypatch.setenv("DEPLOY_ARTIFACT_DIR", str(tmp_path))
    monkeypatch.setenv("PREVIOUS_APP_VERSION", "1.0.0")
    report = run_scenario("rollback_success")
    assert report.rollback_outcome == "success"
    assert report.deployment_outcome == "rolled_back"
    rollback = json.loads((tmp_path / "rollback-record.json").read_text(encoding="utf-8"))
    assert rollback["to_version"] == "1.0.0"
    assert rollback["simulated"] is True


def test_all_scenarios_are_registered():
    assert set(SCENARIOS) == {
        "success",
        "fail_unit_tests",
        "fail_integration_tests",
        "missing_config",
        "dependency_install_failure",
        "health_check_failure",
        "smoke_test_failure",
        "rollback_success",
    }
