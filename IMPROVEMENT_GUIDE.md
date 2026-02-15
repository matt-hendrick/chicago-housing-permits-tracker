# Iterative Improvement Guide

A step-by-step methodology for an agent to systematically improve the regex-based unit extraction, using Vance's audited data as ground truth.

> **Status:** Two improvement cycles completed (February 2025). Accuracy went from 85.0% baseline to 98.4%. See [EXTRACTION_WORK_LOG.md](./EXTRACTION_WORK_LOG.md) for the detailed record. This guide remains useful for future improvement cycles.

---

## Overview

The goal is to close the gap between our automated estimates and Steven Vance's hand-audited counts. The approach:

1. **Run the current regex engine** on cached data and produce per-ward tallies
2. **Compare against Vance's published ward-level data** to identify which wards have the biggest gaps
3. **Sample permits from high-gap wards** and manually inspect descriptions
4. **Identify new patterns or false positives** and update the regex
5. **Re-run and measure improvement**
6. **Repeat until convergence**

### Current Accuracy (after two improvement cycles)

| Year      | Our Estimate | Truth  | Accuracy |
|-----------|-------------|--------|----------|
| 2022      | 7,611       | 7,574  | 100.5%   |
| 2023      | 4,376       | 4,498  | 97.3%    |
| 2024      | 4,184       | 4,360  | 96.0%    |
| **Total** | **16,171**  | **16,432** | **98.4%** |

### Key Lessons from Previous Cycles

1. **Cross-year dedup is too aggressive.** Keeping only the latest year's permit for same-PIN dropped accuracy by ~3pp. Many same-PIN permits across years are different phases that Vance counts in the year they were filed.
2. **Phase permit filtering is too aggressive.** Filtering PARTIAL SUPERSTRUCTURE, SHALLOW CONCRETE, FOUNDATION AND (scope) dropped accuracy from 96.7% to 87.7%. Of 1,792 units caught, only 677 had corresponding full building permits. The rest were orphan phase permits that would be lost.
3. **False positives can mask real gaps.** The first cycle fixed false positives (Section 504, un-filtered revisions) that accidentally compensated for missing data. Fixing them looked numerically worse but was qualitatively more correct.
4. **Data completeness is a hard ceiling.** Some wards (W34, W4) simply don't have all their permits or unit counts in the Chicago Data Portal. No regex improvement can fix missing data.
5. **Cross-year processing matters.** `compare.py` must call `run_extraction_multi(all_years)`, not process each year independently. This enables cross-permit unit inheritance where a 2024 full building permit can look up a 2023 caissons permit to get the unit count.
6. **Parenthesized numbers are pervasive.** Chicago DDS permits frequently use `(N) DWELLING UNITS` format. All numeric capture patterns should support optional parentheses: `\(?(\d+)\)?`.
7. **Redistricting explains many ward-level discrepancies.** Ward 25, Ward 2, and Ward 44 overcounting is primarily because the permit data uses pre-2023 ward numbers while Vance's ground truth uses the 2023 ward map.

---

## Quick Start

```bash
# 1. Run comparison to see current accuracy
python compare.py

# 2. Run regression tests (82 cases)
python run_tests.py

# 3. Investigate a specific ward
python investigate_ward.py 27 2022

# 4. Compare old vs new extraction per-permit
python compare_old_new.py

# 5. Edit extract.py to try improvements

# 6. Verify: run_tests.py + compare.py

# 7. Port to index.html when satisfied
```

---

## File Structure

```
chicago-housing-permits-map/
├── index.html              # The live application (single-page HTML)
├── README.md               # Project overview and documentation
├── IMPROVEMENT_GUIDE.md    # This file (methodology for future cycles)
├── EXTRACTION_WORK_LOG.md  # Detailed record of improvement cycles
├── data/
│   ├── permits_2022.json   # Cached raw API data
│   ├── permits_2023.json
│   └── permits_2024.json
├── ground_truth.json       # Vance's per-ward audit data (all 50 wards, 2022-2024)
├── extract.py              # Standalone Python extraction engine (mirrors index.html JS)
├── compare.py              # Comparison against ground truth (cross-year processing)
├── compare_old_new.py      # Per-permit diff between original and current extraction
├── investigate_ward.py     # Per-ward drill-down tool
├── tests.json              # 82 regression test cases
└── run_tests.py            # Test runner
```

---

## Making Changes

### Workflow

1. Update `extract_units()` in `extract.py` first
2. Add test cases to `tests.json` BEFORE writing the fix (TDD)
3. Run `python run_tests.py` to confirm the test fails, then passes after the fix
4. Run `python compare.py` to measure accuracy impact
5. Port the updated function to `index.html`'s JavaScript `extractUnits()`
6. Update `EXTRACTION_WORK_LOG.md` with what was changed and why

### Important: compare.py architecture

`compare.py` calls `run_extraction_multi(years)` with ALL years at once, not one at a time. This is critical because:
- Cross-permit unit inheritance requires the `permit_map` to contain permits from all years
- A 2024 full building permit referencing a 2023 caissons permit number needs the 2023 permit in the map

If you add a `run_extraction(year)` function that processes a single year, it will NOT have cross-year inheritance and will produce lower accuracy numbers.

### Important: extract.py has features not in index.html

The Python `extract.py` has cross-permit unit inheritance in `run_extraction_multi()` that the JavaScript `index.html` does not have. The JS app fetches data for a single date range at a time, so cross-year inheritance isn't applicable in the browser context. The `extractUnits()` function itself (the regex engine) is identical between Python and JS.

### Categorizing failures

As you inspect descriptions, categorize them:

| Category              | Example Description                                            | Fix Type                  |
| --------------------- | -------------------------------------------------------------- | ------------------------- |
| **New pattern**       | "ERECT 4 STORY 12 UNIT MIXED USE"                              | Add regex pattern         |
| **Misspelling**       | "6 DWELING UNITS"                                              | Add fuzzy variant         |
| **Word number gap**   | "TWENTY-FOUR DWELLING UNITS"                                   | Extend word-number map    |
| **Implicit count**    | "CONSTRUCT TOWNHOME" (1 of 6)                                  | May need address grouping |
| **Legitimate skip**   | "DEMOLITION OF EXISTING BUILDING"                              | Correctly returns 0       |
| **Wrong skip filter** | "ERECT 6 UNIT BUILDING WITH ELECTRICAL" hits electrical filter | Refine filter             |
| **False positive**    | "SECTION 504 DWELLING UNITS" (ADA code ref)                    | Add prefix check          |
| **Phase permit**      | "CAISSONS ONLY FOR 635 DWELLING UNITS"                          | Skip filter               |
| **Data limitation**   | "FULL BUILDING PERMIT FOR 74 STORY RESIDENTIAL BUILDING"       | Cannot fix with regex     |

---

## Remaining Improvement Opportunities

### Regex improvements (diminishing returns)

The low-hanging fruit has been picked. Remaining undercounting wards (W28, W37, W29, W46) have small gaps (-59 to -141 units) spread across many permits. Each new pattern recovers fewer units.

### Beyond regex (higher impact)

1. **LLM pass on edge cases.** ~75 permits per year have "NEW CONSTRUCTION" + "RESIDENTIAL/APARTMENT" in the description but extract 0 units. A Claude Haiku API call per permit (~$0.02/year) could classify these. Would fix the 1000M tower case (Ward 4, ~627 missing units).

2. **Cross-reference Cook County Assessor.** The Assessor's "Parcel Universe" dataset has actual residential unit counts per PIN. After matching permits to PINs, compare extracted units against assessor records. API: `https://datacatalog.cookcountyil.gov/`, dataset "Assessor - Parcel Universe", field "residential_units".

3. **Address-based cross-year dedup.** Add a secondary dedup pass matching by street address (in addition to PIN) to catch PIN typos between phase/full building permits. Must be conservative -- only dedup when both permits have units and one is clearly a phase permit.

4. **Ward redistricting correction.** Build a lookup from address/PIN to new ward number using the 2023 ward boundary GeoJSON. Apply to pre-2023 permits to fix ward-level overcounting/undercounting from redistricting.

5. **Fee-based unit estimation.** For large residential permits with no unit count, estimate from `building_fee_paid / ~$775`. High risk of false positives but could catch mega-projects.

6. **Permit revision chain following.** Instead of blanket-excluding revisions, trace the parent permit chain and apply unit count deltas.

---

## Metrics to Track

| Metric                   | Target          | Current (Cycle 2)     | How to Measure                                    |
| ------------------------ | --------------- | --------------------- | ------------------------------------------------- |
| **Citywide accuracy**    | >98%            | 98.4%                 | `our_total / vance_total` per year                |
| **Max ward undercount**  | <200 units      | Ward 34: -814         | Data limitation, not regex                        |
| **Max ward overcount**   | <200 units      | Ward 27: +833         | Phase permit double-counting                      |
| **Test suite pass rate** | 100%            | 82/82 passing         | All known cases handled correctly                 |
| **Regression count**     | 0               | 0                     | No previously-passing tests broken by new changes |
