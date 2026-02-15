#!/usr/bin/env python3
"""Run regression tests for extractUnits()."""

import json
import os
import sys

os.chdir(os.path.dirname(os.path.abspath(__file__)))

from extract import extract_units

with open("tests.json") as f:
    tests = json.load(f)

passed = 0
failed = 0
failures = []

for t in tests:
    result = extract_units(t["description"])
    expected = t["expected_units"]
    if result == expected:
        passed += 1
    else:
        failed += 1
        failures.append(t)
        print(f'FAIL: "{t["description"][:70]}..." → {result} (expected {expected}) [{t["notes"]}]')

print(f"\n{passed} passed, {failed} failed out of {len(tests)} tests")

if failed:
    sys.exit(1)
