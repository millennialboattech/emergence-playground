"""Section 27. Price examples and regime switches are supplied by the referee.
Python standard library. No predictor sees the next tick before its decision.
"""
from collections import deque


def sign(value):
    return (value > 0) - (value < 0)


def replay(prices, reset_on_trade=False):
    # Already long one share at 85. Only reconsider on the first move or a
    # change of direction. No short selling, no fees, orders fill at the quote.
    records = {1: deque(maxlen=3), -1: deque(maxlen=3)}
    previous_cue = None
    last_direction = 0
    held = True
    trades = []
    for before, now in zip(prices, prices[1:]):
        direction = sign(now - before)
        assert direction  # this deck contains no flat ticks
        if previous_cue is not None:
            records[previous_cue].append(direction)
            previous_cue = None
        if direction == last_direction:
            continue
        last_direction = previous_cue = direction
        history = tuple(records[direction])
        if len(history) == 3:
            forecast = sign(sum(history))
            if (forecast > 0) != held:
                held = not held
                trades.append((now, "buy" if held else "sell", history))
                if reset_on_trade:
                    for bucket in records.values():
                        bucket.clear()
    return trades


def score_blocks(length, rounds=96):
    # Each trial begins at the same kind of cue: a pullback. Only its next
    # move is scored. These abstract trials are separate from the price replay.
    def outcome(t):
        return 1 if (t // length) % 2 == 0 else -1

    assert rounds % (2 * length) == 0
    memory = deque((outcome(t) for t in range(-3, 0)), maxlen=3)
    hits = [0, 0, 0]
    for t in range(rounds):
        predictions = (1, memory[-1], sign(sum(memory)))
        actual = outcome(t)
        for i, prediction in enumerate(predictions):
            hits[i] += prediction == actual
        memory.append(actual)
    return hits


if __name__ == "__main__":
    tape = [85, 50, 65, 49, 63, 48, 61, 45, 55, 62, 71, 80, 70]
    trades = replay(tape)
    print("quotes:", tape)
    print("trades (quote, action, three prior verified directions):", trades)
    assert trades == [(55, "sell", (-1, -1, -1)), (70, "buy", (1, 1, 1))]
    print("70 outcome forks: next=60 or next=80")
    for next_quote in (60, 80):
        assert replay(tape + [next_quote])[:2] == trades
    rising_with_dips = tape[:9] + [62, 59, 65, 64, 74, 72, 80, 70]
    richer_trades = replay(rising_with_dips)
    print("rally with observed dips:", rising_with_dips[9:])
    print("first repurchase on that path:", richer_trades[1])
    assert richer_trades[1][:2] == (59, "buy")
    reset_trades = replay(rising_with_dips, reset_on_trade=True)
    print("same rally, count afresh after each trade:", reset_trades)
    assert reset_trades == trades
    print("block length | always up / follow last / last-three majority (hits per 96)")
    for length in (1, 2, 3, 4, 8, 16):
        print(length, *score_blocks(length))
