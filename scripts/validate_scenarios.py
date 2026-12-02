#!/usr/bin/env python3
"""Validate fault scenarios produce expected HTTP and metric signals.

Runs against a live base URL or an injected TestClient transport.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.common import (  # noqa: E402
    DEFAULT_BASE_URL,
    OPERATOR_HEADERS,
    DemoHttpClient,
    disable_all_known_faults,
    disable_fault,
    enable_fault,
    metric_sum,
    parse_metrics,
)


@dataclass
class CheckResult:
    name: str
    passed: bool
    detail: str


@dataclass
class ValidationReport:
    scenario: str
    checks: list[CheckResult] = field(default_factory=list)
    correlation_ids: list[str] = field(default_factory=list)
    otel_hint: str = "OTel traces appear when OTEL_EXPORTER_OTLP_ENDPOINT is configured"

    @property
    def ok(self) -> bool:
        return all(c.passed for c in self.checks)

    def as_dict(self) -> dict[str, Any]:
        return {
            "scenario": self.scenario,
            "passed": self.ok,
            "checks": [c.__dict__ for c in self.checks],
            "correlation_ids": self.correlation_ids,
            "otel_hint": self.otel_hint,
        }


def _metrics(client: DemoHttpClient) -> dict[str, float]:
    result = client.request("GET", "/metrics")
    if result.status_code != 200 or not isinstance(result.body, str):
        # TestClient may decode text differently
        body = result.body if isinstance(result.body, str) else str(result.body or "")
        if result.status_code == 200 and not body:
            # Fallback: raw response via transport
            raw = client._transport.get("/metrics")
            body = raw.text
        return parse_metrics(body)
    return parse_metrics(result.body)


def _read_metrics_text(client: DemoHttpClient) -> str:
    raw = client._transport.get("/metrics")
    return raw.text


def _check(report: ValidationReport, name: str, passed: bool, detail: str) -> None:
    report.checks.append(CheckResult(name=name, passed=passed, detail=detail))


def validate_payment_timeout(client: DemoHttpClient) -> ValidationReport:
    report = ValidationReport(scenario="payment_timeout")
    before = parse_metrics(_read_metrics_text(client))
    enable_fault(client, "payment_timeout")
    try:
        result = client.request(
            "POST", "/payments/charge", json_body={"order_id": "val-pay", "amount": 3}
        )
        report.correlation_ids.append(result.correlation_id)
        _check(
            report,
            "http_authorized_after_retries",
            result.status_code == 200,
            f"status={result.status_code}",
        )
        if result.status_code == 200 and isinstance(result.body, dict):
            _check(
                report,
                "authorized_status",
                result.body.get("status") == "authorized",
                f"body={result.body}",
            )
        _check(report, "correlation_id", bool(result.correlation_id), result.correlation_id)
        after = parse_metrics(_read_metrics_text(client))
        pay_delta = metric_sum(after, "commerce_payment_failures_total") - metric_sum(
            before, "commerce_payment_failures_total"
        )
        # Intermediate retry attempts still increment the failure counter before success.
        _check(report, "payment_failure_metric", pay_delta >= 1, f"delta={pay_delta}")
    finally:
        disable_fault(client, "payment_timeout")
        recovered = client.request(
            "POST", "/payments/charge", json_body={"order_id": "val-pay-ok", "amount": 3}
        )
        _check(report, "recovery", recovered.status_code == 200, f"status={recovered.status_code}")
    return report


def validate_inventory_failure(client: DemoHttpClient) -> ValidationReport:
    report = ValidationReport(scenario="inventory_failure")
    before = parse_metrics(_read_metrics_text(client))
    enable_fault(client, "inventory_keyerror")
    try:
        result = client.request(
            "POST",
            "/cart/items",
            json_body={"product_id": "sku-missing-stock", "quantity": 1},
        )
        report.correlation_ids.append(result.correlation_id)
        _check(report, "http_500", result.status_code == 500, f"status={result.status_code}")
        after = parse_metrics(_read_metrics_text(client))
        err_delta = metric_sum(after, "commerce_http_errors_total") - metric_sum(
            before, "commerce_http_errors_total"
        )
        _check(report, "http_error_metric", err_delta >= 1, f"delta={err_delta}")
    finally:
        disable_fault(client, "inventory_keyerror")
    return report


def validate_database_leak(client: DemoHttpClient) -> ValidationReport:
    report = ValidationReport(scenario="database_leak")
    denied = client.request("GET", "/admin/diagnostics/db-leak")
    _check(report, "disabled_guard", denied.status_code == 400, f"status={denied.status_code}")
    enable_fault(client, "db_session_leak")
    try:
        before = client.request("GET", "/admin/diagnostics")
        held_before = int((before.body or {}).get("db_leak_holds", 0))
        leaked = client.request("GET", "/admin/diagnostics/db-leak")
        report.correlation_ids.append(leaked.correlation_id)
        held = int((leaked.body or {}).get("held_connections", 0))
        _check(report, "leak_increments", held == held_before + 1, f"held={held}")
    finally:
        disable_fault(client, "db_session_leak")
        blocked = client.request("GET", "/admin/diagnostics/db-leak")
        _check(report, "recovery_blocks_leak", blocked.status_code == 400, f"status={blocked.status_code}")
    return report


def validate_tax_failure(client: DemoHttpClient) -> ValidationReport:
    report = ValidationReport(scenario="tax_failure")
    enable_fault(client, "tax_null")
    try:
        client.request("DELETE", "/cart/items/sku-coffee", params={"cart_id": "val-tax"})
        client.request(
            "POST",
            "/cart/items",
            json_body={"cart_id": "val-tax", "product_id": "sku-coffee", "quantity": 1},
        )
        result = client.request("POST", "/orders", json_body={"cart_id": "val-tax"})
        report.correlation_ids.append(result.correlation_id)
        _check(report, "http_500", result.status_code == 500, f"status={result.status_code}")
    finally:
        disable_fault(client, "tax_null")
        client.request("DELETE", "/cart/items/sku-coffee", params={"cart_id": "val-tax-ok"})
        client.request(
            "POST",
            "/cart/items",
            json_body={"cart_id": "val-tax-ok", "product_id": "sku-coffee", "quantity": 1},
        )
        recovered = client.request("POST", "/orders", json_body={"cart_id": "val-tax-ok"})
        _check(report, "recovery", recovered.status_code == 200, f"status={recovered.status_code}")
    return report


def validate_slow_order_processing(client: DemoHttpClient) -> ValidationReport:
    report = ValidationReport(scenario="slow_order_processing")
    cart_fast = f"val-fast-{int(time.time())}"
    cart_slow = f"val-slow-{int(time.time())}"
    for cart_id in (cart_fast, cart_slow):
        for sku in ("sku-coffee", "sku-mug"):
            client.request("DELETE", f"/cart/items/{sku}", params={"cart_id": cart_id})
            client.request(
                "POST",
                "/cart/items",
                json_body={"cart_id": cart_id, "product_id": sku, "quantity": 1},
            )

    started = time.perf_counter()
    fast = client.request("POST", "/orders", json_body={"cart_id": cart_fast})
    fast_elapsed = time.perf_counter() - started
    _check(report, "fast_ok", fast.status_code == 200, f"status={fast.status_code}")

    enable_fault(client, "slow_order_processing")
    try:
        started = time.perf_counter()
        slow = client.request("POST", "/orders", json_body={"cart_id": cart_slow})
        slow_elapsed = time.perf_counter() - started
        report.correlation_ids.append(slow.correlation_id)
        _check(report, "slow_ok", slow.status_code == 200, f"status={slow.status_code}")
        _check(
            report,
            "latency_increased",
            slow_elapsed > fast_elapsed and slow_elapsed >= 0.08,
            f"fast={fast_elapsed:.3f}s slow={slow_elapsed:.3f}s",
        )
    finally:
        disable_fault(client, "slow_order_processing")
    return report


def validate_authentication_risk(client: DemoHttpClient) -> ValidationReport:
    report = ValidationReport(scenario="authentication_risk")
    denied = client.request("GET", "/auth/admin-check")
    _check(report, "default_denied", denied.status_code == 403, f"status={denied.status_code}")
    enable_fault(client, "auth_bypass")
    try:
        bypassed = client.request("GET", "/auth/admin-check", headers={"x-demo-user": "validator"})
        report.correlation_ids.append(bypassed.correlation_id)
        _check(report, "bypass_allows", bypassed.status_code == 200, f"status={bypassed.status_code}")
    finally:
        disable_fault(client, "auth_bypass")
        restored = client.request("GET", "/auth/admin-check")
        _check(report, "recovery", restored.status_code == 403, f"status={restored.status_code}")
    return report


def validate_correlation(client: DemoHttpClient) -> ValidationReport:
    report = ValidationReport(scenario="correlation")
    result = client.request(
        "GET",
        "/health",
        headers={"x-request-id": "val-req", "x-correlation-id": "val-corr"},
    )
    _check(report, "request_id", result.request_id == "val-req", result.request_id)
    _check(report, "correlation_id", result.correlation_id == "val-corr", result.correlation_id)
    report.correlation_ids.append(result.correlation_id)
    return report


VALIDATORS = {
    "payment_timeout": validate_payment_timeout,
    "inventory_failure": validate_inventory_failure,
    "database_leak": validate_database_leak,
    "tax_failure": validate_tax_failure,
    "slow_order_processing": validate_slow_order_processing,
    "authentication_risk": validate_authentication_risk,
    "correlation": validate_correlation,
}


def validate_scenario(
    scenario: str,
    *,
    base_url: str = DEFAULT_BASE_URL,
    transport=None,
) -> ValidationReport:
    if scenario not in VALIDATORS:
        raise ValueError(f"unknown scenario '{scenario}'; choose from {sorted(VALIDATORS)}")
    client = DemoHttpClient(transport=transport, base_url=base_url)
    try:
        disable_all_known_faults(client)
        report = VALIDATORS[scenario](client)
        # Keep stock stable after validation side effects.
        client.request(
            "PATCH",
            "/inventory/sku-coffee",
            json_body={"quantity": 50},
            headers=OPERATOR_HEADERS,
        )
        return report
    finally:
        disable_all_known_faults(client)
        client.close()


def validate_all(**kwargs) -> list[ValidationReport]:
    return [validate_scenario(name, **kwargs) for name in sorted(VALIDATORS)]


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Validate demo fault scenarios")
    parser.add_argument(
        "--scenario",
        choices=sorted(VALIDATORS.keys()) + ["all"],
        default="all",
    )
    parser.add_argument("--base-url", default=DEFAULT_BASE_URL)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.scenario == "all":
        reports = validate_all(base_url=args.base_url)
    else:
        reports = [validate_scenario(args.scenario, base_url=args.base_url)]
    payload = [r.as_dict() for r in reports]
    print(json.dumps(payload, indent=2))
    return 0 if all(r.ok for r in reports) else 1


if __name__ == "__main__":
    raise SystemExit(main())
