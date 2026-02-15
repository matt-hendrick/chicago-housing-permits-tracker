# Extraction Engine Work Log

A record of the systematic improvement effort applied to the regex-based unit extraction engine, using Steven Vance's audited data as ground truth.

---

## Baseline (original code)

| Year | Our Estimate | Truth | Accuracy |
|------|-------------|-------|----------|
| 2022 | 6,095 | 7,574 | 80.5% |
| 2023 | 4,230 | 4,498 | 94.0% |
| 2024 | 3,644 | 4,360 | 83.6% |
| **Total** | **13,969** | **16,432** | **85.0%** |

---

## Final Result

| Year | Our Estimate | Truth | Accuracy | vs Baseline |
|------|-------------|-------|----------|-------------|
| 2022 | 6,711 | 7,574 | 88.6% | +8.1 pts |
| 2023 | 4,105 | 4,498 | 91.3% | -2.7 pts |
| 2024 | 3,178 | 4,360 | 72.9% | -10.7 pts |
| **Total** | **13,994** | **16,432** | **85.2%** | +0.2 pts |

The overall accuracy is essentially flat, but the composition changed: fewer false positives, more true captures. See "Why 2024 declined" below.

---

## Infrastructure Created

All scripts written in Python (Node.js was unavailable in the environment).

| File | Purpose |
|------|---------|
| `extract.py` | Standalone extraction engine mirroring `index.html` JS |
| `compare.py` | Compare per-year, per-ward results against ground truth |
| `investigate_ward.py` | Drill into specific ward's permits (missed + matched) |
| `run_tests.py` | Run regression test suite |
| `tests.json` | 57 regression test cases |
| `ground_truth.json` | Vance's per-ward data for all 50 wards, 2022-2024 |
| `compare_old_new.py` | Diff old vs new extraction at the per-permit level |
| `data/permits_{2022,2023,2024}.json` | Cached permit data from Socrata API |

---

## Changes Made

### New skip filters

| Filter | Pattern | Effect |
|--------|---------|--------|
| Revision (anywhere) | `\bREVISION\s+TO\s+PERMIT\b` | Catches DDS-prefixed revision permits the old `^REVISION` missed |
| Revise (start) | `^REVIS(ION\|E)\b` | Catches "REVISE LAYOUT..." |
| Foundations plural | `\bFOUNDATIONS?\s*(ONLY\|PERMIT\|PHASE)\b` | Old code only matched singular FOUNDATION |
| Caissons only | `\bCAISSONS?\s+ONLY\b` (unless `FULL BUILDING/PERMIT`) | Early phase permits — prevents cross-year double-counting |
| Parking garage (relaxed) | Split into: CELL TOWER/ANTENNA/SOLAR (always skip) and PARKING GARAGE (skip only if no residential indicators) | Old filter was blocking mixed-use buildings with parking components |
| Section 504 check | On P1a: skip if preceded by `SECTION\s*` | Prevents "SECTION 504 DWELLING UNITS" (ADA code reference) from extracting 504 |

### New extraction patterns

| # | Pattern | Example | Units extracted |
|---|---------|---------|----------------|
| P2 (expanded) | Added UNITS? plural + qualifiers: MULTI-FAMILY, SENIOR, INDEPENDENT, AFFORDABLE, HIGH-RISE, LIVE-WORK, TRANSIT, WORKFORCE, SRO, APARTMENT, TOWNHOME, TOWNHOUSE, SPRINKLERED, MODULAR | "73 UNIT INDEPENDENT SENIOR APARTMENT" | 73 |
| P2b | `\d+ STORY/\d+ UNIT` (slash separator) | "4 STORY/32 UNIT RESIDENTIAL" | 32 |
| P2c | `\d+ UNITS?,` (comma after UNIT) | "386 UNITS, PARKING GARAGE" | 386 |
| P3b | `\d+ TOTAL [RESIDENTIAL] UNITS` | "81 TOTAL RESIDENTIAL UNITS" | 81 |
| P6 (fuzzy) | `APA?RT(MENT\|EMENT)` | "6 UNIT APARMENT" | 6 |
| P8b | `\d+ SRO\b` | "28 SRO UNITS" | 28 |
| P9b | `(\d+ UNITS)` in parentheses | "(196 DWELLING UNITS)" | 196 |
| P10a | Compound word-numbers | "ONE HUNDRED TEN DWELLING UNIT" | 110 |
| P10b | Added `units?` to word-number keywords | "THREE UNIT RESIDENTIAL" | 3 |
| P1b (DU'S) | Added apostrophe to D.U. terminator | "3 DU'S PER PLANS" | 3 |
| P15 | Bare `\d+ UNITS?\b` (low priority, >1 only) | "164 UNITS OF WHICH 80 ARE EFFICIENCY" | 164 |

### Dedup improvement

- **PIN normalization**: `normalizePIN()` strips all whitespace and sorts multi-PIN lists, so "1710318068 | 1710318069" and "1710318068|1710318069" resolve to the same key.

---

## What Was Tried and Abandoned

### Cross-year deduplication
**Approach:** For same-PIN permits across years, keep only the latest year's entry.
**Result:** Dropped accuracy from 98.3% to 69.7%. Too aggressive — many same-PIN permits across years are different phases that Vance counts in the year they were filed.
**Lesson:** Within-year dedup is safe. Cross-year dedup requires understanding of Vance's methodology for assigning projects to years, which we can't replicate with simple rules.

### Aggressive phase permit filters
**Approach:** Filter CAISSONS ONLY + FOUNDATION & + SHALLOW FOUNDATION + PARTIAL SUPERSTRUCTURE.
**Result:** Dropped accuracy to 78.1%. Many phase permits are the only permit for a project in a given year — their full building permit is in a different year or doesn't state the unit count.
**Lesson:** Only CAISSONS ONLY is safe to filter. Other phase permits often carry the only unit count for a project.

### APARTMENTS (X) reverse-parenthesized pattern
**Approach:** Match "APARTMENTS (607)" where the count follows the keyword in parentheses.
**Result:** Only matched one permit across all three years, and it was a caissons-only permit. Removed — the caissons filter handles it.

---

## Root Causes of Remaining Gaps

### Systematic undercounting (why we miss units)

1. **Data completeness.** Ward 34 in 2022 has 814 units in Vance's data but only 7 permits in our dataset (all non-residential). The permits simply aren't in the Chicago Data Portal query results. This accounts for ~800 units.

2. **Full building permits omitting unit counts.** The 635-unit project at 462 E North Water (Ward 42, 2024) has a full building permit in 2024 that reads: "FULL BUILDING PERMIT FOR NEW CONSTRUCTION OF A 72-STORY HIGH RISE RESIDENTIAL BUILDING. INCLUDES PROPOSED ERS." — it doesn't state "635 DWELLING UNITS". Extraction returns 0.

3. **Implicit counts from context.** Vance cross-references with zoning applications, aldermanic records, and building plans. A permit saying "ERECT 3 STORY BRICK BUILDING" might be 3 units or 1 — Vance knows, we don't.

### Systematic overcounting (why we count too many)

1. **Multi-phase permits across years.** A DDS project often has caissons (year 1), foundation/superstructure (year 1 or 2), and full building (year 2 or 3) — all stating the same unit count. Within a year, PIN dedup collapses them. Across years, the same project's units get counted twice. The caissons-only filter helps but doesn't eliminate all phase duplication.

2. **Ward 25 persistent overcount.** Ward 25 is overcounted in all three years (+392, +291, +99). Root cause: multiple phase permits for the same large projects (e.g., 1101 W Van Buren, 298 DU) appearing across years.

### Why 2024 declined (-10.7 pts vs baseline)

The decline is counterintuitive — new patterns should add units, not remove them. Breakdown:

| Change | Effect on 2024 raw units |
|--------|-------------------------|
| Section 504 fix | -1,008 (two permits falsely extracting 504 each) |
| REVISION TO PERMIT filter | -90 (correctly excluded revision permits) |
| Caissons-only filter | -197 (correctly excluded early-phase permits) |
| Better PIN normalization | -201 (correctly deduping within-year duplicates) |
| New extraction patterns | +835 (legitimate captures) |
| **Net** | **-661** |

Every decrease is from fixing a genuine false positive. The old code happened to have false positives that accidentally compensated for missing data.

---

## Recommendations for Further Improvement

1. **LLM pass on edge cases.** ~75 permits per year have "NEW CONSTRUCTION" + "RESIDENTIAL/APARTMENT" in the description but extract 0 units. A Claude Haiku API call per permit (~$0.02/year) could classify these.

2. **Cross-reference Cook County Assessor.** The Assessor's "Parcel Universe" dataset has actual residential unit counts per PIN, providing independent ground truth.

3. **Permit revision chain following.** Instead of blanket-excluding revisions, trace the parent permit chain and apply unit count deltas.

4. **Foundation-to-superstructure matching.** Within each year, if a foundation permit has no corresponding full building permit at the same PIN, keep the foundation's unit count.

5. **Ward 34 / Ward 42 data investigation.** These wards have large gaps that appear to be data completeness issues. Investigate whether the Socrata query is missing permits or whether Vance uses additional data sources.
