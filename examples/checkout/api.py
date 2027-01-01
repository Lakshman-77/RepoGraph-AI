import orders


def create_order(request):
    return {"charged": orders.checkout(request["items"])}


def preview_cart(request):
    return {"estimate": orders.estimate(request["items"])}
