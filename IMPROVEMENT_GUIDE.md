# Iterative Improvement Guide

A step-by-step methodology for an agent to systematically improve the regex-based unit extraction, using Vance's audited data as ground truth.

> **Status:** Phases 1–5 were completed in February 2025 using Python (Node.js was unavailable in the environment). See [EXTRACTION_WORK_LOG.md](./EXTRACTION_WORK_LOG.md) for the detailed record of what was tried, results, and lessons learned. This guide remains useful for future improvement cycles.

---

## Overview

The goal is to close the gap between our automated estimates and Steven Vance's hand-audited counts. The approach:

1. **Download raw permit data** for each year (2022, 2023, 2024)
2. **Run the current regex engine** and produce per-ward tallies
3. **Compare against Vance's published ward-level data** to identify which wards have the biggest gaps
4. **Sample permits from high-gap wards** and manually inspect descriptions
5. **Identify new patterns or false positives** and update the regex
6. **Re-run and measure improvement**
7. **Repeat until convergence**

### Current Accuracy (after first improvement cycle)

| Year      | Our Estimate | Truth  | Accuracy |
|-----------|-------------|--------|----------|
| 2022      | 6,711       | 7,574  | 88.6%    |
| 2023      | 4,105       | 4,498  | 91.3%    |
| 2024      | 3,178       | 4,360  | 72.9%    |
| **Total** | **13,994**  | **16,432** | **85.2%** |

### Key Lessons from the First Cycle

1. **Cross-year dedup is too aggressive.** Keeping only the latest year's permit for same-PIN dropped accuracy to 69.7%. Many same-PIN permits across years are different phases that Vance counts in the year they were filed.
2. **Broad phase permit filtering is too aggressive.** Filtering CAISSONS ONLY + FOUNDATION & + SHALLOW FOUNDATION + PARTIAL SUPERSTRUCTURE dropped accuracy to 78.1%. Only CAISSONS ONLY is safe to filter — other phase permits often carry the only unit count for a project in a given year.
3. **False positives can mask real gaps.** The old code had false positives (Section 504, un-filtered revision permits) that accidentally compensated for missing data. Fixing them made 2024 look worse numerically but is qualitatively more correct.
4. **Data completeness is a hard ceiling.** Some wards simply don't have all their permits in the Chicago Data Portal. No regex improvement can fix missing data.

---

## Phase 1: Build the Test Harness ✅

All infrastructure was built in Python. The scripts are ready to use for the next improvement cycle.

### 1.1 Fetch and Cache Raw Data ✅

Data is cached in `data/permits_{2022,2023,2024}.json`. To refresh or add new years:

```bash
# Example: fetch 2022 permits
mkdir -p data
curl -o data/permits_2022.json \
  "https://data.cityofchicago.org/resource/ydr8-5enu.json?\$where=permit_type='PERMIT - NEW CONSTRUCTION' AND issue_date>='2022-01-01' AND issue_date<'2023-01-01'&\$limit=50000&\$order=issue_date DESC"
```

For years with >50,000 permits, paginate with `$offset`. In practice, new construction permits are well under 50,000/year (typically 1,200–1,600 after dedup).

### 1.2 Extract the Regex Engine into a Standalone Script ✅

The extraction engine lives in `extract.py`, mirroring the JavaScript `extractUnits()` in `index.html`. Key functions:

- `extract_units(desc)` — the core extraction function
- `normalize_pin(pin_str)` — PIN normalization for dedup
- `deduplicate_by_pin(permits_list)` — within-year dedup
- `parse_compound_word_num(text)` — compound word-number parsing (e.g., "one hundred ten")
- `run_extraction(year)` — run extraction on one year
- `run_extraction_multi(years)` — run extraction across years (no cross-year dedup)

### 1.3 Encode Ground Truth ✅

`ground_truth.json` contains Vance's per-ward data for all 50 wards across 2022–2024, extracted from his [spreadsheet](https://docs.google.com/spreadsheets/d/1-w5_cknZMXRHaaKmjNbyqqjbZ3fom-knazlq2johBq4/edit?usp=sharing).

### 1.4 Build a Comparison Script ✅

`compare.py` compares per-year, per-ward results against ground truth.

```bash
python compare.py
# Output: per-year accuracy and per-ward gaps
```

---

## Phase 2: Investigate and Fix ✅

### 2.1 Sample Missed Permits ✅

`investigate_ward.py` drills into specific ward's permits (missed + matched):

```bash
python investigate_ward.py 27 2022
# Output: all 0-unit permits in Ward 27, 2022
```

### 2.2 Categorize Failures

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

### 2.3 Fix, Re-run, Measure

For each batch of fixes:

1. Update `extract_units()` in `extract.py`
2. Run `python run_tests.py` to verify no regressions (57 tests currently)
3. Run `python compare.py` to see if the gap closes
4. When satisfied, port the fix to `index.html`

Use `compare_old_new.py` to see per-permit deltas between original and current extraction:

```bash
python compare_old_new.py
# Output: per-permit diff showing exactly which permits gained/lost units
```

---

## Phase 3: Advanced Improvements (Not Yet Attempted)

Once low-hanging regex fixes are exhausted, these techniques can push further:

### 3.1 LLM Pass on Edge Cases

For permits where `extract_units()` returns 0 but the description contains housing-adjacent words, use a Claude API call to classify. ~75 permits per year have "NEW CONSTRUCTION" + "RESIDENTIAL/APARTMENT" in the description but extract 0 units.

Cost estimate: ~$0.02/year at Haiku prices.

### 3.2 Cross-Reference with Cook County Assessor

The Cook County Assessor's property database has actual unit counts per PIN. After matching permits to PINs, compare extracted units against assessor records:

```
Assessor API: https://datacatalog.cookcountyil.gov/
Dataset: "Assessor - Parcel Universe"
Field: "residential_units"
```

This provides an independent ground truth source beyond Vance's audit.

### 3.3 Permit Revision Chain Following

Instead of blindly excluding revisions, trace permit chains: look up the parent permit number referenced in "REVISION TO PERMIT #100123456", check if it was already counted, and apply the unit count delta rather than the absolute.

### 3.4 Foundation ↔ Superstructure Matching

Instead of excluding all foundation permits, match them to their superstructure permits by PIN + address. If a foundation permit exists but no superstructure permit for the same PIN in the same year, the foundation permit IS the only record — its units should be extracted.

### 3.5 Ward 34 / Ward 42 Data Investigation

These wards have large accuracy gaps that appear to be data completeness issues rather than regex failures. Investigate whether the Socrata query is missing permits or whether Vance uses additional data sources.

### 3.6 Address-Based Grouping for Townhouse Clusters

Townhouse/rowhouse developments often produce one permit per unit at adjacent addresses:

```python
# Group by street name + block (first 2-3 digits of street number)
# If 3+ permits on same block with "TOWNHOUSE|TOWNHOME|ROWHOUSE" in desc,
# and each has _units=1, they're likely a cluster
```

---

## Phase 4: Regression Testing ✅

### 4.1 Test Suite ✅

`tests.json` contains 57 regression test cases covering all extraction patterns and skip filters. Run with:

```bash
python run_tests.py
```

### 4.2 Add Failing Tests First

When you discover a new pattern to support, **add the test case BEFORE writing the fix**. This is TDD (test-driven development) applied to regex engineering:

1. Find a permit description that's being misclassified
2. Add it to `tests.json` with the correct expected value
3. Confirm the test fails
4. Write the regex fix
5. Confirm the test passes
6. Confirm no other tests broke

---

## Phase 5: Porting Back to the App ✅

Changes were ported from `extract.py` to `index.html`. When making future changes:

1. Update `extract_units()` in `extract.py` first
2. Run `python run_tests.py` and `python compare.py`
3. Port the updated function to `index.html`'s JavaScript `extractUnits()`
4. Update skip filters, `WORD_NUMS`, `parseCompoundWordNum()`, `normalizePIN()` as needed
5. Update the disclaimer text with new accuracy figures
6. Test in-browser with the same date ranges to confirm numbers match the standalone script

---

## Metrics to Track

| Metric                   | Target                | Current              | How to Measure                                    |
| ------------------------ | --------------------- | -------------------- | ------------------------------------------------- |
| **Citywide accuracy**    | >95% of Vance's total | 85.2% overall        | `our_total / vance_total` per year                |
| **Ward-level R²**        | >0.95                 | Not yet measured     | Correlation of our per-ward counts vs. Vance's    |
| **Max ward error**       | <30%                  | Ward 34 is ~99% off  | No single ward off by more than 30%               |
| **False positive rate**  | <2%                   | Improved (see log)   | Permits where we extract units but shouldn't have |
| **Test suite pass rate** | 100%                  | 57/57 passing        | All known cases handled correctly                 |
| **Regression count**     | 0                     | 0                    | No previously-passing tests broken by new changes |

---

## File Structure

```
chicago-housing-permits-map/
├── index.html              # The live application (single-page HTML)
├── README.md               # Project overview and documentation
├── IMPROVEMENT_GUIDE.md    # This file (methodology for future cycles)
├── EXTRACTION_WORK_LOG.md  # Detailed record of the first improvement cycle
├── data/
│   ├── permits_2022.json   # Cached raw API data
│   ├── permits_2023.json
│   └── permits_2024.json
├── ground_truth.json       # Vance's per-ward audit data (all 50 wards, 2022–2024)
├── extract.py              # Standalone Python extraction engine
├── compare.py              # Comparison against ground truth
├── compare_old_new.py      # Per-permit diff between original and current extraction
├── investigate_ward.py     # Per-ward drill-down tool
├── tests.json              # 57 regression test cases
└── run_tests.py            # Test runner
```

---

## Quick Start for an Agent

```bash
# 1. Data is already cached; to refresh:
# curl commands above in Phase 1.1

# 2. Run comparison to see current accuracy
python compare.py

# 3. Run regression tests
python run_tests.py

# 4. Investigate worst ward
python investigate_ward.py 27 2022

# 5. Compare old vs new extraction per-permit
python compare_old_new.py

# 6. Edit extract.py to try improvements

# 7. Verify: run_tests.py + compare.py

# 8. Port to index.html when satisfied
```
