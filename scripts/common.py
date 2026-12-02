"""Shared helpers for bounded local traffic and incident simulation scripts.

These helpers never run on application startup. They talk to an already-running
demo instance (or an injected TestClient-compatible transport).
"""
from __future__ import annotations

import json
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any
from uuid import uuid4

DEFAULT_BASE_URL = "http://127.0.0.1:8000"
MAX_DURATION_SECONDS = 300
MAX_RATE_PER_SECOND = 20
MAX_REQUESTS = 500

# Map friendly CLI scenario names → admin fault names (None = no fault toggle).
SCENARIO_FAULTS = {
    "payment_timeout": "payment_timeout",
    "inventory_failure": "inventory_keyerror",
    "database_leak": "db_session_leak",
    "slow_order_processing": "slow_order_processing",
    "tax_failure": "tax_null",
    "authentication_risk": "auth_bypass",
    "recovery": None,
}

OPERATOR_HEADERS = {"x-demo-user": "sim-operator", "x-demo-role": "operator"}


@dataclass
class RequestResult:
    method: str
    path: str
    status_code: int
    elapsed_ms: float
    request_id: str = ""
    correlation_id: str = ""
    trace_id: str = ""
    body: Any = None
    error: str | None = None


@dataclass
class RunReport:
    scenario: str
    started_at: float
    ended_at: float = 0.0
    requests: list[RequestResult] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    cleaned_up: bool = False

    @property
    def duration_seconds(self) -> float:
        end = self.ended_at or time.time()
        return max(0.0, end - self.started_at)

    def summary(self) -> dict[str, Any]:
        statuses: dict[str, int] = {}
        for item in self.requests:
            key = str(item.status_code)
            statuses[key] = statuses.get(key, 0) + 1
        return {
            "scenario": self.scenario,
            "duration_seconds": round(self.duration_seconds, 3),
            "request_count": len(self.requests),
            "status_counts": statuses,
            "cleaned_up": self.cleaned_up,
            "notes": self.notes,
            "sample_correlation_ids": [
                r.correlation_id for r in self.requests[:5] if r.correlation_id
            ],
        }


class DemoHttpClient:
    """Minimal HTTP wrapper over httpx or a Starlette/FastAPI TestClient."""

    def __init__(self, transport: Any | None = None, base_url: str = DEFAULT_BASE_URL):
        self.base_url = base_url.rstrip("/")
        self._transport = transport
        self._owns_client = False
        if transport is None:
            import httpx

            self._transport = httpx.Client(base_url=self.base_url, timeout=30.0)
            self._owns_client = True

    def close(self) -> None:
        if self._owns_client and hasattr(self._transport, "close"):
            self._transport.close()

    def request(
        self,
        method: str,
        path: str,
        *,
        json_body: dict | None = None,
        headers: dict | None = None,
        params: dict | None = None,
    ) -> RequestResult:
        hdrs = {"x-request-id": str(uuid4()), "x-correlation-id": str(uuid4())}
        if headers:
            hdrs.update(headers)
        started = time.perf_counter()
        try:
            response = self._transport.request(
                method.upper(),
                path,
                json=json_body,
                headers=hdrs,
                params=params,
            )
            elapsed_ms = (time.perf_counter() - started) * 1000
            try:
                body = response.json()
            except Exception:
                body = getattr(response, "text", None)
            return RequestResult(
                method=method.upper(),
                path=path,
                status_code=response.status_code,
                elapsed_ms=round(elapsed_ms, 2),
                request_id=response.headers.get("x-request-id", hdrs["x-request-id"]),
                correlation_id=response.headers.get(
                    "x-correlation-id", hdrs["x-correlation-id"]
                ),
                trace_id=response.headers.get("x-trace-id", ""),
                body=body,
            )
        except Exception as exc:
            return RequestResult(
                method=method.upper(),
                path=path,
                status_code=0,
                elapsed_ms=(time.perf_counter() - started) * 1000,
                error=str(exc),
            )


def clamp_bounds(duration: float, rate: float, max_requests: int) -> tuple[float, float, int]:
    duration = max(0.1, min(float(duration), MAX_DURATION_SECONDS))
    rate = max(0.1, min(float(rate), MAX_RATE_PER_SECOND))
    max_requests = max(1, min(int(max_requests), MAX_REQUESTS))
    return duration, rate, max_requests


def enable_fault(client: DemoHttpClient, fault: str) -> RequestResult:
    return client.request("PUT", f"/admin/faults/{fault}")


def disable_fault(client: DemoHttpClient, fault: str) -> RequestResult:
    return client.request("DELETE", f"/admin/faults/{fault}")


def disable_all_known_faults(client: DemoHttpClient) -> None:
    for fault in (
        "tax_null",
        "inventory_keyerror",
        "db_session_leak",
        "payment_timeout",
        "auth_bypass",
        "slow_order_processing",
    ):
        disable_fault(client, fault)


def parse_metrics(text: str) -> dict[str, float]:
    """Parse a subset of Prometheus text exposition into flat name{labels}→value."""
    values: dict[str, float] = {}
    for line in text.splitlines():
        if not line or line.startswith("#"):
            continue
        try:
            name, raw = line.rsplit(" ", 1)
            values[name] = float(raw)
        except ValueError:
            continue
    return values


def metric_sum(metrics: dict[str, float], prefix: str) -> float:
    return sum(v for k, v in metrics.items() if k.startswith(prefix))


def print_report(report: RunReport) -> None:
    print(json.dumps(report.summary(), indent=2))


def run_bounded_loop(
    duration: float,
    rate: float,
    max_requests: int,
    tick: Callable[[int], None],
) -> int:
    """Invoke tick(i) at approximately `rate` until duration or max_requests."""
    duration, rate, max_requests = clamp_bounds(duration, rate, max_requests)
    interval = 1.0 / rate
    started = time.time()
    count = 0
    while count < max_requests and (time.time() - started) < duration:
        tick(count)
        count += 1
        remaining = started + duration - time.time()
        if remaining <= 0 or count >= max_requests:
            break
        time.sleep(min(interval, remaining))
    return count
