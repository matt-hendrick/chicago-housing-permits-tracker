# Extraction Engine Work Log

A record of the systematic improvement efforts applied to the regex-based unit extraction engine, using Steven Vance's audited data as ground truth.

---

## Baseline (original code)

| Year | Our Estimate | Truth | Accuracy |
|------|-------------|-------|----------|
| 2022 | 6,095 | 7,574 | 80.5% |
| 2023 | 4,230 | 4,498 | 94.0% |
| 2024 | 3,644 | 4,360 | 83.6% |
| **Total** | **13,969** | **16,432** | **85.0%** |

---

## Cycle 1 Result (February 2025)

| Year | Our Estimate | Truth | Accuracy | vs Baseline |
|------|-------------|-------|----------|-------------|
| 2022 | 6,711 | 7,574 | 88.6% | +8.1 pts |
| 2023 | 4,105 | 4,498 | 91.3% | -2.7 pts |
| 2024 | 3,178 | 4,360 | 72.9% | -10.7 pts |
| **Total** | **13,994** | **16,432** | **85.2%** | +0.2 pts |

Overall accuracy was essentially flat, but the composition changed: fewer false positives, more true captures. The 2024 decline was caused by fixing genuine false positives (Section 504, revision permits, caissons) that accidentally compensated for missing data.

---

## Cycle 2 Result (February 2025)

| Year | Our Estimate | Truth | Accuracy | vs Cycle 1 | vs Baseline |
|------|-------------|-------|----------|------------|-------------|
| 2022 | 7,611 | 7,574 | 100.5% | +11.9 pts | +20.0 pts |
| 2023 | 4,376 | 4,498 | 97.3% | +6.0 pts | +3.3 pts |
| 2024 | 4,184 | 4,360 | 96.0% | +23.1 pts | +12.4 pts |
| **Total** | **16,171** | **16,432** | **98.4%** | +13.2 pts | +13.4 pts |

---

## Infrastructure

All scripts in Python (Node.js unavailable in the environment).

| File | Purpose |
|------|---------|
| `extract.py` | Standalone extraction engine mirroring `index.html` JS; includes cross-permit unit inheritance |
| `compare.py` | Compare per-year, per-ward results against ground truth; processes all years together for cross-year references |
| `investigate_ward.py` | Drill into specific ward's permits (missed + matched) |
| `run_tests.py` | Run regression test suite |
| `tests.json` | 82 regression test cases |
| `ground_truth.json` | Vance's per-ward data for all 50 wards, 2022-2024 |
| `compare_old_new.py` | Diff old vs new extraction at the per-permit level |
| `data/permits_{2022,2023,2024}.json` | Cached permit data from Socrata API |

---

## Cycle 1 Changes

### New skip filters

| Filter | Pattern | Effect |
|--------|---------|--------|
| Revision (anywhere) | `\bREVISION\s+TO\s+PERMIT\b` | Catches DDS-prefixed revision permits the old `^REVISION` missed |
| Revise (start) | `^REVIS(ION\|E)\b` | Catches "REVISE LAYOUT..." |
| Foundations plural | `\bFOUNDATIONS?\s*(ONLY\|PERMIT\|PHASE)\b` | Old code only matched singular FOUNDATION |
| Caissons only | `\bCAISSONS?\s+ONLY\b` (unless `FULL BUILDING/PERMIT`) | Early phase permits |
| Parking garage (relaxed) | Split: CELL TOWER/ANTENNA/SOLAR always skip; PARKING GARAGE skip only if no residential indicators | Old filter blocked mixed-use buildings |
| Section 504 check | On P1a: skip if preceded by `SECTION\s*` | Prevents "SECTION 504 DWELLING UNITS" false positive |

### New extraction patterns (Cycle 1)

| # | Pattern | Example | Units extracted |
|---|---------|---------|----------------|
| P2 (expanded) | Added qualifier words: MULTI-FAMILY, SENIOR, INDEPENDENT, AFFORDABLE, etc. | "73 UNIT INDEPENDENT SENIOR APARTMENT" | 73 |
| P2b | Slash separator `\d+ STORY/\d+ UNIT` | "4 STORY/32 UNIT RESIDENTIAL" | 32 |
| P2c | Comma after UNIT | "386 UNITS, PARKING GARAGE" | 386 |
| P3b | `\d+ TOTAL [RESIDENTIAL] UNITS` | "81 TOTAL RESIDENTIAL UNITS" | 81 |
| P6 (fuzzy) | `APA?RT(MENT\|EMENT)` | "6 UNIT APARMENT" | 6 |
| P8b | `\d+ SRO\b` | "28 SRO UNITS" | 28 |
| P9b | Parenthesized `(\d+ UNITS)` | "(196 DWELLING UNITS)" | 196 |
| P10a | Compound word-numbers | "ONE HUNDRED TEN DWELLING UNIT" | 110 |
| P10b | Added `units?` to word-number keywords | "THREE UNIT RESIDENTIAL" | 3 |
| P1b (DU'S) | Added apostrophe terminator | "3 DU'S PER PLANS" | 3 |
| P15 | Bare `\d+ UNITS?\b` (low priority, >1 only) | "164 UNITS OF WHICH 80 ARE EFFICIENCY" | 164 |

### Dedup improvement (Cycle 1)

- **PIN normalization**: `normalizePIN()` strips all whitespace and sorts multi-PIN lists.

---

## Cycle 2 Changes

### Key architectural change: cross-year processing

**Problem:** `compare.py` called `run_extraction(year)` for each year independently. Full building permits in 2024 that referenced caissons permits from 2023 couldn't inherit unit counts because the referenced permit wasn't in the single-year `permit_map`.

**Fix:** `compare.py` now calls `run_extraction_multi(all_years)` once, loading all years' data together. This enables cross-year permit reference lookups.

**Impact:** +635 units recovered (Ward 42, 2024 — the 462 E North Water 72-story building).

### Cross-permit unit inheritance

Added post-extraction processing in `run_extraction_multi()`: full building permits with 0 extracted units that reference prior phase permits (via `PERMIT #` or `UNDER #` patterns) inherit the unit count from the referenced permit's description. Revision permits are excluded from inheritance to prevent false matches.

### Updated skip filters (Cycle 2)

| Change | Old Pattern | New Pattern | Effect |
|--------|-------------|-------------|--------|
| Expanded revision | `\bREVISION\s+TO\s+PERMIT\b` | `\bREVISION\s+TO\b.{0,30}\bPERMIT\b` | Catches "REVISION TO FULL BUILDING PERMIT" |
| Foundation ref exclusion | (none) | Added `!\bFOUNDATION\s+PERMIT\s*#?\s*\d` | Prevents filtering permits that reference "(FOUNDATION PERMIT #100978302)" |
| Caissons UNDER exclusion | (none) | Added `!\bCAISSONS?\s+ONLY\s+PERMIT(?:TED)?\s+UNDER\s+\d` | Permits referencing prior caissons aren't self-describing |
| Caissons PRIOR exclusion | (none) | Added `!PRIOR\s+PERMIT\s+FOR\s+CAISSONS?\s+ONLY\b` | Same as above |

### New/updated extraction patterns (Cycle 2)

| # | Change | Example | Impact |
|---|--------|---------|--------|
| P1a | Added parenthesized `\(?(\d+)\)?`, hyphenated `[\s-]*`, optional RESIDENTIAL, misspelling `DWELL?ING`, TOTAL keyword | "(63) DWELLING UNITS", "2-DWELLING UNITS", "9 DWELING UNIT" | +many |
| P1b | Added parenthesized, hyphenated support | "(8) D.U.", "2-DU" | +several |
| P2 | Added parenthesized support | "(52) UNIT RESIDENTIAL BUILDING" | +52 |
| P2c | Added parenthesized support | "(69) UNITS, INCLUDING..." | +99 |
| P3b (new) | Bedroom breakdown variant | "78 TOTAL ONE BEDROOM...DWELLING UNITS" | +78 |
| P6 | Added parenthesized + SUPPORTIVE HOUSING qualifier | "SIX (6) SUPPORTIVE HOUSING APARTMENTS" | +6 |
| P7 | Added parenthesized support | "(12) RESIDENTIAL UNITS" | +12 |
| P8c (new) | HOSTING pattern for CHA buildings | "HOSTING (6) 3-BEDROOM UNITS" | +6 |
| P8d (new) | NU abbreviation | "3U RESIDENTIAL BUILDING" | +3 |
| P9 | Added hyphen support and misspelling | "2-STORY 2-DWELLING BRICK RESIDENCE" | +2 |
| P11 (new) | DUPLEX = 2 | "ERECT DUPLEX" | +2 per permit |
| P12 | Added SINGLE-DWELLING | "SINGLE-DWELLING UNIT RESIDENCES" | +1 per permit |
| P14 | Added DWELL?ING misspelling | "PROPOSED 3 DWELING UNIT BUILDING" | +3 |
| P14b (new) | Bare N-DWELLING without UNIT suffix (>1 only) | "2-DWELLING BRICK/FRAME RESIDENCE" | +2 |
| P16 (new) | ADU/Coach House/Accessory/Additional Dwelling | "NEW FRAME COACH HOUSE ADU" | +1 per permit |
| P17 (new) | Bare DWELLING UNIT singular = 1 | "REAR DWELLING UNIT WITH GARAGE" | +1 per permit |

---

## What Was Tried and Abandoned

### Cross-year deduplication (tried in both cycles)

**Approach:** For same-PIN permits across years, keep only the latest year's entry (or the one with higher units).
**Result:** Dropped accuracy by ~3pp. Too aggressive -- many same-PIN permits across years are different phases that Vance counts in the year they were filed. Also removes legitimate different-year projects at the same address.
**Lesson:** Within-year dedup is safe. Cross-year dedup requires understanding of Vance's methodology for assigning projects to years, which we can't replicate.

### Aggressive phase permit filters (tried in Cycle 2)

**Approach:** Filter permits containing PARTIAL SUPERSTRUCTURE, SHALLOW CONCRETE/FOUNDATIONS, SUPERSTRUCTURE ONLY, or FOUNDATION AND (SUPERSTRUCTURE/MEP/BASEMENT/etc.).
**Result:** Dropped accuracy from 96.7% to 87.7% (first attempt) and 88.8% (refined attempt). Many phase permits are the only permit for a project in our data -- their full building permit is in a different year or doesn't state the unit count. Of 1,792 units caught by filters, only 677 had corresponding full building permits in later years.
**Additional problem:** References like "(FOUNDATION & SUPERSTRUCTURE PERMIT #100946787)" in full building permit descriptions were being caught as false positives.
**Lesson:** Phase permit filtering is net negative. The orphan problem (phase permits with no corresponding full building permit) loses more units than the double-counting it prevents. Accept the overcounting in wards like W27 as a structural limitation.

### APARTMENTS (X) reverse-parenthesized pattern (Cycle 1)

**Approach:** Match "APARTMENTS (607)" where the count follows the keyword in parentheses.
**Result:** Only matched one permit across all three years, and it was a caissons-only permit. Removed.

---

## Root Causes of Remaining Gaps

### Systematic undercounting (why we miss units)

1. **Data completeness.** Ward 34 in 2022 has 814 units in Vance's data but only 7 permits in our dataset (all non-residential). Ward 34's 633 S LaSalle project has contradictory ward assignments between permits (caissons permit says Ward 4, full building permit says Ward 34). ~800 units.

2. **Full building permits omitting unit counts.** The 1000M tower at 1000 S Michigan Ave (Ward 4, 2022) has 738 apartments but the description says only "FULL BUILDING PERMIT FOR A PROPOSED 74 STORY RESIDENTIAL BUILDING WITH RETAIL/COMMERCIAL ON THE GROUND FLOOR." Neither the caissons nor full building permit states the unit count. ~627 units.

3. **Ward redistricting.** Ward 2 in 2023 shows -241 because addresses that moved to Ward 2 under the new (2023) map still have old ward numbers. Addresses like 741 N Wells moved from Ward 2 to Ward 42.

4. **Implicit counts from context.** Vance cross-references zoning applications, aldermanic records, and building plans.

### Systematic overcounting (why we count too many)

1. **Multi-phase permits across years.** Ward 27 in 2022 is +833 because of foundation/superstructure phase permits (100970099: 411 units, 100963812: 350 units) whose full building permits weren't issued until 2023. Phase permit filtering was tried but proved net negative.

2. **Ward redistricting.** Ward 25: +392 (2022), +291 (2023). Large projects at Van Buren/Roosevelt/May that were in old Ward 25 now belong to Wards 27/28/34. Ward 2: +362 (2022) for similar reasons.

3. **PIN typos.** 868 N Wells has PIN `1704438017` on the 2022 phase permit and `1704438014` on the 2023 full building permit. 741 N Wells has transposed digits (`1709023003` vs `1709203003`). Both defeat PIN-based dedup.

### Per-ward breakdown of remaining gaps

| Ward | Year | Gap | Root Cause |
|------|------|-----|------------|
| 34 | 2022 | -814 | Data completeness -- permits assigned to wrong ward |
| 4 | 2022 | -627 | 1000M tower has no unit count in any permit description |
| 34 | 2023 | -352 | Data completeness |
| 2 | 2023 | -241 | Redistricting (addresses moved to Ward 2 under new map) |
| 28 | 2022 | -141 | Mix of missing patterns and data gaps |
| 27 | 2022 | +833 | Phase permit double-counting across years |
| 25 | 2022 | +392 | Redistricting (old ward map in data) |
| 2 | 2022 | +362 | Redistricting + phase permit at 741 N Wells |
| 25 | 2023 | +291 | Redistricting (1101 W Van Buren = 298 units) |
| 42 | 2022 | +177 | Phase permit double-counting |
| 3 | 2023 | +105 | Phase permit at 1730 S Wabash (110 units) |

---

## Recommendations for Further Improvement

1. **LLM pass on edge cases.** ~75 permits per year have "NEW CONSTRUCTION" + "RESIDENTIAL/APARTMENT" in the description but extract 0 units. A Claude Haiku API call per permit (~$0.02/year) could classify these. Would fix the 1000M tower case.

2. **Cross-reference Cook County Assessor.** The Assessor's "Parcel Universe" dataset has actual residential unit counts per PIN, providing independent ground truth.

3. **Address-based cross-year dedup.** Instead of PIN-only dedup, add a secondary pass matching by street address to catch PIN typos (868 N Wells, 741 N Wells). Must be conservative to avoid matching different projects at the same address.

4. **Ward redistricting correction.** Build a lookup from address/PIN to new ward number using 2023 ward boundary GeoJSON. Apply to pre-2023 permits whose ward assignments use the old map.

5. **Fee-based unit estimation.** For large residential permits with no unit count, estimate from `building_fee_paid / ~$775`. Risky due to varying fee structures but could catch mega-projects like 1000M.
