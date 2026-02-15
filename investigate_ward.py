#!/usr/bin/env python3
"""Investigate permits in a specific ward that return 0 units."""

import json
import sys
import os

os.chdir(os.path.dirname(os.path.abspath(__file__)))

from extract import extract_units, deduplicate_by_pin, UNIT_SANITY_CAP


def investigate(ward, year, show_all=False):
    with open(f"data/permits_{year}.json") as f:
        raw = json.load(f)

    # Apply extraction
    for p in raw:
        u = extract_units(p.get("work_description", ""))
        if u > UNIT_SANITY_CAP:
            u = 0
        p["_units"] = u
        p["_ward"] = int(p.get("ward") or 0)

    # Dedup
    deduped = deduplicate_by_pin(raw)

    # Filter to ward
    ward_permits = [p for p in deduped if p["_ward"] == int(ward)]
    missed = [p for p in ward_permits if p["_units"] == 0]
    matched = [p for p in ward_permits if p["_units"] > 0]

    total_units = sum(p["_units"] for p in ward_permits)
    print(f"\nWard {ward}, {year}:")
    print(f"  {len(ward_permits)} deduped permits, {total_units} extracted units")
    print(f"  {len(matched)} with units, {len(missed)} with 0 units\n")

    if show_all:
        print("=== ALL PERMITS WITH UNITS ===\n")
        for p in sorted(matched, key=lambda x: -x["_units"]):
            desc = (p.get("work_description") or "")[:200]
            print(f"  UNITS: {p['_units']}")
            print(f"  PERMIT: {p.get('permit_', 'N/A')}")
            print(f"  DESC:   {desc}")
            addr = f"{p.get('street_number', '')} {p.get('street_direction', '')} {p.get('street_name', '')}"
            print(f"  ADDR:   {addr}")
            print()

    print("=== PERMITS WITH 0 EXTRACTED UNITS ===\n")
    for p in missed:
        desc = (p.get("work_description") or "")[:300]
        print(f"  PERMIT: {p.get('permit_', 'N/A')}")
        print(f"  DESC:   {desc}")
        addr = f"{p.get('street_number', '')} {p.get('street_direction', '')} {p.get('street_name', '')}"
        print(f"  ADDR:   {addr}")
        pin = p.get("pin_list") or p.get("pin1") or p.get("pin") or "N/A"
        print(f"  PIN:    {pin}")
        print()


if __name__ == "__main__":
    ward = sys.argv[1] if len(sys.argv) > 1 else "27"
    year = sys.argv[2] if len(sys.argv) > 2 else "2022"
    show_all = "--all" in sys.argv
    investigate(ward, year, show_all)
