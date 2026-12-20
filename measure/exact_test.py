"""Holds measure/exact.py's intervals to values known another way: python3 measure/exact_test.py

Prints one line of JSON and exits non-zero where a value differs. The shares are the ones the review of 19 December
2026 printed with another library, and the ends with nothing or everything found are worked by hand:
0 of n has the high end 1 - 0.025^(1/n). The rates are the Poisson ends for 0, where the high end is -ln 0.025, and
for 1 and 10 as the tables give them.
"""
import json
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import exact  # noqa: E402

SHARES = {(3, 3): (0.292, 1.0), (0, 3): (0.0, 0.708), (6, 6): (0.541, 1.0), (0, 6): (0.0, 0.459),
          (4, 10): (0.122, 0.738), (10, 10): (0.692, 1.0), (0, 10): (0.0, 0.308), (3, 6): (0.118, 0.882)}
RATES = {0: (0.0, 3.689), 1: (0.0253, 5.572), 10: (4.795, 18.39)}


def main():
    wrong = []
    for (k, n), (low, high) in SHARES.items():
        got = exact.interval(k, n)
        if abs(got[0] - low) > 0.0006 or abs(got[1] - high) > 0.0006:
            wrong.append({"share": [k, n], "got": got, "wanted": [low, high]})
    for n in (3, 20, 240):
        by_hand = 1.0 - 0.025 ** (1.0 / n)
        if abs(exact.interval(0, n)[1] - by_hand) > 0.0001 or abs(exact.interval(n, n)[0] - (1.0 - by_hand)) > 0.0001:
            wrong.append({"share": [0, n], "got": exact.interval(0, n), "by_hand": by_hand})
    for k, (low, high) in RATES.items():
        got = exact.rate(k, 1)
        if abs(got[0] - low) > 0.002 * max(1.0, low) or abs(got[1] - high) > 0.002 * high:
            wrong.append({"rate": k, "got": got, "wanted": [low, high]})
    if abs(exact.rate(0, 40)[1] - -math.log(0.025) / 40.0) > 0.0001:
        wrong.append({"rate": [0, 40], "got": exact.rate(0, 40)})
    big = exact.rate(54204, 40)
    if not big[0] < 54204 / 40.0 < big[1] or abs(big[1] - big[0]) * 40.0 > 4.2 * math.sqrt(54204.0):
        wrong.append({"rate": [54204, 40], "got": big})
    print(json.dumps({"test": "measure/exact", "shares": len(SHARES) + 3, "rates": len(RATES) + 2,
                      "said": exact.said(6, 6), "wrong": wrong, "ok": not wrong}))
    return 0 if not wrong else 1


if __name__ == "__main__":
    sys.exit(main())
