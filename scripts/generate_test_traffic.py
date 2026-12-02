#!/usr/bin/env python3
"""Generate bounded, controlled test traffic against nexora-demo-commerce.

Does not enable faults. Explicitly bounded by duration, rate and max requests.
"""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.common import (  # noqa: E402
    DEFAULT_BASE_URL,
    MAX_DURATION_SECONDS,
    MAX_RATE_PER_SECOND,
    MAX_REQUESTS,
    OPERATOR_HEADERS,
    DemoHttpClient,
    RunReport,
    clamp_bounds,
    print_report,
    run_bounded_loop,
)

TRAFFIC_PROFILES = (
    "mixed",
    "browse",
    "cart",
    "checkout",
    "orders",
    "payments",
    "inventory",
)


def _cart_id(prefix: str, i: int) -> str:
    return f"traffic-{prefix}-{int(time.time())}-{i}"


def _browse(client: DemoHttpClient, report: RunReport, i: int) -> None:
    report.requests.append(client.request("GET", "/health"))
    report.requests.append(client.request("GET", "/products"))
    report.requests.append(client.request("GET", "/products/sku-coffee"))


def _cart(client: DemoHttpClient, report: RunReport, i: int) -> None:
    cart_id = _cart_id("cart", i)
    report.requests.append(
        client.request(
            "POST",
            "/cart/items",
            json_body={"cart_id": cart_id, "product_id": "sku-coffee", "quantity": 1},
        )
    )
    report.requests.append(client.request("GET", "/cart", params={"cart_id": cart_id}))
    report.requests.append(
        client.request("DELETE", "/cart/items/sku-coffee", params={"cart_id": cart_id})
    )


def _checkout(client: DemoHttpClient, report: RunReport, i: int) -> None:
    cart_id = _cart_id("co", i)
    client.request(
        "POST",
        "/cart/items",
        json_body={"cart_id": cart_id, "product_id": "sku-mug", "quantity": 1},
    )
    report.requests.append(
        client.request("POST", "/checkout/preview", json_body={"cart_id": cart_id})
    )
    report.requests.append(
        client.request(
            "POST",
            "/checkout",
            json_body={"cart_id": cart_id, "customer_email": "traffic@example.com"},
        )
    )


def _orders(client: DemoHttpClient, report: RunReport, i: int) -> None:
    cart_id = _cart_id("ord", i)
    client.request(
        "POST",
        "/cart/items",
        json_body={"cart_id": cart_id, "product_id": "sku-coffee", "quantity": 1},
    )
    report.requests.append(
        client.request("POST", "/orders", json_body={"cart_id": cart_id})
    )


def _payments(client: DemoHttpClient, report: RunReport, i: int) -> None:
    report.requests.append(
        client.request(
            "POST",
            "/payments/charge",
            json_body={"order_id": f"traffic-pay-{i}", "amount": 12.5},
        )
    )


def _inventory(client: DemoHttpClient, report: RunReport, i: int) -> None:
    report.requests.append(client.request("GET", "/inventory/sku-coffee"))
    report.requests.append(
        client.request(
            "PATCH",
            "/inventory/sku-coffee",
            json_body={"quantity": 50},
            headers=OPERATOR_HEADERS,
        )
    )


def _mixed(client: DemoHttpClient, report: RunReport, i: int) -> None:
    actions = (_browse, _cart, _payments, _inventory, _checkout)
    actions[i % len(actions)](client, report, i)


HANDLERS = {
    "mixed": _mixed,
    "browse": _browse,
    "cart": _cart,
    "checkout": _checkout,
    "orders": _orders,
    "payments": _payments,
    "inventory": _inventory,
}


def generate_traffic(
    profile: str = "mixed",
    *,
    duration: float = 5.0,
    rate: float = 1.0,
    max_requests: int = 20,
    base_url: str = DEFAULT_BASE_URL,
    transport=None,
) -> RunReport:
    if profile not in HANDLERS:
        raise ValueError(f"unknown profile '{profile}'; choose from {sorted(HANDLERS)}")

    duration, rate, max_requests = clamp_bounds(duration, rate, max_requests)
    # Each tick may emit multiple HTTP calls; budget ticks so total stays bounded.
    ticks = max(1, min(max_requests, int(duration * rate) + 1))
    client = DemoHttpClient(transport=transport, base_url=base_url)
    report = RunReport(scenario=f"traffic:{profile}", started_at=time.time())
    report.notes.append(
        f"profile={profile} duration<={duration}s rate<={rate}/s tick_budget={ticks}"
    )
    print(f"[traffic] START profile={profile} duration={duration}s rate={rate}/s")

    handler = HANDLERS[profile]

    def tick(i: int) -> None:
        handler(client, report, i)

    try:
        run_bounded_loop(duration, rate, ticks, tick)
    finally:
        # Keep demo catalog stock stable after inventory/checkout churn.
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
        report.ended_at = time.time()
        client.close()
        print(f"[traffic] END profile={profile} requests={len(report.requests)}")
    return report


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Generate bounded demo traffic")
    parser.add_argument("--profile", choices=TRAFFIC_PROFILES, default="mixed")
    parser.add_argument("--duration", type=float, default=5.0, help=f"Seconds (max {MAX_DURATION_SECONDS})")
    parser.add_argument("--rate", type=float, default=1.0, help=f"Ticks/sec (max {MAX_RATE_PER_SECOND})")
    parser.add_argument("--max-requests", type=int, default=20, help=f"Tick cap (max {MAX_REQUESTS})")
    parser.add_argument("--base-url", default=DEFAULT_BASE_URL)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    report = generate_traffic(
        args.profile,
        duration=args.duration,
        rate=args.rate,
        max_requests=args.max_requests,
        base_url=args.base_url,
    )
    print_report(report)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
