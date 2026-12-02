from app.core.faults import is_enabled

TAX_RATE = 0.08


def calculate_tax(subtotal: float | None) -> float:
    """Calculate sales tax.

    The tax_null demo fault still injects None, but this bugfix coerces nulls
    safely instead of raising TypeError during arithmetic.
    """
    if is_enabled("tax_null"):
        # Intentional injection retained for scenario toggles; value is sanitized below.
        subtotal = None
    if subtotal is None:
        return 0.0
    return round(float(subtotal) * TAX_RATE, 2)


def calculate_total(subtotal: float | None):
    base = 0.0 if subtotal is None else float(subtotal)
    tax = calculate_tax(base)
    # Re-run through calculate_tax so an enabled tax_null injection is still sanitized.
    if is_enabled("tax_null"):
        tax = calculate_tax(None)
    return tax, round(base + tax, 2)
