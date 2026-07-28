"""
IT Asset EOL Tracker — EOL alert & summary report
==================================================

Reads the asset inventory CSV and flags everything that's already past
end-of-life or within N days of it (default 90) — this is the same logic
a scheduled CMDB job would run to page a team before an audit finds it
for them.

Usage:
    python eol_alert_report.py
    python eol_alert_report.py --csv asset_inventory.csv --days 60 --export
"""

import argparse
import csv
from collections import defaultdict
from datetime import date, datetime


def parse_date(s):
    return datetime.strptime(s, "%Y-%m-%d").date()


def risk_category(days_until_eol, critical_cutoff, warning_cutoff):
    if days_until_eol < 0:
        return "Overdue"
    if days_until_eol <= critical_cutoff:
        return "Critical"
    if days_until_eol <= warning_cutoff:
        return "Warning"
    return "OK"


def main():
    parser = argparse.ArgumentParser(description="Flag IT assets nearing or past end-of-life.")
    parser.add_argument("--csv", default="asset_inventory.csv")
    parser.add_argument("--days", type=int, default=90, help="outer alert window in days (Warning cutoff)")
    parser.add_argument("--critical-days", type=int, default=30, help="Critical cutoff in days")
    parser.add_argument("--export", action="store_true", help="write flagged rows to at_risk_assets.csv")
    args = parser.parse_args()

    today = date.today()

    with open(args.csv, newline="") as f:
        rows = list(csv.DictReader(f))

    for row in rows:
        eol = parse_date(row["EOLDate"])
        days_left = (eol - today).days
        row["DaysUntilEOL"] = days_left
        row["RiskCategory"] = risk_category(days_left, args.critical_days, args.days)

    at_risk = [r for r in rows if r["RiskCategory"] != "OK"]
    at_risk.sort(key=lambda r: r["DaysUntilEOL"])

    print(f"IT Asset EOL Tracker — Alert Summary (run date: {today.isoformat()})")
    print("=" * 64)
    print(f"Total assets scanned: {len(rows)}")

    counts = defaultdict(int)
    for r in rows:
        counts[r["RiskCategory"]] += 1
    for cat in ["Overdue", "Critical", "Warning", "OK"]:
        print(f"  {cat:<10}: {counts[cat]}")

    prod_at_risk = [r for r in at_risk if r["Environment"] == "Production"]
    print()
    print(f"At-risk assets (Overdue + Critical + Warning): {len(at_risk)}"
          f"   ({len(prod_at_risk)} of those are Production)")

    dept_counts = defaultdict(int)
    for r in at_risk:
        dept_counts[r["Department"]] += 1
    print()
    print("At-risk by department:")
    for dept, c in sorted(dept_counts.items(), key=lambda kv: -kv[1]):
        print(f"  {dept:<24}{c}")

    print()
    print(f"Most urgent (top 15 of {len(at_risk)}):")
    header = f"  {'Asset':<38}{'Department':<22}{'Software':<30}{'Days':>6}  Risk"
    print(header)
    print("  " + "-" * (len(header) - 2))
    for r in at_risk[:15]:
        sw = f"{r['Software']} {r['SoftwareVersion']}"
        print(f"  {r['AssetName'][:37]:<38}{r['Department'][:21]:<22}{sw[:29]:<30}"
              f"{r['DaysUntilEOL']:>6}  {r['RiskCategory']}")

    if args.export:
        out_path = "at_risk_assets.csv"
        fieldnames = list(rows[0].keys())
        with open(out_path, "w", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(at_risk)
        print(f"\nFlagged assets exported to {out_path} ({len(at_risk)} rows)")


if __name__ == "__main__":
    main()
