<div align="center">

# SaaS Net Revenue Retention (NRR) & Subscription Cohort Cockpit

[![Python CI](https://github.com/PritamPalit-official/saas-nrr-cohort-cockpit/actions/workflows/ci.yml/badge.svg)](https://github.com/PritamPalit-official/saas-nrr-cohort-cockpit/actions/workflows/ci.yml)
![DuckDB](https://img.shields.io/badge/SQL-DuckDB%20MRR%20Spine-FFF000?logo=duckdb&logoColor=black)
![Tableau Public](https://img.shields.io/badge/Tableau%20Public-LOD%20Ready-E97627?logo=tableau&logoColor=white)
![Streamlit](https://img.shields.io/badge/Streamlit-Interactive%20Cockpit-FF4B4B?logo=streamlit&logoColor=white)

B2B SaaS subscription analytics cockpit built on **DuckDB `GENERATE_SERIES` + `LAG()`** to classify monthly MRR movements (`New`, `Expansion`, `Contraction`, `Churn`, `Reactivation`, `Retained`) with **zero waterfall discrepancy (`0.0`)**, exporting unified `data/mart_saas_mrr_monthly.csv` for **Tableau Public (`FIXED` LODs)** alongside a live **Streamlit NRR Cockpit (`app.py`)**.


**Live Streamlit App:** [https://pritampalit-official-saas-nrr-cohort-cockpit-app-ja1m0d.streamlit.app/](https://pritampalit-official-saas-nrr-cohort-cockpit-app-ja1m0d.streamlit.app/)
</div>

---

## 1. Unified Monthly Grain (`mart_saas_mrr_monthly`)

Built via [`sql/build_mrr_spine.sql`](sql/build_mrr_spine.sql) across **`500` B2B SaaS accounts (`5,453` monthly spine rows)**:
- **Composite Primary Key:** `(account_id, billing_month)` with continuous `GENERATE_SERIES` calendar rows from `signup_month` through `churn_month + 1` so churned accounts cleanly record `current_mrr = 0` against `prev_mrr > 0`.
- **Schema:**
  - *Identifiers & Dimensions:* `account_id`, `billing_month`, `signup_month`, `months_since_signup`, `industry`, `plan_tier`, `seat_count`
  - *MRR Waterfall:* `current_mrr`, `prev_mrr`, `mrr_delta`, `mrr_movement_type`
  - *Engagement & Risk:* `monthly_active_features`, `api_calls_count`, `high_severity_tickets`, `churn_next_month_flag`

---

## 2. Measured SaaS Metrics & Accounting Proof

> *Dataset Note:* `saas/simulate.py` ingests Kaggle RavenStack CSVs automatically when placed in `data/raw/`; when absent, it runs on a schema-identical synthetic `500`-account / `5,453`-spine-row cohort benchmark so `pytest`, CSV export, and Tableau LOD templates work reproducibly offline.

- **Zero-Discrepancy MRR Waterfall (`Starting + New + Expansion + Reactivation - Contraction - Churn == Ending`):**
  - Maximum monthly discrepancy across all `18` billing months: **`$0.00` (`0.0`)**.
  - Latest month (`2025-06`): Ending MRR **`$470,626.36`** | **NRR: `99.31%`** | **GRR: `97.57%`**.
- **Cohort Onboarding Cliff (`v_cohort_retention_nrr`):** Average Month-3 Net Dollar Retention across cohorts dropped to **`94.32%`**.
- **Early-Warning Intervention Pool (`v_early_warning_accounts`):** Accounts flagged `CRITICAL_RISK` (`<= 3` monthly active features & `>= 2` high-severity tickets) represent **`$880,338.84` in annualized ARR** at elevated pre-renewal risk.

| Monthly MRR Waterfall & NRR% | Triangular Logo & Net Dollar Retention | Early-Warning Churn Matrix |
| :---: | :---: | :---: |
| ![MRR Waterfall and NRR](images/mrr_waterfall_and_nrr.png) | ![Cohort Retention Heatmaps](images/cohort_nrr_heatmap.png) | ![Early Warning Churn Matrix](images/early_warning_churn_matrix.png) |

---

## 3. Tableau Public & Streamlit Cockpit Setup

1. **Tableau Public Ready (`data/mart_saas_mrr_monthly.csv`):** Open Tableau Public Desktop, connect to `data/mart_saas_mrr_monthly.csv`, and paste the exact **`FIXED` LOD** formulas and shelf layouts from [`tableau/tableau_lod_formulas.md`](tableau/tableau_lod_formulas.md) to publish the 3-view cockpit (`MRR Waterfall`, `Cohort Heatmaps`, `Early-Warning Matrix`).
2. **Interactive Streamlit Mirror (`app.py`):**

```bash
python -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements.txt

# 1. Verify calendar spine, churn/reactivation & zero-discrepancy waterfall tests
python -m pytest -q

# 2. Rebuild data/mart_saas_mrr_monthly.csv & charts
python -m saas.pipeline

# 3. Launch live Streamlit Cockpit
streamlit run app.py
```

---

## 4. Repository Structure

```text
saas-nrr-cohort-cockpit/
├── sql/build_mrr_spine.sql           # DuckDB calendar spine, LAG() classification, NRR & cohort views
├── saas/
│   ├── config.py                     # Industries, tiers, feature bounds
│   ├── simulate.py                   # RavenStack CSV loader + schema-identical generator fallback
│   ├── engine.py                     # DuckDB loader & view builder
│   └── pipeline.py                   # Exports data/mart_saas_mrr_monthly.csv, charts & snapshot JSON
├── tableau/tableau_lod_formulas.md   # Copy-paste Tableau FIXED LOD formulas & 3-view build spec
├── data/mart_saas_mrr_monthly.csv    # Unified Tableau-ready monthly SaaS mart (5,453 rows)
├── tests/test_saas_mrr.py            # Spine, Churn=0, Reactivation, PK & waterfall tie-out tests
├── docs/DECISIONS.md                 # SaaS NRR/GRR accounting rules & data transparency
└── app.py                            # Interactive Streamlit SaaS NRR Cockpit
```
