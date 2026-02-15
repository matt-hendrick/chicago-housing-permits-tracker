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

Single HTML file (~745 lines), no build step. Dependencies loaded via CDN:

- **Leaflet 1.9.4** — map rendering
- **Leaflet.heat 0.2.0** — heatmap layer
- **Chart.js 4.4.1** — trend charts
- **Google Fonts** — DM Sans (UI), JetBrains Mono (numbers)
- **Carto Dark** — basemap tiles

### Data Sources

| Dataset                | Endpoint                                                    | Update Frequency |
| ---------------------- | ----------------------------------------------------------- | ---------------- |
| Building Permits       | `https://data.cityofchicago.org/resource/ydr8-5enu.json`    | Daily            |
| Ward Boundaries (2023) | `https://data.cityofchicago.org/resource/p293-wvbd.geojson` | Static           |

No API token required (public access). The app fetches up to 200,000 permits per query in batches of 50,000.

### File Location

`chicago-permits-map.html` — open directly in any modern browser, no server required.

---

## Data Discrepancy Analysis

### The Benchmark

Steven Vance of [Chicago Cityscape](https://www.chicagocityscape.com/) manually audits every new construction permit and publishes accurate unit counts. His [February 2025 article](https://www.stevencanplan.com/2025/02/fair-share-how-many-new-homes-were-permitted-in-your-chicago-ward/) provides ground truth for 2022–2024:

| Year      | Vance (audited) | Our Estimate | Accuracy |
| --------- | --------------- | ------------ | -------- |
| 2022      | 7,574           | 6,711        | 88.6%    |
| 2023      | 4,498           | 4,105        | 91.3%    |
| 2024      | 4,360           | 3,178        | 72.9%    |
| **Total** | **16,432**      | **13,994**   | **85.2%**|

After a systematic improvement effort (see [EXTRACTION_WORK_LOG.md](./EXTRACTION_WORK_LOG.md)), overall accuracy went from 85.0% to 85.2%. The composition changed significantly: many false positives were eliminated (Section 504 ADA references, revision permits, caissons-only permits) while new patterns captured previously-missed units. The 2024 decline is explained below.

### Why We Undercount (False Negatives)

These are permits where real housing units exist but our regex fails to extract them:

1. **Data completeness gaps.** Some wards have permits missing from the Chicago Data Portal entirely. Ward 34 in 2022 has 814 units in Vance's data but only 7 permits in our dataset (all non-residential). This accounts for ~800 units alone.

2. **Full building permits omitting unit counts.** Large projects sometimes have descriptions like "FULL BUILDING PERMIT FOR NEW CONSTRUCTION OF A 72-STORY HIGH RISE RESIDENTIAL BUILDING. INCLUDES PROPOSED ERS." without stating the unit count. The 635-unit project at 462 E North Water (Ward 42, 2024) is one example.

3. **Implicit unit counts from external context.** Vance cross-references zoning applications, aldermanic records, and building plans. A permit saying "ERECT 3 STORY BRICK BUILDING" might be 3 units or 1 — Vance knows from context, our regex returns 0.

4. **Townhouse/rowhouse clusters.** A single permit might say "CONSTRUCT TOWNHOUSE" without specifying it's one of 6 on the same block. Vance aggregates these from multiple data sources.

### Why We Might Overcount (Known Sources)

1. **Multi-phase permits across years.** A DDS project often has caissons (year 1), foundation/superstructure (year 1 or 2), and full building (year 2 or 3) — all stating the same unit count. Within a year, PIN dedup collapses them. Across years, the same project's units can get counted twice. The caissons-only filter helps but doesn't eliminate all phase duplication.

2. **Ward 25 persistent overcount.** Ward 25 is overcounted in all three years (+392, +291, +99). Root cause: multiple phase permits for the same large projects (e.g., 1101 W Van Buren, 298 DU) appearing across years.

### Previously Fixed Overcounting Bugs

These were bugs in earlier versions, now resolved. Documenting them to prevent regression:

1. **"US8000 DUAL" → 8,000 units.** The D.U. pattern matched "DU" in "DUAL". Fixed by requiring word boundary after "U".
2. **Section 504 ADA references.** "SECTION 504 DWELLING UNITS" (an accessibility code reference, not a unit count) was being parsed as 504 units. Fixed with a prefix check.
3. **Sub-permits referencing building size.** Plumbing, electrical, fire alarm, and sprinkler permits for large buildings often mention total unit count. Filtered by skip patterns.
4. **Hoist/crane permits.** "HOIST PERMIT FOR CHAMPION US8000" was being parsed as 8,000 units. Added "HOIST" to skip list.
5. **Caissons-only phase permits.** Early-phase permits stating the full unit count. Now filtered (unless description also says "FULL BUILDING/PERMIT").
6. **Revision permits buried after DDS prefix.** Old code only caught revisions at start of string. Now catches `REVISION TO PERMIT` anywhere.

### Remaining Known Limitations

- **Dedup fails when PIN is empty.** Falls back to address matching, which can fail if street formatting differs between permits for the same parcel.
- **Cross-year dedup is not attempted.** It was tried and abandoned — dropped accuracy from 98.3% to 69.7%. Many same-PIN permits across years are different phases that Vance counts in the year they were filed.
- **Foundation permits not always detectable.** We skip descriptions starting with "FOUNDATION" or containing "FOUNDATION(S) ONLY/PERMIT/PHASE", but broader phase permit filtering (SHALLOW FOUNDATION, PARTIAL SUPERSTRUCTURE) proved too aggressive.
- **Ward boundaries are 2023 redistricting.** Not appropriate for precise pre-2023 ward analysis (though the permits dataset's `ward` field reflects the ward at time of issuance).
- **No coach house/ADU exclusion.** Vance excludes these since they're only allowed in pilot areas. We count them.
- **Sanity cap at 1,000 units** catches most parsing errors but could theoretically zero out a legitimate mega-project permit (none exist yet in Chicago at that scale for a single permit).
- **Accuracy-precision tradeoff.** Some correct fixes (removing false positives) actually lowered the raw accuracy number for 2024 because the old code had false positives that accidentally compensated for missing data.

---

## Current Regex Engine

### Skip Filters (applied first)

Permits matching these patterns return 0 units immediately:

| Filter                   | Pattern                                                                                                   | Rationale                                                 |
| ------------------------ | --------------------------------------------------------------------------------------------------------- | --------------------------------------------------------- |
| Non-residential start    | `^(SCAFFOLD\|SIGN \|CANOPY\|AWNING\|CRANE\|ELEVATOR\|FIRE ALARM\|MECHANICAL \|HVAC\|LINE VOLTAGE\|HOIST)` | Equipment/infrastructure permits                          |
| Interior work            | `^(INTERIOR DEMOLITION\|INTERIOR RENOVATION\|INTERIOR ALTERATION\|REPAIR \|REPLACE \|TUCKPOINT)`          | No net new units                                          |
| Revision (start)         | `^REVIS(ION\|E)\b`                                                                                        | Modifies existing permits; catches "REVISE LAYOUT..."     |
| Revision (anywhere)      | `\bREVISION\s+TO\s+PERMIT\b`                                                                              | Catches DDS-prefixed revision permits                     |
| Foundation only          | `\bFOUNDATIONS?\s*(ONLY\|PERMIT\|PHASE)\b` (unless `FULL BUILDING/PERMIT`)                                | Multi-phase; superstructure permit will capture units      |
| Foundation start         | `^FOUNDATIONS?\b`                                                                                          | Same as above (singular or plural)                        |
| Caissons only            | `\bCAISSONS?\s+ONLY\b` (unless `FULL BUILDING/PERMIT`)                                                    | Early phase permits — prevents cross-year double-counting |
| Sub-permits              | `^(ELECTRICAL\|PLUMBING\|FIRE ALARM\|FIRE SUPPRESSION\|SPRINKLER\|VENTILATION\|HVAC)`                     | Trade-specific permits referencing building size           |
| Sub-permit "FOR"         | `\b(ELECTRICAL\|PLUMBING\|FIRE ALARM\|ELEVATOR)\s+(WORK\s+)?FOR\b` (unless `ERECT`)                       | "ELECTRICAL FOR 500 UNIT BUILDING"                        |
| Cell tower/antenna/solar | `\b(CELL TOWER\|ANTENNA\|SOLAR)\b`                                                                        | Not residential                                           |
| Parking (no residential) | `\b(PARKING GARAGE\|PARKING STRUCTURE\|PARKING DECK)\b` (unless residential indicators present)            | Skip pure parking structures, allow mixed-use             |

### Extraction Patterns (applied in priority order)

| #    | Pattern                                                             | Example Match                          | Notes                                        |
| ---- | ------------------------------------------------------------------- | -------------------------------------- | -------------------------------------------- |
| P1a  | `(\d+)\s*DWELLING\s*UNIT`                                           | "6 DWELLING UNITS" → 6                | Primary pattern; checks for "SECTION" prefix to avoid Section 504 ADA false positive |
| P1b  | `(\d+)\s*D\.?\s*U\.?(?:\s\|,\|;\|\.\|'\|$)`                         | "3 DU'S PER PLANS" → 3                | Includes apostrophe terminator               |
| P2   | `(\d+)[\s-]*UNITS?\s+(BUILDING\|RESIDENTIAL\|MIXED-USE\|...)`       | "32 UNIT MULTI-FAMILY" → 32           | Expanded qualifiers: MULTI-FAMILY, SENIOR, INDEPENDENT, AFFORDABLE, HIGH-RISE, LIVE-WORK, TRANSIT, WORKFORCE, SRO, APARTMENT, TOWNHOME, TOWNHOUSE, SPRINKLERED, MODULAR |
| P2b  | `\d+[\s-]*STOR(Y\|IES)\s*/\s*(\d+)\s*UNIT`                         | "4 STORY/32 UNIT RESIDENTIAL" → 32    | Slash separator between STORY and UNIT       |
| P2c  | `(\d+)[\s-]*UNITS?\s*,`                                             | "386 UNITS, PARKING GARAGE" → 386     | Comma after UNIT(S)                          |
| P3   | `CONTAIN(?:ING\|S)\s+(\d+)\s+(UNIT\|APARTMENT\|RESIDENTIAL)`        | "CONTAINING 8 UNITS" → 8              |                                              |
| P3b  | `(\d+)\s+TOTAL\s+(?:RESIDENTIAL\s+)?UNITS?`                         | "81 TOTAL RESIDENTIAL UNITS" → 81     |                                              |
| P4   | `(\d+)[\s-]*FLAT`                                                   | "3-FLAT" → 3                          | Chicago-specific terminology                 |
| P5   | `(\d+)\s*CONDO(?:MINIUM)?\s*UNIT`                                   | "4 CONDO UNITS" → 4                   |                                              |
| P6   | `(\d+)\s+(?:RESIDENTIAL\s+)?APA?RT(?:MENT\|EMENT)`                  | "6 UNIT APARMENT" → 6                 | Handles misspellings (APARMENT, APARTEMENT)  |
| P7   | `(\d+)\s+RESIDENTIAL\s+UNIT`                                        | "8 RESIDENTIAL UNITS" → 8             |                                              |
| P8   | `(\d+)\s+(TOWN\|ROW)[\s-]*(HOUSE\|HOME)`                            | "3 TOWNHOUSES" → 3                    |                                              |
| P8b  | `(\d+)\s+SRO\b`                                                     | "28 SRO UNITS" → 28                   | Single Room Occupancy                        |
| P9   | `\d+\s+STOR(Y\|IES).+?(\d+)\s+(DWELLING\|D.U.)`                     | "3 STORY 2 DWELLING UNIT" → 2         | Story count first, then units                |
| P9b  | `\((\d+)\s+(UNITS?\|DWELLING\|APARTMENT\|D.U.)\)`                   | "(196 DWELLING UNITS)" → 196          | Parenthesized unit count                     |
| P10a | Compound word-numbers + `HUNDRED`                                   | "ONE HUNDRED TEN DWELLING UNIT" → 110 | Parses N HUNDRED M patterns                  |
| P10b | `(word_number)\s*[-\s]?(dwelling\|d.u\|flat\|units?)`               | "THREE UNIT RESIDENTIAL" → 3          | Covers one through hundred, now matches `units?` |
| P12  | `SINGLE[\s-]*FAMILY\|S.F.R.\|...`                                   | "SINGLE FAMILY HOME" → 1              | Always 1 unit                                |
| P13  | `(ERECT\|CONSTRUCT\|BUILD).*?(RESIDENTIAL\|RESIDENCE\|HOME\|HOUSE)` | "ERECT RESIDENCE" → 1                 | Fallback, no explicit count                  |
| P14  | `PROPOSED.*?(\d+)\s*(DWELLING\|D.U.)`                               | "PROPOSED 6 DWELLING" → 6             |                                              |
| P15  | `(\d+)\s+UNITS?\b` (only if >1)                                     | "164 UNITS OF WHICH 80 ARE EFFICIENCY" → 164 | Low-priority bare fallback; safe because sub-permit skip filters already ran |

### Post-Extraction

- **Sanity cap:** Any result > 1,000 is set to 0 with a console warning
- **PIN normalization:** `normalizePIN()` strips all whitespace and sorts multi-PIN lists, so "1710318068 | 1710318069" and "1710318068|1710318069" resolve to the same dedup key
- **Deduplication:** Within each calendar year, permits sharing the same normalized PIN (or address fallback) are collapsed, keeping the one with the highest extracted unit count

---

## Improvement History

A systematic improvement effort was undertaken using Python-based tooling. For the full record of what was tried, what worked, what was abandoned, and why, see [EXTRACTION_WORK_LOG.md](./EXTRACTION_WORK_LOG.md).

## Iterative Improvement Guide for Agents

See [IMPROVEMENT_GUIDE.md](./IMPROVEMENT_GUIDE.md) for the step-by-step methodology (written for future improvement cycles).
