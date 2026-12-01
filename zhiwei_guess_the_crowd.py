"""Section 26: a one-auction thought experiment in exact arithmetic.

One small observer forecasts the other traders' mean order. A positive order
buys. Price impact and response are model assumptions, with no fitting.
No repeated auctions, private signals, profits, fees or background noise.
"""
from fractions import Fraction as F


def order(expected_price):
    # One unit of demand per unit below reference, limited to +/- one.
    return max(F(-1), min(F(1), 101 - expected_price))


def price(mean_order, impact):
    return 100 + impact * mean_order


def levels(impact, max_depth, revision=F(1)):
    guess = F(0)
    rows = []
    for depth in range(max_depth + 1):
        predicted = price(guess, impact)
        own_order = order(predicted)
        realized = price(own_order, impact)  # peers all use this same depth
        rows.append((depth, predicted, own_order, realized))
        guess += revision * (own_order - guess)
    return rows


def main():
    for impact in (F(1, 2), F(1), F(3, 2)):
        rows = levels(impact, 6)
        print(f"impact={impact}; depth, predicted price, order, same-depth actual price")
        for depth, predicted, own_order, actual in rows:
            print(depth, float(predicted), float(own_order), float(actual))
            if depth:
                assert predicted == rows[depth - 1][3]
        equilibrium = 1 / (1 + impact)
        assert order(price(equilibrium, impact)) == equilibrium
        print("mutually consistent mean order:", equilibrium)

    impact = F(3, 2)
    zero, one = levels(impact, 1)
    mixed_order = F(3, 5) * zero[2] + F(2, 5) * one[2]
    assert mixed_order == F(2, 5) == order(price(mixed_order, impact))
    print("60% depth 0 + 40% depth 1:", mixed_order, "price", float(price(mixed_order, impact)))
    for revision in (F(1), F(1, 2)):
        depth, predicted, own_order, actual = levels(impact, 6, revision)[-1]
        print("revision", revision, "depth", depth, "same-depth price error", float(abs(predicted-actual)))


if __name__ == "__main__":
    main()
