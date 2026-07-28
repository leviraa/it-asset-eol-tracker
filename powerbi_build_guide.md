# Power BI Build Guide — IT Asset EOL Tracker

Reference doc to keep open next to Power BI Desktop. Covers: importing the
CSV, the two required DAX measures, and the four visuals.

## 1. Import the data

1. Power BI Desktop → **Home → Get Data → Text/CSV**
2. Browse to `asset_inventory.csv` → **Load**
3. In **Table view**, click through `InstallDate`, `LastPatchedDate`,
   `EOLDate` and confirm each is typed as **Date** (Column tools → Data
   type). Power BI usually infers this correctly from `YYYY-MM-DD`, but
   check — a measure like `DATEDIFF` silently misbehaves on a text column.

## 2. The two required measures

Table view or Report view → select the `asset_inventory` table → **New
Measure**.

**Days Until EOL**
```DAX
Days Until EOL = DATEDIFF(TODAY(), MAX('asset_inventory'[EOLDate]), DAY)
```
Negative = already past its end-of-life date. This reads correctly at
row-level inside a Table visual: the table gives each row its own filter
context, so `MAX(EOLDate)` resolves to that one asset's date rather than
the whole column's max.

**Risk Category**
```DAX
Risk Category =
VAR DaysLeft = [Days Until EOL]
RETURN
    SWITCH(
        TRUE(),
        DaysLeft < 0,  "Overdue",
        DaysLeft <= 30, "Critical",
        DaysLeft <= 90, "Warning",
        "OK"
    )
```

## 3. Optional third measure, just for coloring

Text-based conditional formatting is far more reliable when it's driven by
an actual color value rather than a rule per string. This isn't one of the
two required measures — it just makes step 5 a one-click setup.

```DAX
Risk Color =
SWITCH(
    [Risk Category],
    "Overdue",  "#E81123",
    "Critical", "#FF8C00",
    "Warning",  "#FFC000",
    "#107C10"
)
```

## 4. Cards — summary row

Insert three **Card** visuals, one measure each:

```DAX
Total Assets = COUNTROWS('asset_inventory')

Overdue Assets =
CALCULATE(COUNTROWS('asset_inventory'), FILTER('asset_inventory', [Risk Category] = "Overdue"))

Critical Assets =
CALCULATE(COUNTROWS('asset_inventory'), FILTER('asset_inventory', [Risk Category] = "Critical"))
```
The `FILTER` forces row-by-row evaluation of the `Risk Category` measure
(context transition) — without it, `CALCULATE` can't filter on a measure
directly.

## 5. Bar chart — at-risk assets by department

1. Insert a **Clustered bar chart**
2. Axis: `Department`
3. Values: `Total Assets`
4. Add a **visual-level filter**: `Risk Category` **is not** `OK`
5. *Optional:* drag `Risk Category` into **Legend** to stack each
   department's bar by Overdue/Critical/Warning — shows which departments
   have the most *urgent* risk, not just the most assets. The legend will
   sort alphabetically by default (Critical, Overdue, Warning); if that
   bugs you, the fix is a duplicate `Risk Category` calculated **column**
   paired with a numeric sort column set via Sort by Column — but this is
   genuinely optional polish, not required for the exercise.

## 6. Table — sortable, color-coded by risk

1. Insert a **Table** visual
2. Columns: `AssetName`, `Department`, `Software`, `SoftwareVersion`,
   `Environment`, `Criticality`, `EOLDate`, `Days Until EOL`,
   `Risk Category`
3. Click the `Days Until EOL` header to sort ascending — most urgent
   floats to the top. That sort is itself the "alerting" behavior.
4. Color it: select the `Risk Category` column → Format pane (paint
   roller) → **Conditional formatting → Background color**
   - Format style: **Field value**
   - Based on field: `Risk Color`
   - (If your version doesn't expose "Field value" for a text column, use
     **Rules** instead and manually map "Overdue"/"Critical"/"Warning"/"OK"
     to the same four colors.)

## 7. Optional polish

- Slicers for `Department` and `Environment` to filter the whole page
- A text box at the top with the run date and a one-line takeaway (e.g.
  total at-risk count) — small thing, reads as more "production dashboard"
  than "class project"

## Why this exercise maps to the actual job

CMDB and ITAM are related but distinct: the **CMDB** is the system of
record for what's deployed and how it relates to other things (this
server hosts that app, which depends on that database); **ITAM** manages
each asset's lifecycle end to end — procurement, licensing, refresh, and
retirement. A well-run shop keeps these integrated so a technical view
(what's running) and a financial/contractual view (what's owned, licensed,
due for renewal) point at the same records.

The reason a bank specifically staffs this: running unsupported software
isn't just a "nice to modernize" item, it's a named line item in security
and compliance audits. No more vendor security patches means a growing
list of unpatched, disclosed vulnerabilities sitting on production
systems — and regulators, PCI DSS/SOX-style audits, and cyber-insurance
underwriters all specifically check for supported software versions. This
tracker is the artifact that turns "we think some stuff might be old"
into a specific, dated, prioritized list — which is the actual job.
