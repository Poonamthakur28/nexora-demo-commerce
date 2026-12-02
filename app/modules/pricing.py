from app.core.faults import is_enabled

TAX_RATE = 0.08

def calculate_tax(subtotal: float) -> float:
    if is_enabled("tax_null"):
        # Intentional bug: None reaches arithmetic and raises TypeError.
        subtotal = None
    return round(subtotal * TAX_RATE, 2)

def calculate_total(subtotal: float):
    tax = calculate_tax(subtotal)
    return tax, round(subtotal + tax, 2)
