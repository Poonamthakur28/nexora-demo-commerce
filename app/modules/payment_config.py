"""Payment retry/timeout configuration used by the payment service demo.

NOTE: The default timeout budget is intentionally aggressive so the
payment_timeout fault remains easy to reproduce for Nexora EIP scenarios.
Bugfix/payment-timeout replaces these defaults with bounded retries.
"""
from dataclasses import dataclass


@dataclass(frozen=True)
class PaymentRetryConfig:
    timeout_seconds: float = 0.5
    max_retries: int = 3
    backoff_seconds: float = 0.1
    idempotency_required: bool = False


DEFAULT_PAYMENT_CONFIG = PaymentRetryConfig()


def describe_config(config: PaymentRetryConfig | None = None) -> dict:
    cfg = config or DEFAULT_PAYMENT_CONFIG
    return {
        "timeout_seconds": cfg.timeout_seconds,
        "max_retries": cfg.max_retries,
        "backoff_seconds": cfg.backoff_seconds,
        "idempotency_required": cfg.idempotency_required,
        "note": "demo configuration only; no external payment provider",
    }
