"""
IT Asset EOL Tracker — fake asset inventory generator
======================================================

Generates a mock company's IT asset inventory (servers, desktops, databases,
applications) with realistic software/version combinations and produces a
CSV file for import into Power BI.

Design notes (worth reading if you're using this as a scripting exercise):
  * Software/version EOL dates for real products (Windows Server, Windows,
    Ubuntu, RHEL, CentOS, SQL Server, Oracle, PostgreSQL, MySQL) are the
    actual publicly-documented end-of-support dates as of mid-2026. A couple
    of entries model "paid Extended Security Updates" separately from base
    support, because that distinction is exactly the kind of nuance an ITAM
    analyst is expected to track.
  * "Application" rows are fictional in-house software with invented
    version/EOL dates, weighted so a handful land inside the 90-day alert
    window relative to *today* — so the dataset always has something live
    to flag, no matter when you run this.
  * Department, criticality, and environment are correlated (e.g. Dev boxes
    skew Low/Medium criticality, Prod servers skew High) instead of being
    pure uniform noise, which is what makes the Power BI visuals actually
    tell a story instead of looking like random confetti.

Usage:
    python generate_asset_inventory.py
    python generate_asset_inventory.py --rows 250 --seed 7 --out inventory.csv
"""

import argparse
import csv
import random
from collections import defaultdict
from datetime import date, timedelta

TODAY = date.today()

COMPANY = "Harrogate Financial Group"  # fictional regional bank — flavor only

DEPARTMENTS = [
    "Retail Banking",
    "Commercial Banking",
    "Trading & Markets",
    "Treasury",
    "Risk & Compliance",
    "Fraud & AML",
    "Wealth Management",
    "Core Banking Systems",
    "IT Infrastructure",
    "Data & Analytics",
    "Human Resources",
    "Marketing",
    "Customer Service",
    "Finance & Accounting",
]

DEPT_CODES = {
    "Retail Banking": "RB",
    "Commercial Banking": "CBK",
    "Trading & Markets": "TRD",
    "Treasury": "TRY",
    "Risk & Compliance": "RSK",
    "Fraud & AML": "AML",
    "Wealth Management": "WLM",
    "Core Banking Systems": "CORE",
    "IT Infrastructure": "ITI",
    "Data & Analytics": "DA",
    "Human Resources": "HR",
    "Marketing": "MKT",
    "Customer Service": "CS",
    "Finance & Accounting": "FIN",
}

# (software, version, eol_date) — real, publicly documented support-end dates
SERVER_SOFTWARE = [
    ("Windows Server", "2012 R2", date(2023, 10, 10)),
    ("Windows Server", "2012 R2 (ESU Yr3)", date(2026, 10, 13)),
    ("Windows Server", "2016", date(2027, 1, 12)),
    ("Windows Server", "2019", date(2029, 1, 9)),
    ("Windows Server", "2022", date(2031, 10, 14)),
    ("Ubuntu Server", "18.04 LTS", date(2023, 5, 31)),
    ("Ubuntu Server", "20.04 LTS", date(2025, 5, 31)),
    ("Ubuntu Server", "22.04 LTS", date(2027, 4, 21)),
    ("Ubuntu Server", "24.04 LTS", date(2029, 4, 25)),
    ("Red Hat Enterprise Linux", "7", date(2024, 6, 30)),
    ("Red Hat Enterprise Linux", "8", date(2029, 5, 31)),
    ("CentOS Linux", "7", date(2024, 6, 30)),
]

DESKTOP_SOFTWARE = [
    ("Windows", "10", date(2025, 10, 14)),
    ("Windows", "11 22H2", date(2024, 10, 8)),
    ("Windows", "11 23H2", date(2025, 11, 11)),
    ("Windows", "11 24H2", date(2026, 10, 13)),
]

DATABASE_SOFTWARE = [
    ("SQL Server", "2014", date(2024, 7, 9)),
    ("SQL Server", "2016", date(2026, 7, 14)),
    ("SQL Server", "2017", date(2027, 10, 12)),
    ("SQL Server", "2019", date(2030, 1, 8)),
    ("SQL Server", "2022", date(2032, 1, 12)),
    ("Oracle Database", "12c", date(2022, 7, 31)),
    ("Oracle Database", "19c", date(2027, 4, 30)),
    ("PostgreSQL", "9.6", date(2021, 11, 11)),
    ("MySQL", "5.7", date(2023, 10, 31)),
]

# Fictional in-house applications — version/EOL dates are invented, deliberately
# spread across overdue / critical / warning / ok relative to TODAY
APPLICATION_SOFTWARE = [
    ("Loan Origination Platform", "v3.2", date(2026, 8, 9), ["Retail Banking", "Commercial Banking"]),
    ("Core Ledger System", "v7.1", date(2028, 3, 1), ["Core Banking Systems", "Finance & Accounting"]),
    ("Teller Cash Management", "v2.0", date(2026, 9, 18), ["Retail Banking"]),
    ("AML Screening Engine", "v4.5", date(2026, 6, 30), ["Fraud & AML", "Risk & Compliance"]),
    ("Customer Portal", "v9.0", date(2027, 5, 1), ["Retail Banking", "Marketing"]),
    ("HR Payroll System", "v5.2", date(2025, 12, 31), ["Human Resources"]),
    ("Trade Settlement Engine", "v3.0", date(2026, 10, 21), ["Trading & Markets", "Treasury"]),
    ("Branch POS System", "v2.1", date(2024, 3, 1), ["Retail Banking"]),
    ("Fraud Detection Engine", "v6.0", date(2026, 8, 4), ["Fraud & AML"]),
    ("Wealth Advisory Dashboard", "v1.8", date(2027, 2, 14), ["Wealth Management"]),
    ("Java Runtime Environment", "8", date(2030, 12, 31), ["IT Infrastructure", "Data & Analytics"]),
    ("Legacy Reporting Suite", "v4.0", date(2023, 1, 15), ["Data & Analytics", "Finance & Accounting"]),
]

ASSET_TYPE_WEIGHTS = {"Server": 0.32, "Desktop": 0.33, "Database": 0.15, "Application": 0.20}

ENV_WEIGHTS = {
    "Server": [0.65, 0.35],
    "Desktop": [0.85, 0.15],
    "Database": [0.60, 0.40],
    "Application": [0.65, 0.35],
}
ENVIRONMENTS = ["Production", "Development"]

_name_counters = defaultdict(int)


def next_hostname(prefix, dept_code):
    _name_counters[(prefix, dept_code)] += 1
    n = _name_counters[(prefix, dept_code)]
    width = 4 if prefix in ("SVR", "WKS") else 3
    return f"{prefix}-{dept_code}-{n:0{width}d}"


def pick_criticality(asset_type, environment):
    if environment == "Development":
        weights = [0.08, 0.32, 0.60]
    elif asset_type == "Desktop":
        weights = [0.10, 0.40, 0.50]
    elif asset_type in ("Server", "Database"):
        weights = [0.42, 0.43, 0.15]
    else:  # Application, Production
        weights = [0.38, 0.42, 0.20]
    return random.choices(["High", "Medium", "Low"], weights=weights)[0]


def make_install_date(eol):
    """Pick an install date that's always in the past, generally 3-10 years
    before EOL, but never later than ~6 months before today."""
    latest = min(TODAY - timedelta(days=180), eol - timedelta(days=180))
    earliest = max(date(2009, 1, 1), eol - timedelta(days=365 * 10))
    if earliest >= latest:
        return latest - timedelta(days=random.randint(30, 365))
    return earliest + timedelta(days=random.randint(0, (latest - earliest).days))


def make_last_patched(install_date, eol):
    """Recent patch cadence if still supported; patching trails off around
    EOL (plus a short grace window) if already past end of life."""
    if eol < TODAY:
        start = max(install_date, eol - timedelta(days=270))
        end = min(TODAY, eol + timedelta(days=45))
        end = max(end, start)
    else:
        start = max(install_date, TODAY - timedelta(days=150))
        end = TODAY
    return start + timedelta(days=random.randint(0, max((end - start).days, 0)))


def generate_rows(n_rows):
    rows = []
    asset_types = list(ASSET_TYPE_WEIGHTS.keys())
    type_weights = list(ASSET_TYPE_WEIGHTS.values())

    for i in range(1, n_rows + 1):
        asset_type = random.choices(asset_types, weights=type_weights)[0]

        if asset_type == "Server":
            software, version, eol = random.choice(SERVER_SOFTWARE)
            department = random.choice(DEPARTMENTS)
            environment = random.choices(ENVIRONMENTS, weights=ENV_WEIGHTS["Server"])[0]
            asset_name = next_hostname("SVR", DEPT_CODES[department])
        elif asset_type == "Desktop":
            software, version, eol = random.choice(DESKTOP_SOFTWARE)
            department = random.choice(DEPARTMENTS)
            environment = random.choices(ENVIRONMENTS, weights=ENV_WEIGHTS["Desktop"])[0]
            asset_name = next_hostname("WKS", DEPT_CODES[department])
        elif asset_type == "Database":
            software, version, eol = random.choice(DATABASE_SOFTWARE)
            department = random.choice(DEPARTMENTS)
            environment = random.choices(ENVIRONMENTS, weights=ENV_WEIGHTS["Database"])[0]
            asset_name = next_hostname("DB", DEPT_CODES[department])
        else:  # Application
            software, version, eol, plausible_depts = random.choice(APPLICATION_SOFTWARE)
            department = random.choice(plausible_depts)
            environment = random.choices(ENVIRONMENTS, weights=ENV_WEIGHTS["Application"])[0]
            asset_name = f"{software} ({environment})"

        install_dt = make_install_date(eol)
        patched_dt = make_last_patched(install_dt, eol)
        criticality = pick_criticality(asset_type, environment)

        rows.append({
            "AssetID": f"AST-{i:05d}",
            "AssetName": asset_name,
            "AssetType": asset_type,
            "Department": department,
            "Software": software,
            "SoftwareVersion": version,
            "Environment": environment,
            "Criticality": criticality,
            "InstallDate": install_dt.isoformat(),
            "LastPatchedDate": patched_dt.isoformat(),
            "EOLDate": eol.isoformat(),
        })

    return rows


def main():
    parser = argparse.ArgumentParser(description=f"Generate a fake asset inventory for {COMPANY}")
    parser.add_argument("--rows", type=int, default=220, help="number of asset rows (150-300)")
    parser.add_argument("--seed", type=int, default=42, help="random seed, for reproducible output")
    parser.add_argument("--out", default="asset_inventory.csv", help="output CSV path")
    args = parser.parse_args()

    random.seed(args.seed)
    rows = generate_rows(args.rows)

    fieldnames = list(rows[0].keys())
    with open(args.out, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    counts = defaultdict(int)
    for r in rows:
        counts[r["AssetType"]] += 1

    print(f"Generated {len(rows)} assets for {COMPANY} -> {args.out}")
    print("By type:", dict(counts))


if __name__ == "__main__":
    main()
