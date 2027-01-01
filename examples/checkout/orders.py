from pricing import order_total


def checkout(items):
    subtotal = sum(items)
    return order_total(subtotal)


def estimate(items):
    return order_total(sum(items))
