#!/usr/bin/env python3
"""Lightweight secret-pattern scan for demo CI.

Fails on high-risk patterns in tracked source. Allows documented demo placeholders.
Does not phone home and does not require credentials.
"""
from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKIP_DIRS = {".git", ".venv", "venv", "__pycache__", "artifacts", ".pytest_cache", "data", "node_modules"}
SCAN_SUFFIXES = {".py", ".yml", ".yaml", ".md", ".txt", ".env.example", ".toml", ".ini", ".json"}

# Patterns that should never appear as real secrets in this repo.
PATTERNS = [
    (re.compile(r"AKIA[0-9A-Z]{16}"), "aws_access_key_id"),
    (re.compile(r"(?i)github_pat_[A-Za-z0-9_]{20,}"), "github_pat"),
    (re.compile(r"(?i)xox[baprs]-[0-9A-Za-z-]{10,}"), "slack_token"),
    (re.compile(r"(?i)-----BEGIN (RSA |EC |OPENSSH )?PRIVATE KEY-----"), "private_key"),
    (
        re.compile(r"(?i)(api[_-]?key|secret|password|token)\s*[:=]\s*['\"][^'\"]{12,}['\"]"),
        "hardcoded_credential_assignment",
    ),
]

ALLOWLIST_SNIPPETS = {
    "DEPLOY_CLOUD_CREDENTIALS",  # intentional missing-config demo key name
    "x-demo-user",
    "x-demo-role",
    "simulated",
}


def iter_files():
    for path in ROOT.rglob("*"):
        if not path.is_file():
            continue
        if any(part in SKIP_DIRS for part in path.parts):
            continue
        if path.suffix not in SCAN_SUFFIXES and path.name not in {".env.example"}:
            continue
        yield path


def main() -> int:
    findings = []
    for path in iter_files():
        try:
            text = path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        for pattern, label in PATTERNS:
            for match in pattern.finditer(text):
                snippet = match.group(0)
                if any(a.lower() in snippet.lower() or a.lower() in text[max(0, match.start()-40):match.end()+40].lower() for a in ALLOWLIST_SNIPPETS):
                    # Still flag real key material shapes even near allowlisted words,
                    # except assignment pattern noise around demo headers.
                    if label == "hardcoded_credential_assignment" and "demo" in path.as_posix().lower():
                        continue
                findings.append(f"{path.relative_to(ROOT)}: {label}: {snippet[:32]}...")
    if findings:
        print("Secret scan FAILED:")
        for item in findings:
            print(f" - {item}")
        return 1
    print("Secret scan passed (no high-risk patterns in scanned files).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
