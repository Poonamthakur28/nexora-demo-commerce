from app.modules.payment_config import DEFAULT_PAYMENT_CONFIG, describe_config


def test_default_payment_config_is_aggressive_for_demo():
    assert DEFAULT_PAYMENT_CONFIG.timeout_seconds <= 1.0
    assert DEFAULT_PAYMENT_CONFIG.max_retries >= 1
    payload = describe_config()
    assert payload["timeout_seconds"] == DEFAULT_PAYMENT_CONFIG.timeout_seconds
    assert "demo configuration" in payload["note"]
