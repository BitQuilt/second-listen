"""Holds slice/envelope.py to canonical JSON as BitQuilt's own core writes it: each case is a value as plain JSON
and the canonical text the core gave for it, numbers at the edges of how JavaScript writes them among them, and a
body is held to its name only where it is the body named.

    python3 slice/envelope_test.py
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import envelope  # noqa: E402

# Written by the core's `canonical` (packages/core/src/canonical.ts in BitQuilt's repository), 14 December 2026.
CASES = [
    ('0', '0'),
    ('0', '0'),
    ('1', '1'),
    ('-1', '-1'),
    ('303', '303'),
    ('0.00001', '0.00001'),
    ('0.05', '0.05'),
    ('0.000001', '0.000001'),
    ('1e-7', '1e-7'),
    ('1.5e-7', '1.5e-7'),
    ('123.456', '123.456'),
    ('0.1', '0.1'),
    ('1', '1'),
    ('100', '100'),
    ('1e+21', '1e+21'),
    ('100000000000000000000', '100000000000000000000'),
    ('123456789012345680000', '123456789012345680000'),
    ('1.5e+25', '1.5e+25'),
    ('5e-324', '5e-324'),
    ('1.7976931348623157e+308', '1.7976931348623157e+308'),
    ('-0.000001', '-0.000001'),
    ('-2.5', '-2.5'),
    ('9007199254740991', '9007199254740991'),
    ('0.30000000000000004', '0.30000000000000004'),
    ('1926.27', '1926.27'),
    ('1023', '1023'),
    ('57523.80299768518', '57523.80299768518'),
    ('-3.21698', '-3.21698'),
    ('9007199254740992', '9007199254740992'),
    ('4.35', '4.35'),
    ('0.00001', '0.00001'),
    ('12000', '12000'),
    ('""', '""'),
    ('"plain"', '"plain"'),
    ('"a \\"quote\\" and a \\\\ slash"', '"a \\"quote\\" and a \\\\ slash"'),
    ('"line\\nbreak\\ttab\\r"', '"line\\nbreak\\ttab\\r"'),
    ('"\\u0001\\u001f\x7f"', '"\\u0001\\u001f\x7f"'),
    ('"\xe9 \xfc \u4e2d\u6587 \u2028 \U0001f600"', '"\xe9 \xfc \u4e2d\u6587 \u2028 \U0001f600"'),
    ('"/slash"', '"/slash"'),
    ('"<tag> & more"', '"<tag> & more"'),
    ('null', 'null'),
    ('true', 'true'),
    ('false', 'false'),
    ('[]', '[]'),
    ('{}', '{}'),
    ('[1,"a",null,[2.5,{"b":1,"a":2}]]', '[1,"a",null,[2.5,{"a":2,"b":1}]]'),
    ('{"1":7,"b":1,"a":2,"\xe9":3,"Z":4,"aa":5,"":6}', '{"":6,"1":7,"Z":4,"a":2,"aa":5,"b":1,"\xe9":3}'),
    ('{"\U0001f600":8,"\ufb01":9,"z":1}', '{"z":1,"\U0001f600":8,"\ufb01":9}'),
    ('{"settings":{"lease_h":2,"budget":303},"schema":{"tolerance":0.00001}}',
     '{"schema":{"tolerance":0.00001},"settings":{"budget":303,"lease_h":2}}'),
]


def main():
    wrong = 0
    for plain, wanted in CASES:
        got = envelope.canonical(json.loads(plain))
        if got != wanted:
            wrong += 1
            print(f"{plain}: wanted {wanted}, got {got}")
    body = {"title": "a problem", "owner": "0x" + "ab" * 20, "settings": {"lease_h": 2, "tolerance": 1e-05}}
    name = envelope.named(body)
    other = {**body, "owner": "0x" + "cd" * 20}
    held = envelope.held({"problem": body}, name) == body
    refused = envelope.held({"problem": other}, name) is None and envelope.held({}, name) is None
    print(json.dumps({"cases": len(CASES), "wrong": wrong, "held": held, "another_owner_refused": refused}))
    return 0 if not wrong and held and refused else 1


if __name__ == "__main__":
    sys.exit(main())
