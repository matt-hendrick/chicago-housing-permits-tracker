# Chicago Housing Permits Explorer

An interactive single-page HTML application that visualizes new construction housing permits across Chicago's 50 wards, using live data from the Chicago Data Portal's Socrata API.

## Current State

### What It Does

- Fetches new construction permits from the [Chicago Building Permits dataset](https://data.cityofchicago.org/Buildings/Building-Permits/ydr8-5enu/about_data) (Socrata SODA2 API)
- Extracts estimated housing unit counts from free-text `work_description` fields using a regex engine
- Deduplicates permits by PIN (Property Index Number) within each calendar year
- Displays results on an interactive Leaflet map (heatmap, ward choropleth, or individual dots)
- Shows ward-by-ward rankings in a sidebar
- Includes a Trends tab with Chart.js time series: citywide monthly, ward comparison, and annual summary

### Tech Stack

Single HTML file, no build step. Dependencies loaded via CDN:

- **Leaflet 1.9.4** -- map rendering
- **Leaflet.heat 0.2.0** -- heatmap layer
- **Chart.js 4.4.1** -- trend charts
- **Google Fonts** -- DM Sans (UI), JetBrains Mono (numbers)
- **Carto Dark** -- basemap tiles

### Data Sources

| Dataset                | Endpoint                                                    | Update Frequency |
| ---------------------- | ----------------------------------------------------------- | ---------------- |
| Building Permits       | `https://data.cityofchicago.org/resource/ydr8-5enu.json`    | Daily            |
| Ward Boundaries (2023) | `https://data.cityofchicago.org/resource/p293-wvbd.geojson` | Static           |

No API token required (public access). The app fetches up to 200,000 permits per query in batches of 50,000.

### File Location

`index.html` -- open directly in any modern browser, no server required.

---

## Accuracy Against Ground Truth

### The Benchmark

Steven Vance of [Chicago Cityscape](https://www.chicagocityscape.com/) manually audits every new construction permit and publishes accurate unit counts. His [February 2025 article](https://www.stevencanplan.com/2025/02/fair-share-how-many-new-homes-were-permitted-in-your-chicago-ward/) provides ground truth for 2022-2024.

### Results After Two Improvement Cycles

| Year      | Vance (audited) | Our Estimate | Accuracy | Baseline (pre-improvement) |
| --------- | --------------- | ------------ | -------- | -------------------------- |
| 2022      | 7,574           | 7,611        | 100.5%   | 80.5%                      |
| 2023      | 4,498           | 4,376        | 97.3%    | 94.0%                      |
| 2024      | 4,360           | 4,184        | 96.0%    | 83.6%                      |
| **Total** | **16,432**      | **16,171**   | **98.4%**| **85.0%**                  |

Overall accuracy improved from **85.0% to 98.4%** (+13.4pp) across two improvement cycles. See [EXTRACTION_WORK_LOG.md](./EXTRACTION_WORK_LOG.md) for the full record.

### Why We Undercount (Remaining False Negatives)

1. **Data completeness gaps.** Ward 34 in 2022 has 814 units in Vance's data but only 7 permits in our dataset (all non-residential). The permits simply aren't in the Chicago Data Portal. This accounts for ~800 units.

2. **Full building permits omitting unit counts.** The 1000M tower at 1000 S Michigan Ave (Ward 4, 2022) is a 74-story, ~738-unit residential building whose full building permit says only "FULL BUILDING PERMIT FOR A PROPOSED 74 STORY RESIDENTIAL BUILDING WITH RETAIL/COMMERCIAL ON THE GROUND FLOOR. AS PER PLANS." No unit count appears anywhere in the permit data. This single project accounts for ~627 of the Ward 4 gap.

3. **Ward redistricting (2023).** Ward 2 in 2023 shows -241 units because large projects at addresses that moved to Ward 2 under the new (2023) ward map still have old ward numbers in the permit data.

4. **Implicit counts from external context.** Vance cross-references zoning applications, aldermanic records, and building plans. A permit saying "ERECT 3 STORY BRICK BUILDING" might be 3 units or 1 -- Vance knows from context, our regex returns 0.

### Why We Overcount (Known Sources)

1. **Multi-phase permits across years.** A DDS project often has caissons (year 1), foundation/superstructure (year 1 or 2), and full building (year 2 or 3) -- all stating the same unit count. Within a year, PIN dedup collapses them. Across years, the same project's units can get counted twice. Ward 27 in 2022 is overcounted by +833 because of this.

2. **Ward redistricting.** Ward 25 is overcounted by +392 (2022) and +291 (2023) because large projects near ward boundaries have old ward numbers in the data but Vance uses the new (2023) ward map. Ward 2 in 2022 is +362 for the same reason.

3. **PIN typos between phases.** Some projects have different PINs on their phase permit vs. full building permit (e.g., 868 N Wells: PIN `...438017` vs `...438014`), defeating PIN-based dedup.

### Previously Fixed Bugs

Documenting these to prevent regression:

1. **"US8000 DUAL" -> 8,000 units.** The D.U. pattern matched "DU" in "DUAL". Fixed by requiring word boundary after "U".
2. **Section 504 ADA references.** "SECTION 504 DWELLING UNITS" (an accessibility code reference, not a unit count) was being parsed as 504 units. Fixed with a prefix check.
3. **Sub-permits referencing building size.** Plumbing, electrical, fire alarm, and sprinkler permits for large buildings often mention total unit count. Filtered by skip patterns.
4. **Caissons-only phase permits.** Early-phase permits stating the full unit count. Now filtered (unless description also says "FULL BUILDING/PERMIT" or references a prior caissons permit with "CAISSONS ONLY PERMIT UNDER").
5. **Revision permits buried after DDS prefix.** Old code only caught revisions at start of string. Now catches `REVISION TO ... PERMIT` anywhere (within 30 characters).
6. **Foundation permit references.** Full building permits referencing "(FOUNDATION PERMIT #100978302)" were being caught by the foundation filter. Fixed with an exclusion for `FOUNDATION PERMIT #\d`.
7. **Cross-year permit inheritance.** `compare.py` was processing each year independently, so full building permits in 2024 couldn't inherit unit counts from referenced 2023 caissons permits. Fixed by processing all years together.

### Remaining Known Limitations

- **Dedup fails when PIN is empty.** Falls back to address matching, which can fail if street formatting differs.
- **Cross-year dedup is not attempted.** It was tried and proved net negative -- dropped accuracy by ~3pp. Many same-PIN permits across years are different phases that Vance counts in the year they were filed.
- **Phase permit filtering is not attempted.** Filtering foundation+superstructure, partial superstructure, and shallow concrete permits was tried and proved net negative because many phase permits are the only permit for a project in our data (no corresponding full building permit). Cross-year dedup also failed for the same reason.
- **Ward boundaries are 2023 redistricting.** The permit data's `ward` field reflects the ward at time of issuance, which may use the old (pre-2023) ward map for older permits.
- **Sanity cap at 1,000 units** catches most parsing errors but could theoretically zero out a legitimate mega-project permit (none exist yet in Chicago at that scale for a single permit).

---

## Current Regex Engine

### Skip Filters (applied first)

Permits matching these patterns return 0 units immediately:

| Filter | Pattern | Rationale |
| --- | --- | --- |
| Non-residential start | `^(SCAFFOLD\|SIGN \|CANOPY\|AWNING\|...)` | Equipment/infrastructure permits |
| Interior work | `^(INTERIOR DEMOLITION\|INTERIOR RENOVATION\|...)` | No net new units |
| Revision (start) | `^REVIS(ION\|E)\b` | Catches "REVISE LAYOUT..." |
| Revision (anywhere) | `\bREVISION\s+TO\b.{0,30}\bPERMIT\b` | Catches DDS-prefixed revisions including "REVISION TO FULL BUILDING PERMIT" |
| Foundation only | `\bFOUNDATIONS?\s*(ONLY\|PERMIT\|PHASE)\b` (unless `FULL BUILDING/PERMIT` or `FOUNDATION PERMIT #\d`) | Multi-phase; later permit captures units |
| Foundation start | `^FOUNDATIONS?\b` | Same as above |
| Caissons only | `\bCAISSONS?\s+ONLY\b` (unless `FULL BUILDING/PERMIT` or `CAISSONS ONLY PERMIT UNDER \d` or `PRIOR PERMIT FOR CAISSONS ONLY`) | Early phase permits -- prevents double-counting |
| Sub-permits | `^(ELECTRICAL\|PLUMBING\|FIRE ALARM\|...)` | Trade-specific permits referencing building size |
| Sub-permit "FOR" | `\b(ELECTRICAL\|PLUMBING\|...)\s+(WORK\s+)?FOR\b` (unless `ERECT`) | "ELECTRICAL FOR 500 UNIT BUILDING" |
| Cell tower/antenna/solar | `\b(CELL TOWER\|ANTENNA\|SOLAR)\b` | Not residential |
| Parking (no residential) | `\b(PARKING GARAGE\|...)\b` (unless residential indicators present) | Skip pure parking, allow mixed-use |

### Extraction Patterns (applied in priority order)

| # | Pattern | Example Match | Notes |
| --- | --- | --- | --- |
| P1a | `\(?(\d+)\)?[\s-]*(?:RESIDENTIAL\s+)?DWELL?ING\s*(?:UNIT\|TOTAL)` | "6 DWELLING UNITS", "(63) DWELLING UNITS", "2-DWELLING UNITS", "9 DWELING UNIT" | Parenthesized, hyphenated, misspelling, optional RESIDENTIAL; SECTION prefix check |
| P1b | `\(?(\d+)\)?[\s-]*D\.?\s*U\.?(?:\s\|,\|;\|\.\|'\|$)` | "3 DU'S", "(8) D.U.", "2-DU" | Parenthesized, hyphenated |
| P2 | `\(?(\d+)\)?[\s-]*UNITS?\s+(BUILDING\|RESIDENTIAL\|MIXED-USE\|...)` | "32 UNIT MULTI-FAMILY", "(52) UNIT RESIDENTIAL" | Parenthesized; 17 qualifier words |
| P2b | `\d+[\s-]*STOR(Y\|IES)\s*/\s*(\d+)\s*UNIT` | "4 STORY/32 UNIT RESIDENTIAL" | Slash separator |
| P2c | `\(?(\d+)\)?[\s-]*UNITS?\s*,` | "386 UNITS, PARKING", "(69) UNITS," | Parenthesized; comma after UNIT(S) |
| P3 | `CONTAIN(?:ING\|S)\s+(\d+)\s+(UNIT\|APARTMENT\|RESIDENTIAL)` | "CONTAINING 8 UNITS" | |
| P3b | `(\d+)\s+TOTAL\s+...bedroom...DWELL?ING\s+UNIT` | "78 TOTAL ONE BEDROOM...DWELLING UNITS" | Bedroom breakdown variant |
| P3c | `(\d+)\s+TOTAL\s+(?:RESIDENTIAL\s+)?UNITS?` | "81 TOTAL RESIDENTIAL UNITS" | |
| P4 | `(\d+)[\s-]*FLAT` | "3-FLAT" | Chicago-specific |
| P5 | `(\d+)\s*CONDO(?:MINIUM)?\s*UNIT` | "4 CONDO UNITS" | |
| P6 | `\(?(\d+)\)?\s+(?:(RESIDENTIAL\|SUPPORTIVE HOUSING)\s+)?APA?RT(MENT\|EMENT)` | "6 SUPPORTIVE HOUSING APARTMENTS", "(6) APARTMENTS" | Parenthesized; misspellings |
| P7 | `\(?(\d+)\)?\s+RESIDENTIAL\s+UNIT` | "(12) RESIDENTIAL UNITS" | Parenthesized |
| P8 | `(\d+)\s+(TOWN\|ROW)[\s-]*(HOUSE\|HOME)` | "3 TOWNHOUSES" | |
| P8b | `(\d+)\s+SRO\b` | "28 SRO UNITS" | Single Room Occupancy |
| P8c | `HOSTING\s+\(?(\d+)\)?\s*.{0,60}UNITS?` | "HOSTING (6) 3-BEDROOM UNITS" | CHA walk-up buildings |
| P8d | `\b(\d+)U\s+(RESIDENTIAL\|BUILDING\|MIXED)` | "3U RESIDENTIAL BUILDING" | Informal abbreviation |
| P9 | `\d+[\s-]+STOR(Y\|IES).+?(\d+)[\s-]+(DWELL?ING\|D.U.)` | "3 STORY 2 DWELLING", "2-STORY 2-DWELLING" | Hyphenated; misspelling |
| P9b | `\((\d+)\s+(UNITS?\|DWELLING\|APARTMENT\|D.U.)\)` | "(196 DWELLING UNITS)" | Parenthesized |
| P10a | Compound word-numbers + `HUNDRED` | "ONE HUNDRED TEN DWELLING UNIT" -> 110 | |
| P10b | `(word_number)\s*[-\s]?(dwelling\|d.u\|flat\|units?)` | "THREE UNIT RESIDENTIAL" -> 3 | |
| P11 | `\bDUPLEX\b` | "ERECT DUPLEX" -> 2 | Always 2 units |
| P12 | `SINGLE[\s-]*FAMILY\|S.F.R.\|SINGLE[\s-]*DWELLING\|...` | "SINGLE FAMILY HOME", "SINGLE-DWELLING" -> 1 | Always 1 unit |
| P13 | `(ERECT\|CONSTRUCT\|BUILD).*?(RESIDENCE\|HOME\|HOUSE)` | "ERECT RESIDENCE" -> 1 | Fallback, no explicit count |
| P14 | `PROPOSED.*?(\d+)\s*(DWELL?ING\|D.U.)` | "PROPOSED 6 DWELLING" -> 6 | Misspelling support |
| P14b | `(\d+)[\s-]+DWELL?ING\b(?!\s*(UNIT\|TOTAL))` | "2-DWELLING BRICK RESIDENCE" -> 2 | Bare N-DWELLING (>1 only) |
| P15 | `(\d+)\s+UNITS?\b` (only if >1) | "164 UNITS" -> 164 | Low-priority bare fallback |
| P16 | `\b(ADU\|COACH HOUSE\|ACCESSORY DWELLING\|ADDITIONAL DWELLING UNIT)\b` | "NEW FRAME COACH HOUSE ADU" -> 1 | Always 1 unit |
| P17 | `\bDWELLING\s+UNIT\b` (singular only) | "REAR DWELLING UNIT WITH GARAGE" -> 1 | Always 1 unit |

### Post-Extraction

- **Cross-permit unit inheritance** (Python only, in `extract.py`): Full building permits with 0 extracted units that reference prior phase permits (via "PERMIT #" or "UNDER #") can inherit the unit count from the referenced permit's description. Revision permits are excluded from inheritance.
- **Sanity cap:** Any result > 1,000 is set to 0 with a console warning
- **PIN normalization:** `normalizePIN()` strips whitespace and sorts multi-PIN lists
- **Deduplication:** Within each calendar year, permits sharing the same normalized PIN (or address fallback) are collapsed, keeping the one with the highest extracted unit count

---

## Improvement History

Two systematic improvement cycles have been completed. See:
- [EXTRACTION_WORK_LOG.md](./EXTRACTION_WORK_LOG.md) -- detailed record of all changes, experiments, and findings
- [IMPROVEMENT_GUIDE.md](./IMPROVEMENT_GUIDE.md) -- step-by-step methodology for future improvement cycles
