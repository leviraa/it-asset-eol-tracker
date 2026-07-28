# IT Asset EOL Tracker

A mock IT asset inventory + end-of-life alerting tool. Built to practice the
kind of ITAM/CMDB work that shows up in bank IT security & compliance
roles: tracking which servers, desktops, databases, and applications are
running unsupported software before an auditor — or an attacker — finds
out first.

## What's in here

- **`generate_asset_inventory.py`** — generates a 220-row fake asset
  inventory for a fictional bank, with realistic asset types,
  software/version combinations, and end-of-life dates. Real products
  (Windows Server, SQL Server, Ubuntu, RHEL, etc.) use their actual,
  publicly documented EOL / extended-support dates; a handful of
  fictional in-house apps fill in the near-term risk window.
- **`eol_alert_report.py`** — reads the CSV, flags anything overdue or
  within 90 days of end-of-life, prints a summary by department, and can
  export a "worklist" CSV of just the at-risk assets.
- **`asset_inventory.csv`** — sample output from the generator.
- **`powerbi_build_guide.md`** — DAX measures and visual setup steps for
  the companion Power BI dashboard (Days Until EOL, Risk Category, plus
  cards / bar chart / color-coded table).

## Running it

Standard library only — no installs needed.

```bash
python3 generate_asset_inventory.py --rows 250 --seed 7
python3 eol_alert_report.py --csv asset_inventory.csv --export
```

## The risk model

Every asset gets a Risk Category based on days until its EOL date:

| Category | Meaning |
|---|---|
| Overdue  | already past end-of-life |
| Critical | 30 days or less remaining |
| Warning  | 31–90 days remaining |
| OK       | more than 90 days remaining |

Same logic in Python (the alert script) and in Power BI (a DAX measure),
so the numbers agree no matter where you're looking at them.

## Power BI dashboard

Screenshot/export to go here once built — see `powerbi_build_guide.md`
for the exact steps (two DAX measures, summary cards, a by-department bar
chart, and a sortable, color-coded table).

## Why this matters

Unsupported software isn't just tech debt — it's a specific line item in
security and compliance audits (PCI DSS, SOX, etc.) and something
cyber-insurance underwriters check for. This tracker turns "some of our
stuff might be old" into a dated, prioritized list.
