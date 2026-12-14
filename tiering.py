"""Rate every model in an inventory for inherent model risk, assign the
controls that go with the rating and flag gaps in the inventory.

Usage:
    python tiering.py                         runs on data/sample_inventory.csv
    python tiering.py path/to/inventory.csv
"""

import os
import sys
from datetime import date

import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "outputs")
SAMPLE = os.path.join(HERE, "data", "sample_inventory.csv")

# Rating factors named in OSFI Guideline E-23 section C.2. Each is scored 1 to 5.
QUANTITATIVE = ["portfolio_materiality", "financial_impact"]
QUALITATIVE = ["business_criticality", "complexity", "autonomy", "data_reliability_concern",
               "customer_impact", "regulatory_risk"]

TIERS = ["low", "medium", "high", "critical"]

# The guideline says intensity should rise with the rating and lists what
# should vary. The specific values below are one possible scheme, not OSFI's.
INTENSITY = {
    "low": {"review_every_months": 36, "monitor_every_months": 12, "approval": "model owner",
            "documentation": "summary", "independent_review": "self assessment"},
    "medium": {"review_every_months": 24, "monitor_every_months": 6, "approval": "business unit head",
               "documentation": "standard", "independent_review": "targeted review"},
    "high": {"review_every_months": 12, "monitor_every_months": 3, "approval": "model risk committee",
             "documentation": "full", "independent_review": "full validation"},
    "critical": {"review_every_months": 12, "monitor_every_months": 1, "approval": "senior management",
                 "documentation": "full with explainability evidence", "independent_review": "full validation and challenger model"},
}

# Fields the guideline's appendix expects for every model and for models
# with more than negligible risk.
BASIC_FIELDS = ["model_id", "name", "use", "owner", "developer", "origin"]
EXTRA_FIELDS = ["version", "deployment_date", "reviewer", "approver", "data_sources",
                "approved_uses", "limitations", "last_review_date", "monitoring_status"]


def load_inventory(path=SAMPLE):
    return pd.read_csv(path, dtype=str).fillna("")


def rate_model(row):
    quant = sum(int(row[f]) for f in QUANTITATIVE) / len(QUANTITATIVE)
    qual = sum(int(row[f]) for f in QUALITATIVE) / len(QUALITATIVE)
    score = 0.5 * quant + 0.5 * qual
    if score >= 4:
        tier = "critical"
    elif score >= 3:
        tier = "high"
    elif score >= 2:
        tier = "medium"
    else:
        tier = "low"
    reason = ""
    # A model that decides for customers on its own should not be rated low
    # just because the portfolio is small.
    if int(row["customer_impact"]) >= 4 and int(row["autonomy"]) >= 4 and TIERS.index(tier) < 2:
        tier = "high"
        reason = "raised to high: autonomous decisions with high customer impact"
    if int(row["regulatory_risk"]) == 5 and TIERS.index(tier) < 2:
        tier = "high"
        reason = "raised to high: maximum regulatory risk"
    return round(score, 2), tier, reason


def months_between(start, end):
    return (end.year - start.year) * 12 + (end.month - start.month)


def inventory_gaps(row, tier, today):
    gaps = []
    for f in BASIC_FIELDS:
        if not row[f]:
            gaps.append("missing " + f)
    if tier != "low":
        for f in EXTRA_FIELDS:
            if not row[f] and f != "last_review_date":
                gaps.append("missing " + f)
    rule = INTENSITY[tier]
    if row["last_review_date"]:
        age = months_between(date.fromisoformat(row["last_review_date"]), today)
        if age > rule["review_every_months"]:
            gaps.append("review overdue by %d months" % (age - rule["review_every_months"]))
    elif row["deployment_date"]:
        gaps.append("deployed and never reviewed")
    if tier in ("high", "critical") and row["monitoring_status"] not in ("active", ""):
        gaps.append("monitoring is %s" % row["monitoring_status"])
    if row["origin"] == "vendor" and not row["limitations"] and tier == "low":
        gaps.append("vendor model with no documented limitations")
    return gaps


def assess(inventory, today=None):
    today = today or date.today()
    rows = []
    for _, row in inventory.iterrows():
        score, tier, reason = rate_model(row)
        gaps = inventory_gaps(row, tier, today)
        rule = INTENSITY[tier]
        rows.append({
            "model_id": row["model_id"], "name": row["name"], "origin": row["origin"],
            "score": score, "tier": tier, "override": reason,
            "review_every_months": rule["review_every_months"],
            "monitor_every_months": rule["monitor_every_months"],
            "approval": rule["approval"],
            "independent_review": rule["independent_review"],
            "gap_count": len(gaps), "gaps": "; ".join(gaps),
        })
    out = pd.DataFrame(rows)
    out["tier_rank"] = out["tier"].map(TIERS.index)
    return out.sort_values(["tier_rank", "score"], ascending=False).drop(columns="tier_rank")


def plot_summary(result, path):
    counts = result.groupby("tier").agg(models=("model_id", "count"),
                                        with_gaps=("gap_count", lambda g: (g > 0).sum()))
    counts = counts.reindex(TIERS).fillna(0)
    fig, ax = plt.subplots(figsize=(7, 4))
    ax.bar(counts.index, counts["models"], color="lightgrey", label="models")
    ax.bar(counts.index, counts["with_gaps"], color="dimgrey", label="with at least one gap")
    ax.set_ylabel("models")
    ax.set_title("Model inventory by risk tier")
    ax.legend()
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


def write_report(result, path):
    lines = ["# Model risk tiering report", ""]
    lines.append("%d models rated. %d have at least one gap."
                 % (len(result), (result["gap_count"] > 0).sum()))
    lines.append("")
    lines.append("| Model | Origin | Score | Tier | Review cycle | Approval | Gaps |")
    lines.append("|---|---|---|---|---|---|---|")
    for _, r in result.iterrows():
        lines.append("| %s | %s | %.2f | %s | %d months | %s | %s |"
                     % (r["name"], r["origin"], r["score"], r["tier"], r["review_every_months"],
                        r["approval"], r["gaps"] or "none"))
    lines.append("")
    raised = result[result["override"] != ""]
    if len(raised):
        lines.append("## Ratings raised by rule")
        lines.append("")
        for _, r in raised.iterrows():
            lines.append("* %s: %s" % (r["name"], r["override"]))
    with open(path, "w") as f:
        f.write("\n".join(lines))


def main(args):
    os.makedirs(OUT, exist_ok=True)
    inventory = load_inventory(args[0] if args else SAMPLE)
    result = assess(inventory)
    result.to_csv(os.path.join(OUT, "tiered_inventory.csv"), index=False)
    write_report(result, os.path.join(OUT, "tiering_report.md"))
    plot_summary(result, os.path.join(OUT, "tier_summary.png"))
    pd.set_option("display.width", 200)
    print(result[["name", "score", "tier", "gap_count"]].to_string(index=False))


if __name__ == "__main__":
    main(sys.argv[1:])
