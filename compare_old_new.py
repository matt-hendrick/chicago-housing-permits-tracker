#!/usr/bin/env python3
"""Compare original extractUnits vs improved version to find exactly what changed."""

import json
import re
import os

os.chdir(os.path.dirname(os.path.abspath(__file__)))

# ── ORIGINAL extractUnits (from the pre-change index.html) ──
WORD_NUMS_ORIG = {
    'one': 1, 'two': 2, 'three': 3, 'four': 4, 'five': 5,
    'six': 6, 'seven': 7, 'eight': 8, 'nine': 9, 'ten': 10,
    'eleven': 11, 'twelve': 12, 'thirteen': 13, 'fourteen': 14,
    'fifteen': 15, 'sixteen': 16, 'seventeen': 17, 'eighteen': 18,
    'nineteen': 19, 'twenty': 20,
    'twenty-one': 21, 'twenty-two': 22, 'twenty-three': 23,
    'twenty-four': 24, 'twenty-five': 25, 'twenty-six': 26,
    'twenty-seven': 27, 'twenty-eight': 28,
    'thirty': 30, 'forty': 40, 'fifty': 50, 'sixty': 60,
    'seventy': 70, 'eighty': 80, 'ninety': 90, 'hundred': 100,
}
WORD_PATTERN_ORIG = '|'.join(sorted(WORD_NUMS_ORIG.keys(), key=lambda x: -len(x)))


def extract_units_original(desc):
    if not desc:
        return 0
    s = desc.upper()
    if re.match(r'^(SCAFFOLD|SIGN |CANOPY|AWNING|CRANE|ELEVATOR|FIRE ALARM|MECHANICAL |HVAC|LINE VOLTAGE|HOIST)', s):
        return 0
    if re.match(r'^(INTERIOR DEMOLITION|INTERIOR RENOVATION|INTERIOR ALTERATION|REPAIR |REPLACE |TUCKPOINT)', s):
        return 0
    if re.match(r'^REVISION\b', s):
        return 0
    if re.search(r'\bFOUNDATION\s*(ONLY|PERMIT|PHASE)\b', s) and not re.search(r'\bFULL\s*(BUILDING|PERMIT)\b', s):
        return 0
    if re.match(r'^FOUNDATION\b', s):
        return 0
    if re.match(r'^(ELECTRICAL|PLUMBING|FIRE ALARM|FIRE SUPPRESSION|SPRINKLER|VENTILATION|HVAC)\b', s):
        return 0
    if re.search(r'\b(ELECTRICAL|PLUMBING|FIRE ALARM|ELEVATOR)\s+(WORK\s+)?FOR\b', s) and not re.search(r'\bERECT\b', s):
        return 0
    if re.search(r'\b(PARKING GARAGE|PARKING STRUCTURE|PARKING DECK|CELL TOWER|ANTENNA|SOLAR)\b', s):
        return 0

    m = re.search(r'(\d+)\s*DWELLING\s*UNIT', s)
    if m:
        return int(m.group(1))
    m = re.search(r'(\d+)\s*D\.?\s*U\.?(?:\s|,|;|\.|$)', s)
    if m:
        return int(m.group(1))
    m = re.search(r'(\d+)[\s-]*UNIT\s+(?:BUILDING|RESIDENTIAL|MIXED[\s-]*USE|MASONRY|FRAME|CONDO|BRICK|WOOD)', s)
    if m:
        return int(m.group(1))
    m = re.search(r'CONTAIN(?:ING|S)\s+(\d+)\s+(?:UNIT|APARTMENT|RESIDENTIAL)', s, re.IGNORECASE)
    if m:
        return int(m.group(1))
    m = re.search(r'(\d+)[\s-]*FLAT', s)
    if m:
        return int(m.group(1))
    m = re.search(r'(\d+)\s*CONDO(?:MINIUM)?\s*UNIT', s)
    if m:
        return int(m.group(1))
    m = re.search(r'(\d+)\s+APARTMENT', s)
    if m:
        return int(m.group(1))
    m = re.search(r'(\d+)\s+RESIDENTIAL\s+UNIT', s)
    if m:
        return int(m.group(1))
    m = re.search(r'(\d+)\s+(?:TOWN[\s-]*(?:HOUSE|HOME)|ROW[\s-]*HOME)', s)
    if m:
        return int(m.group(1))
    m = re.search(r'\d+\s+STOR(?:Y|IES).+?(\d+)\s+(?:DWELLING|D\.?\s*U\.?(?:\s|,|;|\.|$))', s)
    if m:
        return int(m.group(1))
    lower = desc.lower()
    wre = re.compile(r'(' + WORD_PATTERN_ORIG + r')\s*[-\s]?(?:dwelling|d\.?\s*u|flat)', re.IGNORECASE)
    m = wre.search(lower)
    if m:
        n = WORD_NUMS_ORIG.get(m.group(1).lower())
        if n:
            return n
    if re.search(r'(?:SINGLE[\s-]*FAMILY|S\.?\s*F\.?\s*R\.?|SINGLE\s+DETACHED|1[\s-]*FAMILY|ONE[\s-]*FAMILY)', s):
        return 1
    if re.search(r'(?:ERECT|CONSTRUCT|BUILD)\b.*?(?:RESIDENTIAL\s+BUILDING|RESIDENCE|HOME|HOUSE)\b', s) \
       and not re.search(r'\d+\s*(?:DWELLING|D\.?\s*U|UNIT|APARTMENT|FLAT|CONDO)', s):
        return 1
    m = re.search(r'PROPOSED.*?(\d+)\s*(?:DWELLING|D\.?\s*U)', s)
    if m:
        return int(m.group(1))
    return 0


# ── NEW extractUnits ──
from extract import extract_units as extract_units_new

UNIT_SANITY_CAP = 1000

for year in ['2022', '2023', '2024']:
    with open(f'data/permits_{year}.json') as f:
        data = json.load(f)
    old_total = 0
    new_total = 0
    diffs_up = []
    diffs_down = []
    for p in data:
        desc = p.get('work_description', '')
        old = extract_units_original(desc)
        new = extract_units_new(desc)
        if old > UNIT_SANITY_CAP:
            old = 0
        if new > UNIT_SANITY_CAP:
            new = 0
        old_total += old
        new_total += new
        if old != new:
            entry = (new - old, old, new, p.get('ward', '?'), desc[:160])
            if new > old:
                diffs_up.append(entry)
            else:
                diffs_down.append(entry)

    print(f'=== {year}: old_raw={old_total}, new_raw={new_total}, diff={new_total - old_total:+d} ===')
    diffs_up.sort(key=lambda x: -x[0])
    diffs_down.sort(key=lambda x: x[0])

    up_units = sum(d[0] for d in diffs_up)
    down_units = sum(d[0] for d in diffs_down)
    print(f'  {len(diffs_up)} permits increased ({up_units:+d} units), {len(diffs_down)} decreased ({down_units:+d} units)')

    print(f'\n  Top increases:')
    for delta, old, new, ward, desc in diffs_up[:15]:
        print(f'    W{ward:>2} | {old:>4} -> {new:>4} ({delta:+4d}) | {desc}')

    if diffs_down:
        print(f'\n  Top decreases:')
        for delta, old, new, ward, desc in diffs_down[:10]:
            print(f'    W{ward:>2} | {old:>4} -> {new:>4} ({delta:+4d}) | {desc}')
    print()
