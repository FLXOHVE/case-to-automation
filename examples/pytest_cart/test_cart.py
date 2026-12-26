"""Independent example for an existing pytest installation. Prices use whole units."""


def delivered_total(subtotal):
    return subtotal if subtotal >= 50 else subtotal + 5


def test_below_threshold():
    assert delivered_total(49) == 54


def test_free_shipping_at_threshold():
    assert delivered_total(50) == 50
