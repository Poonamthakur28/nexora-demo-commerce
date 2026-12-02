#!/usr/bin/env python3
"""Bounded local load helper for the slow_order_processing scenario."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.simulate_incident import run_incident  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Load exercise for order processing latency")
    parser.add_argument("--duration", type=float, default=5.0)
    parser.add_argument("--rate", type=float, default=1.0)
    parser.add_argument("--max-requests", type=int, default=10)
    parser.add_argument("--base-url", default="http://127.0.0.1:8000")
    args = parser.parse_args(argv)
    report = run_incident(
        "slow_order_processing",
        duration=args.duration,
        rate=args.rate,
        max_requests=args.max_requests,
        base_url=args.base_url,
    )
    print(f"completed requests={len(report.requests)} cleaned_up={report.cleaned_up}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
