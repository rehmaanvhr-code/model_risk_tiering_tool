import os
import sys
from datetime import date

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import tiering

TODAY = date(2026, 12, 14)


def result():
    return tiering.assess(tiering.load_inventory(), today=TODAY).set_index("model_id")


def test_credit_scorecard_is_critical():
    assert result().loc["M001", "tier"] == "critical"


def test_cash_forecast_is_low():
    assert result().loc["M011", "tier"] == "low"


def test_autonomous_agent_is_raised():
    r = result().loc["M010"]
    assert r["tier"] == "high"
    assert "raised" in r["override"]


def test_higher_tier_means_shorter_review_cycle():
    months = [tiering.INTENSITY[t]["review_every_months"] for t in tiering.TIERS]
    assert months == sorted(months, reverse=True)


def test_overdue_review_is_flagged():
    assert "review overdue" in result().loc["M002", "gaps"]


def test_low_tier_skips_extra_fields():
    assert "missing reviewer" not in result().loc["M011", "gaps"]
    assert "missing reviewer" in result().loc["M010", "gaps"]
