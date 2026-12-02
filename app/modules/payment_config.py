"""Bounded payment retry configuration for recovery demos."""
from dataclasses import dataclass


@dataclass(frozen=True)
class PaymentRetryConfig:
    timeout_seconds: float = 1.0
    max_retries: int = 3
    backoff_seconds: float = 0.05
    idempotency_required: bool = False


DEFAULT_PAYMENT_CONFIG = PaymentRetryConfig()


def describe_config(config: PaymentRetryConfig | None = None) -> dict:
    cfg = config or DEFAULT_PAYMENT_CONFIG
    return {
        "timeout_seconds": cfg.timeout_seconds,
        "max_retries": cfg.max_retries,
        "backoff_seconds": cfg.backoff_seconds,
        "idempotency_required": cfg.idempotency_required,
        "note": "bounded retry configuration for payment recovery",
    }
