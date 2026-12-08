TAX_RATE = 0.18


def calculate_discount(total, customer_type):
    # Changed: new VIP rate and a new "gold" tier
    if customer_type == "vip":
        return total * 0.15
    if customer_type == "gold":
        return total * 0.05
    return 0


def calculate_shipping(total):
    return 0 if total > 500 else 50


def generate_invoice(total, customer_type):
    discount = calculate_discount(total, customer_type)
    return total - discount


def apply_loyalty_points(total, customer_type):
    return calculate_discount(total, customer_type) / 2


def refund_order(total, customer_type):
    return total - calculate_discount(total, customer_type)


def place_order(total, customer_type):
    invoice = generate_invoice(total, customer_type)
    tax = calculate_tax(invoice)
    return invoice + tax + calculate_shipping(total)
