"""Configuration constants aligning with RavenStack Synthetic SaaS schema."""

SEED: int = 42
N_ACCOUNTS: int = 500
N_MONTHS: int = 18

INDUSTRIES = ("FinTech", "E-Commerce", "Healthcare", "Logistics", "EdTech", "SaaS Ops")
PLAN_TIERS = ("Starter", "Growth", "Business", "Enterprise")
TIER_BASE_PRICE = {"Starter": 149.0, "Growth": 399.0, "Business": 899.0, "Enterprise": 1950.0}
MAX_FEATURES = 10
