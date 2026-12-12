# Tableau Public Setup & FIXED LOD Formulas

Connect **Tableau Public Desktop** (`Connect -> Text File`) to **`data/mart_saas_mrr_monthly.csv`** (produced by `python -m saas.pipeline`).

---

## Calculated Fields (Paste Directly into Tableau)

```text
// 1. Cohort Initial Accounts (FIXED LOD)
{FIXED [Signup Month] : COUNTD(IF [Months Since Signup] = 0 AND [Current Mrr] > 0 THEN [Account Id] END)}

// 2. Cohort Initial MRR (FIXED LOD)
{FIXED [Signup Month] : SUM(IF [Months Since Signup] = 0 THEN [Current Mrr] ELSE 0 END)}

// 3. Logo Retention %
COUNTD(IF [Current Mrr] > 0 THEN [Account Id] END) / MAX([Cohort Initial Accounts])

// 4. Net Dollar Retention % (NDR / Cohort NRR)
SUM([Current Mrr]) / MAX([Cohort Initial MRR])

// 5. Monthly Starting MRR
SUM([Prev Mrr])

// 6. Monthly Expansion MRR
SUM(IF [Mrr Movement Type] = "Expansion" THEN [Mrr Delta] ELSE 0 END)

// 7. Monthly Contraction MRR
SUM(IF [Mrr Movement Type] = "Contraction" THEN ABS([Mrr Delta]) ELSE 0 END)

// 8. Monthly Churn MRR
SUM(IF [Mrr Movement Type] = "Churn" THEN ABS([Mrr Delta]) ELSE 0 END)

// 9. Net Revenue Retention (NRR %)
([Monthly Starting MRR] + [Monthly Expansion MRR] - [Monthly Contraction MRR] - [Monthly Churn MRR])
/ NULLIF([Monthly Starting MRR], 0)
```

---

## 3-View Cockpit Shelf Layout

1. **View 1 — Executive KPI & Monthly MRR Waterfall:**
   - **Columns:** `Billing Month` (Month discrete/continuous)
   - **Rows:** Measure Values (`New MRR`, `Expansion MRR`, `-Contraction MRR`, `-Churn MRR`) as stacked Gantt/Bar + Dual-Axis `NRR %` line (`100%` reference line).
2. **View 2 — Triangular Cohort Retention Heatmap:**
   - **Rows:** `Signup Month` (Month discrete)
   - **Columns:** `Months Since Signup` (Dimension)
   - **Color & Text:** `Net Dollar Retention %` (or toggle parameter to `Logo Retention %`).
3. **View 3 — Early-Warning Churn Matrix:**
   - **Filter:** Active accounts in latest billing window (`Current Mrr > 0`)
   - **Columns:** `Monthly Active Features` · **Rows:** `High Severity Tickets`
   - **Size:** `SUM(Current Mrr)` · **Color:** `Churn Next Month Flag` / Risk Tier.
