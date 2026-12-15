"""A problem's envelope, held to the hash that names the problem.

A problem on Quilt is named by the SHA-256 of its envelope's body in canonical JSON (RFC 8785): keys in order, no
spaces, numbers as JavaScript writes them. So an envelope whose body hashes to the problem's name is that problem's,
whichever tracker served it, and what it says of its owner and of the data it carries is the problem's own word.
The loop reads both from it: the owner as a key's address, where Quilt hands a piece with the owner's name once the
key has taken one, and the hash of the cadences the problem carries.

    python3 slice/envelope.py <tracker> <problem>     prints the owner and whether the envelope is the problem's
"""
import hashlib
import json
import sys
import urllib.request


def number(x):
    """A number as JavaScript writes it, which canonical JSON takes: 0.00001 and 1e-7, and no point on a whole one."""
    if isinstance(x, int) and abs(x) < 2 ** 53:
        return str(x)
    x = float(x)
    if x != x or x in (float("inf"), float("-inf")):
        raise ValueError("not a finite number")
    if x == 0:
        return "0"
    if x == int(x) and abs(x) < 2 ** 53:
        return str(int(x))
    shortest = repr(x)
    sign, shortest = ("-", shortest[1:]) if shortest[0] == "-" else ("", shortest)
    mantissa, _, exponent = shortest.partition("e")
    whole, _, fraction = mantissa.partition(".")
    written = whole + fraction
    digits = written.lstrip("0")
    # The value is 0.<digits> times ten to the n.
    n = len(whole) - (len(written) - len(digits)) + (int(exponent) if exponent else 0)
    digits = digits.rstrip("0")
    k = len(digits)
    if k <= n <= 21:
        return sign + digits + "0" * (n - k)
    if 0 < n <= 21:
        return sign + digits[:n] + "." + digits[n:]
    if -6 < n <= 0:
        return sign + "0." + "0" * -n + digits
    e = n - 1
    return sign + digits[0] + ("." + digits[1:] if k > 1 else "") + "e" + ("+" if e >= 0 else "-") + str(abs(e))


def canonical(value):
    """A value in canonical JSON, as text."""
    if value is None:
        return "null"
    if value is True:
        return "true"
    if value is False:
        return "false"
    if isinstance(value, (int, float)):
        return number(value)
    if isinstance(value, str):
        return json.dumps(value, ensure_ascii=False)
    if isinstance(value, (list, tuple)):
        return "[" + ",".join(canonical(v) for v in value) + "]"
    if isinstance(value, dict):
        # Keys in the order of their UTF-16 code units, as RFC 8785 sorts them.
        keys = sorted(value, key=lambda k: k.encode("utf-16-be"))
        return "{" + ",".join(json.dumps(k, ensure_ascii=False) + ":" + canonical(value[k]) for k in keys) + "}"
    raise TypeError(f"a {type(value).__name__} is not JSON")


def named(body):
    """The name a problem's body has: the hash of its canonical JSON."""
    return "sha256:" + hashlib.sha256(canonical(body).encode("utf-8")).hexdigest()


def held(served, problem):
    """The body of an envelope as served, where it hashes to the problem's name; None where it does not."""
    try:
        body = served["problem"]
        return body if named(body) == problem else None
    except (KeyError, TypeError, ValueError, UnicodeError):
        return None


def read(base, problem, context=None, timeout=30):
    """A problem's body from one tracker, held to the problem's name; None where the tracker gives no such thing."""
    try:
        with urllib.request.urlopen(f"{base.rstrip('/')}/p/{problem}", timeout=timeout, context=context) as r:
            return held(json.loads(r.read()), problem)
    except (OSError, ValueError):
        return None


if __name__ == "__main__":
    import os

    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import fetch

    body = read(sys.argv[1], sys.argv[2], context=fetch.trusted())
    print(json.dumps({"problem": sys.argv[2], "held": body is not None, "owner": (body or {}).get("owner")}))
    sys.exit(0 if body else 1)
