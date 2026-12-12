# Architectural Decisions & SaaS Accounting Rules

1. **Continuous Calendar Spine (`GENERATE_SERIES`):** Raw subscription invoice tables omit months after cancellation. Extending each account spine `+1` month past its `last_active_month` ensures churned customers produce an explicit row where `prev_mrr > 0` and `current_mrr = 0`, enabling accurate `Churn` dollar tracking.
2. **Waterfall Accounting Identity:** Across every billing month:
   `Starting MRR + New + Expansion + Reactivation - Contraction - Churn == Ending MRR` (`max |discrepancy| < 1e-4`).
3. **NRR Formula:** `NRR % = (Starting MRR + Expansion - Contraction - Churn) / Starting MRR * 100` (excludes `New` and `Reactivation` dollars per B2B SaaS standard).
4. **Data Transparency:** When Kaggle RavenStack CSVs (`accounts.csv`, `subscriptions.csv`, `feature_usage.csv`, `support_tickets.csv`) are placed in `data/raw/`, `saas.simulate.load_or_generate_saas_tables()` ingests them automatically; otherwise it synthesizes a schema-identical 500-account benchmark so CI and Tableau CSV exports run cleanly offline.
5. **Tableau Public Packaging:** All Tableau FIXED-LOD calculated fields and 3-view shelf layouts are provided in `tableau/tableau_lod_formulas.md` pointing to `data/mart_saas_mrr_monthly.csv` so Tableau Public Desktop can publish the interactive `.twbx` cleanly.
