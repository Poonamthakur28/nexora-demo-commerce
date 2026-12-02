#!/usr/bin/env python3
"""Bounded, explicit incident simulation for nexora-demo-commerce.

Never runs on application startup. Requires an explicit --scenario.

Examples:
  python scripts/simulate_incident.py --scenario payment_timeout --duration 5 --rate 2
  python scripts/simulate_incident.py --scenario recovery --duration 3
"""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

# Allow `python scripts/simulate_incident.py` from repo root.
ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.common import (  # noqa: E402
    DEFAULT_BASE_URL,
    MAX_DURATION_SECONDS,
    MAX_RATE_PER_SECOND,
    MAX_REQUESTS,
    OPERATOR_HEADERS,
    SCENARIO_FAULTS,
    DemoHttpClient,
    RunReport,
    clamp_bounds,
    disable_all_known_faults,
    disable_fault,
    enable_fault,
    print_report,
    run_bounded_loop,
)


def _unique_cart(prefix: str, index: int) -> str:
    return f"{prefix}-{int(time.time())}-{index}"


def _seed_cart(client: DemoHttpClient, cart_id: str, product_id: str = "sku-coffee") -> None:
    client.request("DELETE", f"/cart/items/{product_id}", params={"cart_id": cart_id})
    client.request(
        "POST",
        "/cart/items",
        json_body={"cart_id": cart_id, "product_id": product_id, "quantity": 1},
    )


def simulate_payment_timeout(client: DemoHttpClient, report: RunReport, duration: float, rate: float, max_requests: int):
    enable_fault(client, "payment_timeout")
    report.notes.append("enabled fault payment_timeout")

    def tick(i: int) -> None:
        report.requests.append(
            client.request(
                "POST",
                "/payments/charge",
                json_body={"order_id": f"sim-pay-{i}", "amount": 10.0 + i},
            )
        )

    run_bounded_loop(duration, rate, max_requests, tick)


def simulate_inventory_failure(client: DemoHttpClient, report: RunReport, duration: float, rate: float, max_requests: int):
    enable_fault(client, "inventory_keyerror")
    report.notes.append("enabled fault inventory_keyerror")

    def tick(i: int) -> None:
        report.requests.append(
            client.request(
                "POST",
                "/cart/items",
                json_body={
                    "cart_id": _unique_cart("inv", i),
                    "product_id": "sku-missing-stock",
                    "quantity": 1,
                },
            )
        )

    run_bounded_loop(duration, rate, max_requests, tick)


def simulate_database_leak(client: DemoHttpClient, report: RunReport, duration: float, rate: float, max_requests: int):
    enable_fault(client, "db_session_leak")
    report.notes.append("enabled fault db_session_leak")

    def tick(i: int) -> None:
        report.requests.append(client.request("GET", "/admin/diagnostics/db-leak"))

    # Cap leak holds tightly — connections are retained until process restart.
    leak_cap = min(max_requests, 10)
    run_bounded_loop(duration, rate, leak_cap, tick)
    report.notes.append(
        "connections are held until the app process restarts; restart after demo"
    )


def simulate_slow_order_processing(client: DemoHttpClient, report: RunReport, duration: float, rate: float, max_requests: int):
    enable_fault(client, "slow_order_processing")
    report.notes.append("enabled fault slow_order_processing")

    def tick(i: int) -> None:
        cart_id = _unique_cart("slow", i)
        client.request("DELETE", "/cart/items/sku-coffee", params={"cart_id": cart_id})
        client.request("DELETE", "/cart/items/sku-mug", params={"cart_id": cart_id})
        client.request(
            "POST",
            "/cart/items",
            json_body={"cart_id": cart_id, "product_id": "sku-coffee", "quantity": 1},
        )
        client.request(
            "POST",
            "/cart/items",
            json_body={"cart_id": cart_id, "product_id": "sku-mug", "quantity": 1},
        )
        report.requests.append(
            client.request("POST", "/orders", json_body={"cart_id": cart_id})
        )

    run_bounded_loop(duration, rate, max_requests, tick)


def simulate_tax_failure(client: DemoHttpClient, report: RunReport, duration: float, rate: float, max_requests: int):
    enable_fault(client, "tax_null")
    report.notes.append("enabled fault tax_null")

    def tick(i: int) -> None:
        cart_id = _unique_cart("tax", i)
        _seed_cart(client, cart_id)
        report.requests.append(
            client.request("POST", "/orders", json_body={"cart_id": cart_id})
        )

    run_bounded_loop(duration, rate, max_requests, tick)


def simulate_authentication_risk(client: DemoHttpClient, report: RunReport, duration: float, rate: float, max_requests: int):
    enable_fault(client, "auth_bypass")
    report.notes.append("enabled fault auth_bypass")

    def tick(i: int) -> None:
        # Missing role header → elevated to admin while fault enabled.
        report.requests.append(
            client.request(
                "GET",
                "/auth/admin-check",
                headers={"x-demo-user": f"sim-ghost-{i}"},
            )
        )

    run_bounded_loop(duration, rate, max_requests, tick)


def simulate_recovery(client: DemoHttpClient, report: RunReport, duration: float, rate: float, max_requests: int):
    """Disable all faults and emit healthy traffic to demonstrate recovery."""
    disable_all_known_faults(client)
    report.notes.append("disabled all known faults")

    def tick(i: int) -> None:
        report.requests.append(client.request("GET", "/health"))
        report.requests.append(client.request("GET", "/products"))
        cart_id = _unique_cart("ok", i)
        _seed_cart(client, cart_id)
        report.requests.append(
            client.request("POST", "/checkout/preview", json_body={"cart_id": cart_id})
        )
        report.requests.append(
            client.request(
                "POST",
                "/payments/charge",
                json_body={"order_id": f"recovery-{i}", "amount": 9.99},
            )
        )

    # Recovery uses a lower effective request budget (4 calls per tick).
    ticks = max(1, max_requests // 4)
    run_bounded_loop(duration, rate, ticks, tick)


SIMULATORS = {
    "payment_timeout": simulate_payment_timeout,
    "inventory_failure": simulate_inventory_failure,
    "database_leak": simulate_database_leak,
    "slow_order_processing": simulate_slow_order_processing,
    "tax_failure": simulate_tax_failure,
    "authentication_risk": simulate_authentication_risk,
    "recovery": simulate_recovery,
}


def run_incident(
    scenario: str,
    *,
    duration: float = 5.0,
    rate: float = 1.0,
    max_requests: int = 20,
    base_url: str = DEFAULT_BASE_URL,
    transport=None,
    cleanup: bool = True,
) -> RunReport:
    if scenario not in SIMULATORS:
        raise ValueError(f"unknown scenario '{scenario}'; choose from {sorted(SIMULATORS)}")

    duration, rate, max_requests = clamp_bounds(duration, rate, max_requests)
    client = DemoHttpClient(transport=transport, base_url=base_url)
    report = RunReport(scenario=scenario, started_at=time.time())
    report.notes.append(
        f"bounds duration<={duration}s rate<={rate}/s max_requests<={max_requests}"
    )
    print(f"[simulate] START scenario={scenario} duration={duration}s rate={rate}/s")

    try:
        # Always start from a clean fault slate except recovery (which clears itself).
        if scenario != "recovery":
            disable_all_known_faults(client)
        SIMULATORS[scenario](client, report, duration, rate, max_requests)
    finally:
        if cleanup:
            fault = SCENARIO_FAULTS.get(scenario)
            if fault:
                disable_fault(client, fault)
            else:
                disable_all_known_faults(client)
            # Restore inventory stock after operator-level mutations if any.
            client.request(
                "PATCH",
                "/inventory/sku-coffee",
                json_body={"quantity": 50},
                headers=OPERATOR_HEADERS,
            )
            client.request(
                "PATCH",
                "/inventory/sku-mug",
                json_body={"quantity": 30},
                headers=OPERATOR_HEADERS,
            )
            report.cleaned_up = True
            report.notes.append("cleanup disabled scenario fault and restored demo stock")
        report.ended_at = time.time()
        client.close()
        print(f"[simulate] END scenario={scenario} requests={len(report.requests)}")
    return report


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Simulate a bounded commerce incident")
    parser.add_argument(
        "--scenario",
        required=True,
        choices=sorted(SIMULATORS.keys()),
        help="Incident scenario to run (required; never implied)",
    )
    parser.add_argument("--duration", type=float, default=5.0, help=f"Seconds (max {MAX_DURATION_SECONDS})")
    parser.add_argument("--rate", type=float, default=1.0, help=f"Requests/sec (max {MAX_RATE_PER_SECOND})")
    parser.add_argument("--max-requests", type=int, default=20, help=f"Hard cap (max {MAX_REQUESTS})")
    parser.add_argument("--base-url", default=DEFAULT_BASE_URL)
    parser.add_argument("--no-cleanup", action="store_true", help="Leave fault enabled after run")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    report = run_incident(
        args.scenario,
        duration=args.duration,
        rate=args.rate,
        max_requests=args.max_requests,
        base_url=args.base_url,
        cleanup=not args.no_cleanup,
    )
    print_report(report)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
