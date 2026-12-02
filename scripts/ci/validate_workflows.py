#!/usr/bin/env python3
"""Validate GitHub Actions workflow YAML structure without executing on GitHub."""
from __future__ import annotations

from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
WORKFLOWS = ROOT / ".github" / "workflows"

REQUIRED = {
    "ci.yml": {"on", "jobs"},
    "security.yml": {"on", "jobs"},
    "integration-tests.yml": {"on", "jobs"},
    "deployment-simulation.yml": {"on", "jobs"},
}


def main() -> int:
    errors: list[str] = []
    if not WORKFLOWS.exists():
        print("Missing .github/workflows")
        return 1

    for name, required_keys in REQUIRED.items():
        path = WORKFLOWS / name
        if not path.exists():
            errors.append(f"missing workflow: {name}")
            continue
        try:
            data = yaml.safe_load(path.read_text(encoding="utf-8"))
        except yaml.YAMLError as exc:
            errors.append(f"{name}: YAML error: {exc}")
            continue
        if not isinstance(data, dict):
            errors.append(f"{name}: root must be mapping")
            continue
        # GitHub allows `on` or True quirk; PyYAML may parse `on:` as boolean True.
        keys = set(data.keys())
        normalized = set()
        for key in keys:
            normalized.add("on" if key in ("on", True) else key)
        missing = required_keys - normalized
        if missing:
            errors.append(f"{name}: missing keys {sorted(missing)}")
        if "jobs" in data and not isinstance(data["jobs"], dict):
            errors.append(f"{name}: jobs must be mapping")
        # Ensure third-party actions are SHA-pinned where uses: appears.
        text = path.read_text(encoding="utf-8")
        for line in text.splitlines():
            stripped = line.strip()
            if stripped.startswith("uses:"):
                ref = stripped.split("uses:", 1)[1].strip()
                # Allow human version comments after the SHA: "...@<sha> # vX.Y.Z"
                ref = ref.split("#", 1)[0].strip()
                if ref.startswith("./"):
                    continue
                if "@" not in ref:
                    errors.append(f"{name}: unpinned action {ref}")
                    continue
                pin = ref.split("@", 1)[1].strip()
                if not all(c in "0123456789abcdef" for c in pin.lower()) or len(pin) < 40:
                    errors.append(f"{name}: action not pinned to full SHA: {ref}")

    if errors:
        print("Workflow validation FAILED:")
        for err in errors:
            print(f" - {err}")
        return 1
    print(f"Workflow validation passed for {len(REQUIRED)} workflow files.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
