#!/usr/bin/env python3
"""Standalone extraction engine — mirrors extractUnits() from index.html."""

import json
import re
import sys
from collections import defaultdict

# ── Word-number map ──
WORD_NUMS = {
    "one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
    "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
    "eleven": 11, "twelve": 12, "thirteen": 13, "fourteen": 14,
    "fifteen": 15, "sixteen": 16, "seventeen": 17, "eighteen": 18,
    "nineteen": 19, "twenty": 20,
    "twenty-one": 21, "twenty-two": 22, "twenty-three": 23,
    "twenty-four": 24, "twenty-five": 25, "twenty-six": 26,
    "twenty-seven": 27, "twenty-eight": 28,
    "thirty": 30, "forty": 40, "fifty": 50, "sixty": 60,
    "seventy": 70, "eighty": 80, "ninety": 90, "hundred": 100,
}
WORD_PATTERN = "|".join(sorted(WORD_NUMS.keys(), key=lambda x: -len(x)))

# Pattern for compound word-numbers like "one hundred ten"
TENS_ONES = "twenty-eight|twenty-seven|twenty-six|twenty-five|twenty-four|twenty-three|twenty-two|twenty-one|nineteen|eighteen|seventeen|sixteen|fifteen|fourteen|thirteen|twelve|eleven|twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety|ten|nine|eight|seven|six|five|four|three|two|one"
COMPOUND_WORD_NUM_RE = re.compile(
    r'(?:(' + TENS_ONES + r')[\s-]+)?hundred(?:[\s-]+(' + TENS_ONES + r'))?',
    re.IGNORECASE,
)


def parse_compound_word_num(text):
    """Parse a compound word-number like 'one hundred ten' → 110."""
    m = COMPOUND_WORD_NUM_RE.search(text)
    if not m:
        return None
    multiplier = WORD_NUMS.get((m.group(1) or "one").lower(), 1)
    remainder = WORD_NUMS.get((m.group(2) or "").lower(), 0)
    return multiplier * 100 + remainder


UNIT_SANITY_CAP = 1000


def extract_units(desc):
    """Extract estimated housing unit count from permit work_description."""
    if not desc:
        return 0
    s = desc.upper()

    # ── Skip filters ──
    if re.match(r'^(SCAFFOLD|SIGN |CANOPY|AWNING|CRANE|ELEVATOR|FIRE ALARM|MECHANICAL |HVAC|LINE VOLTAGE|HOIST)', s):
        return 0
    if re.match(r'^(INTERIOR DEMOLITION|INTERIOR RENOVATION|INTERIOR ALTERATION|REPAIR |REPLACE |TUCKPOINT)', s):
        return 0
    if re.match(r'^REVIS(?:ION|E)\b', s):
        return 0
    # Revision permits buried after DDS/other prefix (including "REVISION TO FULL BUILDING PERMIT")
    if re.search(r'\bREVISION\s+TO\b.{0,30}\bPERMIT\b', s):
        return 0
    # Foundation-only/phase permits (singular or plural)
    # But NOT references like "(FOUNDATION PERMIT #100978302)" which cite a separate permit
    if re.search(r'\bFOUNDATIONS?\s*(ONLY|PERMIT|PHASE)\b', s) \
       and not re.search(r'\bFULL\s*(BUILDING|PERMIT)\b', s) \
       and not re.search(r'\bFOUNDATION\s+PERMIT\s*#?\s*\d', s):
        return 0
    if re.match(r'^FOUNDATIONS?\b', s):
        return 0
    # Caissons-only permits (early phase — full building permit issued later)
    # Exclude references: "CAISSONS ONLY PERMIT[TED] UNDER <number>" or "PRIOR PERMIT FOR CAISSONS ONLY"
    if re.search(r'\bCAISSONS?\s+ONLY\b', s) \
       and not re.search(r'\bFULL\s*(BUILDING|PERMIT)\b', s) \
       and not re.search(r'\bCAISSONS?\s+ONLY\s+PERMIT(?:TED)?\s+UNDER\s+\d', s) \
       and not re.search(r'PRIOR\s+PERMIT\s+FOR\s+CAISSONS?\s+ONLY\b', s):
        return 0
    # NOTE: DDS phase permits (partial superstructure, foundation+scope) are NOT filtered here
    # because many are the only permits for a project. Cross-year PIN dedup handles double-counting.
    if re.match(r'^(ELECTRICAL|PLUMBING|FIRE ALARM|FIRE SUPPRESSION|SPRINKLER|VENTILATION|HVAC)\b', s):
        return 0
    if re.search(r'\b(ELECTRICAL|PLUMBING|FIRE ALARM|ELEVATOR)\s+(WORK\s+)?FOR\b', s) and not re.search(r'\bERECT\b', s):
        return 0
    if re.search(r'\b(CELL TOWER|ANTENNA|SOLAR)\b', s):
        return 0
    # Parking structures — skip only if no residential content (allows mixed-use buildings)
    if re.search(r'\b(PARKING GARAGE|PARKING STRUCTURE|PARKING DECK)\b', s) \
       and not re.search(r'DWELLING|D\.?\s*U\.?\b|APARTMENT|\bRESIDENTIAL\b|\d+\s*UNIT', s):
        return 0

    # ── Extraction patterns (priority order) ──

    # P1a: X DWELLING UNIT/TOTAL (including parenthesized (X), optional RESIDENTIAL prefix, hyphenated, DWELING misspelling)
    m = re.search(r'\(?(\d+)\)?[\s-]*(?:RESIDENTIAL\s+)?DWELL?ING\s*(?:UNIT|TOTAL)', s)
    if m:
        # Check for "SECTION X" false positive (e.g., "SECTION 504 DWELLING UNITS")
        start = m.start()
        prefix = s[:start]
        if not re.search(r'SECTION\s*$', prefix):
            return int(m.group(1))

    # P1b: X D.U. (including DU'S, D.U.'S, hyphenated N-DU, parenthesized (N) D.U.)
    m = re.search(r'\(?(\d+)\)?[\s-]*D\.?\s*U\.?(?:\s|,|;|\.|\'|$)', s)
    if m:
        return int(m.group(1))

    # P2: X-UNIT(S) BUILDING/RESIDENTIAL/etc. (expanded qualifier list, including parenthesized (X))
    m = re.search(
        r'\(?(\d+)\)?[\s-]*UNITS?\s+(?:BUILDING|RESIDENTIAL|MIXED[\s-]*USE|MASONRY|FRAME|CONDO|BRICK|WOOD'
        r'|MULTI[\s-]*FAMILY|SENIOR|INDEPENDENT|AFFORDABLE|HIGH[\s-]*RISE|LIVE[\s-]*WORK'
        r'|TRANSIT|WORKFORCE|SRO|APARTMENT|TOWNHOME|TOWNHOUSE|SPRINKLERED|MODULAR)',
        s
    )
    if m:
        return int(m.group(1))

    # P2b: X STORY/Y UNIT (slash separator, common in Chicago permits)
    m = re.search(r'\d+[\s-]*STOR(?:Y|IES)\s*/\s*(\d+)\s*(?:UNITS?|D\.?\s*U)', s)
    if m:
        return int(m.group(1))

    # P2c: X UNIT(S), (comma after UNIT — "50 UNIT, 5 STORY RESIDENTIAL", "386 UNITS, PARKING", "(69) UNITS,")
    m = re.search(r'\(?(\d+)\)?[\s-]*UNITS?\s*,', s)
    if m:
        return int(m.group(1))

    # P3: CONTAINING X UNITS/APARTMENTS
    m = re.search(r'CONTAIN(?:ING|S)\s+(\d+)\s+(?:UNIT|APARTMENT|RESIDENTIAL)', s, re.IGNORECASE)
    if m:
        return int(m.group(1))

    # P3b: X TOTAL ... DWELLING UNITS (bedroom breakdown variant)
    m = re.search(r'(\d+)\s+TOTAL\s+(?:(?:ONE|TWO|THREE|FOUR|FIVE|SIX|\d+)[- ]BEDROOM|EFFICIENCY|STUDIO).+?DWELL?ING\s+UNIT', s)
    if m:
        return int(m.group(1))
    # P3c: X TOTAL [RESIDENTIAL] UNITS
    m = re.search(r'(\d+)\s+TOTAL\s+(?:RESIDENTIAL\s+)?UNITS?\b', s)
    if m:
        return int(m.group(1))

    # P4: X-FLAT
    m = re.search(r'(\d+)[\s-]*FLAT', s)
    if m:
        return int(m.group(1))

    # P5: X CONDO UNIT
    m = re.search(r'(\d+)\s*CONDO(?:MINIUM)?\s*UNIT', s)
    if m:
        return int(m.group(1))

    # P6: X [qualifier] APARTMENT (with optional intervening words, including misspellings)
    m = re.search(r'\(?(\d+)\)?\s+(?:(?:RESIDENTIAL|SUPPORTIVE\s+HOUSING)\s+)?APA?RT(?:MENT|EMENT)', s)
    if m:
        return int(m.group(1))

    # P7: X RESIDENTIAL UNIT (including parenthesized (X))
    m = re.search(r'\(?(\d+)\)?\s+RESIDENTIAL\s+UNIT', s)
    if m:
        return int(m.group(1))

    # P8: X TOWNHOUSE/TOWNHOME/ROWHOME
    m = re.search(r'(\d+)\s+(?:TOWN[\s-]*(?:HOUSE|HOME)|ROW[\s-]*HOME)', s)
    if m:
        return int(m.group(1))

    # P8b: X SRO (Single Room Occupancy)
    m = re.search(r'(\d+)\s+SRO\b', s)
    if m:
        return int(m.group(1))

    # P8c: HOSTING (X) ... UNITS (CHA walk-up buildings)
    m = re.search(r'HOSTING\s+\(?(\d+)\)?\s*.{0,60}UNITS?\b', s)
    if m:
        return int(m.group(1))

    # P8d: XU RESIDENTIAL/BUILDING (informal "3U RESIDENTIAL" abbreviation)
    m = re.search(r'\b(\d+)U\s+(?:RESIDENTIAL|BUILDING|MIXED)', s)
    if m:
        return int(m.group(1))

    # P9: X STORY ... Y DWELLING/D.U. (including hyphenated N-DWELLING)
    m = re.search(r'\d+[\s-]+STOR(?:Y|IES).+?(\d+)[\s-]+(?:DWELL?ING|D\.?\s*U\.?(?:\s|,|;|\.|\'|$))', s)
    if m:
        return int(m.group(1))

    # P9b: (X UNITS) — parenthesized unit count
    m = re.search(r'\(\s*(\d+)\s+(?:UNITS?|DWELLING|APARTMENT|D\.?\s*U\.?)\s*\)', s)
    if m:
        return int(m.group(1))

    # P10: Word-number patterns (including "THREE UNIT RESIDENTIAL")
    lower = desc.lower()
    # P10a: Compound word-numbers ("one hundred ten dwelling unit")
    m_compound = re.search(
        r'(?:' + TENS_ONES + r')[\s-]+hundred(?:[\s-]+(?:' + TENS_ONES + r'))?[\s-]+(?:dwelling|d\.?\s*u|flat|units?)',
        lower,
    )
    if m_compound:
        n = parse_compound_word_num(m_compound.group(0))
        if n:
            return n
    # P10b: Simple word-numbers ("three unit", "six dwelling")
    wre = re.compile(r'(' + WORD_PATTERN + r')\s*[-\s]?(?:dwelling|d\.?\s*u|flat|units?)', re.IGNORECASE)
    m = wre.search(lower)
    if m:
        n = WORD_NUMS.get(m.group(1).lower())
        if n:
            return n

    # P11: DUPLEX = 2 units
    if re.search(r'\bDUPLEX\b', s):
        return 2

    # P12: Single family / single dwelling
    if re.search(r'(?:SINGLE[\s-]*FAMILY|S\.?\s*F\.?\s*R\.?|SINGLE\s+DETACHED|SINGLE[\s-]*DWELLING|1[\s-]*FAMILY|ONE[\s-]*FAMILY)', s):
        return 1

    # P13: Fallback ERECT/CONSTRUCT/BUILD ... RESIDENCE/HOME/HOUSE
    if re.search(r'(?:ERECT|CONSTRUCT|BUILD)\b.*?(?:RESIDENTIAL\s+BUILDING|RESIDENCE|HOME|HOUSE)\b', s) \
       and not re.search(r'\d+\s*(?:DWELLING|D\.?\s*U|UNIT|APARTMENT|FLAT|CONDO)', s):
        return 1

    # P14: PROPOSED X DWELLING/D.U.
    m = re.search(r'PROPOSED.*?(\d+)\s*(?:DWELL?ING|D\.?\s*U)', s)
    if m:
        return int(m.group(1))

    # P14b: Bare N-DWELLING (no UNIT suffix, e.g., "2-DWELLING BRICK/FRAME RESIDENCE")
    m = re.search(r'(\d+)[\s-]+DWELL?ING\b(?!\s*(?:UNIT|TOTAL))', s)
    if m and int(m.group(1)) > 1:
        return int(m.group(1))

    # P15: Bare X UNITS (low priority fallback — safe because sub-permit skip filters already ran)
    m = re.search(r'(\d+)\s+UNITS?\b', s)
    if m and int(m.group(1)) > 1:
        return int(m.group(1))

    # P16: ADU / Coach House / Accessory Dwelling Unit / Additional Dwelling Unit = 1 unit
    if re.search(r'\b(?:ADU|COACH\s*HOUSE|ACCESSORY\s*DWELLING|ADDITIONAL\s*DWELLING\s*UNIT)\b', s):
        return 1

    # P17: Bare "DWELLING UNIT" (singular, no preceding number) = 1 unit
    if re.search(r'\bDWELLING\s+UNIT\b', s) and not re.search(r'\bDWELLING\s+UNITS\b', s):
        return 1

    return 0


def normalize_pin(pin_str):
    """Normalize a PIN string for consistent dedup: strip whitespace, sort multi-PINs."""
    if not pin_str:
        return ""
    # Remove all whitespace and normalize separators
    pin_str = re.sub(r'\s+', '', pin_str)
    # Split on common separators (|, ;, ,) sort, and rejoin
    parts = re.split(r'[|;,]', pin_str)
    parts = sorted(p for p in parts if p)
    return "|".join(parts)


def deduplicate_by_pin(permits_list):
    """Dedup by PIN in two passes: within each year, then across years.

    Within-year: same PIN keeps the permit with the highest unit count.
    Cross-year: same PIN keeps only the LATEST year's permit (matching
    Vance's approach of crediting projects when the main permit is issued).
    """
    from datetime import datetime

    # Attach year to each permit
    for p in permits_list:
        issue = p.get("issue_date", "")
        try:
            p["_year"] = datetime.fromisoformat(issue.replace("Z", "+00:00")).year
        except (ValueError, AttributeError):
            p["_year"] = 0

    # Pass 1: Dedup within each year
    by_year = defaultdict(list)
    for p in permits_list:
        by_year[p["_year"]].append(p)

    year_deduped = []
    for yr, year_permits in by_year.items():
        m = {}
        counter = 0
        for p in year_permits:
            pin = normalize_pin(p.get("pin_list") or p.get("pin1") or p.get("pin") or "")
            addr = f"{p.get('street_number', '')}_{p.get('street_direction', '')}_{p.get('street_name', '')}".strip()
            key = pin or addr
            if not key or key == "__":
                key = f"_nk_{counter}"
                counter += 1
                m[key] = p
                continue
            existing = m.get(key)
            if not existing or p.get("_units", 0) > existing.get("_units", 0):
                m[key] = p
        year_deduped.extend(m.values())

    return year_deduped


def run_extraction(year):
    """Run extraction on cached data for a given year (no cross-year dedup)."""
    return run_extraction_multi([year])[year]


def run_extraction_multi(years):
    """Run extraction across multiple years with cross-year dedup."""
    all_raw = []
    raw_counts = {}

    for year in years:
        with open(f"data/permits_{year}.json") as f:
            raw = json.load(f)
        raw_counts[year] = len(raw)
        all_raw.extend(raw)

    # Build permit number → raw description map for cross-permit lookup
    permit_map = {}
    for p in all_raw:
        permit_map[p.get("permit_", "")] = p

    for p in all_raw:
        u = extract_units(p.get("work_description", ""))
        if u > UNIT_SANITY_CAP:
            u = 0
        p["_units"] = u
        p["_ward"] = int(p.get("ward") or 0)

    # Cross-permit unit inheritance: full building permits with 0 units that
    # reference prior caissons/foundation permits can inherit the unit count
    # (excludes revision permits which reference existing permits for modifications)
    for p in all_raw:
        if p["_units"] == 0:
            desc = (p.get("work_description") or "").upper()
            if not re.search(r'\bFULL\s*(BUILDING|PERMIT)\b', desc):
                continue
            if re.search(r'\bREVIS', desc):
                continue
            # Find referenced permit numbers
            refs = re.findall(r'(?:PERMIT|UNDER)\s*#?\s*(\d{9})', desc)
            for ref_num in refs:
                ref_permit = permit_map.get(ref_num)
                if ref_permit:
                    ref_desc = (ref_permit.get("work_description") or "").upper()
                    # Extract units from referenced permit ignoring skip filters
                    m = re.search(r'(\d+)\s*(?:RESIDENTIAL\s+)?DWELLING\s*UNIT', ref_desc)
                    if not m:
                        m = re.search(r'(\d+)\s*D\.?\s*U\.?(?:\s|,|;|\.|\'|$)', ref_desc)
                    if not m:
                        m = re.search(r'\(\s*(\d+)\s+(?:UNITS?|DWELLING|APARTMENT)\s*\)', ref_desc)
                    if not m:
                        m = re.search(r'(\d+)\s+(?:UNITS?|APARTMENTS?)\b', ref_desc)
                    if m:
                        inherited = int(m.group(1))
                        if 0 < inherited <= UNIT_SANITY_CAP:
                            p["_units"] = inherited
                            break

    # Dedup across all years (cross-year dedup for same PIN)
    deduped = deduplicate_by_pin(all_raw)

    # Split results back by year
    from datetime import datetime
    results = {}
    for year in years:
        year_int = int(year)
        year_permits = [p for p in deduped if p.get("_year") == year_int]

        ward_totals = defaultdict(lambda: {"permits": 0, "units": 0})
        total_units = 0
        for p in year_permits:
            w = p.get("_ward", 0)
            ward_totals[w]["permits"] += 1
            ward_totals[w]["units"] += p["_units"]
            total_units += p["_units"]

        results[year] = {
            "raw_count": raw_counts[year],
            "deduped_count": len(year_permits),
            "total_units": total_units,
            "ward_totals": dict(ward_totals),
            "deduped": year_permits,
        }

    return results


if __name__ == "__main__":
    year = sys.argv[1] if len(sys.argv) > 1 else "2022"
    result = run_extraction(year)
    print(f"\n{year}: {result['deduped_count']} permits (from {result['raw_count']} raw), {result['total_units']} est. units\n")
    print("Ward | Permits | Est. Units")
    print("-----|---------|----------")
    for w, d in sorted(result["ward_totals"].items(), key=lambda x: -x[1]["units"]):
        print(f"  {str(w):>2} |   {d['permits']:>5} | {d['units']:>10}")
