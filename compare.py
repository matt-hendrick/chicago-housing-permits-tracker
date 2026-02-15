#!/usr/bin/env python3
"""Compare extraction results against Vance's ground truth."""

import json
import sys
import os

# Change to script directory
os.chdir(os.path.dirname(os.path.abspath(__file__)))

from extract import run_extraction, run_extraction_multi

with open("ground_truth.json") as f:
    truth = json.load(f)


def run_comparison(years=None):
    if years is None:
        years = ["2022", "2023", "2024"]

    overall_ours = 0
    overall_truth = 0

    # Process all years together so cross-year permit references work
    all_results = run_extraction_multi(years)

    for year in years:
        result = all_results[year]
        t = truth[year]
        ratio = (result["total_units"] / t["total_units"] * 100) if t["total_units"] else 0

        overall_ours += result["total_units"]
        overall_truth += t["total_units"]

        print(f"\n{'='*60}")
        print(f"  {year}")
        print(f"{'='*60}")
        print(f"  Ours: {result['total_units']:,}  |  Truth: {t['total_units']:,}  |  Ratio: {ratio:.1f}%")
        print(f"  Gap: {result['total_units'] - t['total_units']:+,} units")
        print(f"  Raw permits: {result['raw_count']:,}  |  After dedup: {result['deduped_count']:,}")

        # Per-ward deltas
        deltas = []
        for ward_str, true_count in t["by_ward"].items():
            ward_int = int(ward_str)
            ours = result["ward_totals"].get(ward_int, {}).get("units", 0)
            delta = ours - true_count
            pct = (ours / true_count * 100) if true_count else (100 if ours == 0 else 999)
            deltas.append({
                "ward": ward_str,
                "ours": ours,
                "truth": true_count,
                "delta": delta,
                "pct": pct,
            })

        deltas.sort(key=lambda d: d["delta"])

        print(f"\n  Biggest undercounts:")
        for d in deltas[:10]:
            if d["delta"] < 0:
                print(f"    Ward {d['ward']:>2}: ours={d['ours']:>5}  truth={d['truth']:>5}  delta={d['delta']:>+5}  ({d['pct']:.0f}%)")

        overcounts = [d for d in deltas if d["delta"] > 0]
        if overcounts:
            print(f"\n  Overcounts:")
            for d in sorted(overcounts, key=lambda x: -x["delta"])[:5]:
                print(f"    Ward {d['ward']:>2}: ours={d['ours']:>5}  truth={d['truth']:>5}  delta={d['delta']:>+5}  ({d['pct']:.0f}%)")

    if len(years) > 1:
        overall_ratio = (overall_ours / overall_truth * 100) if overall_truth else 0
        print(f"\n{'='*60}")
        print(f"  OVERALL ({'-'.join(years)})")
        print(f"{'='*60}")
        print(f"  Ours: {overall_ours:,}  |  Truth: {overall_truth:,}  |  Ratio: {overall_ratio:.1f}%")
        print(f"  Gap: {overall_ours - overall_truth:+,} units")


if __name__ == "__main__":
    years = sys.argv[1:] if len(sys.argv) > 1 else None
    run_comparison(years)
