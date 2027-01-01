from pricing import calculate_tax as tax


def tax_report(subtotals):
    return list_of_taxes(subtotals)


def list_of_taxes(subtotals):
    result = []
    for amount in subtotals:
        result.append(tax(amount))
    return result
