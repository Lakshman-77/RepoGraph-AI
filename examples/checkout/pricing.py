def calculate_tax(subtotal_cents):
    """Round an illustrative 8% sales tax to the nearest cent."""
    return (subtotal_cents * 8 + 50) // 100


def order_total(subtotal_cents):
    return subtotal_cents + calculate_tax(subtotal_cents)
