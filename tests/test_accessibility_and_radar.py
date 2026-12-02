"""Regression coverage for the newly enforced UI and restaurant constraints."""
from datetime import date
from pathlib import Path
import re

import pytest

from meals import get_pending, list_pending
from nearby_hawker import LANDMARKS, add_nearby_draft, recommend_nearby
from nutrition_coach import Preferences, plan_dinner, save_preferences


ROOT = Path(__file__).resolve().parents[1]
SAT = date(2026, 11, 28)


def white_contrast(color):
    channels = [int(color[i:i+2], 16) / 255 for i in (1, 3, 5)]
    linear = [v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4 for v in channels]
    return 1.05 / (.05 + sum(c * w for c, w in zip(linear, (.2126, .7152, .0722))))


def test_primary_gradients_have_aa_contrast_even_without_inherited_theme():
    theme = (ROOT / "mobile_ui.py").read_text("utf-8")
    capture = (ROOT / "capture.html").read_text("utf-8")
    for token in ("--meal-cta", "--meal-cta-hover"):
        stops = re.search(re.escape(token) + r": (linear-gradient\([^)]*\))", theme)[1]
        assert f"var({token},{stops})" in capture
        colors = re.findall(r"#[A-Fa-f\d]{6}", stops)
        assert len(colors) == 2 and min(map(white_contrast, colors)) >= 4.5


def test_budget_rechecked_before_order_is_saved(tmp_path):
    db = tmp_path / "diary.db"
    dish = "nus-utown-wagyu"
    save_preferences(db, Preferences(2290, "any", ()))
    with pytest.raises(ValueError, match="unavailable"):
        add_nearby_draft(db, dish, SAT, budget_limit=2289)
    with pytest.raises(ValueError, match="unavailable"):
        add_nearby_draft(db, dish, SAT, side_key="egg")
    with pytest.raises(ValueError, match="unavailable"):
        add_nearby_draft(db, "ntu-veg-sub", SAT)
    save_preferences(db, Preferences(2289, "any", ()))
    with pytest.raises(ValueError, match="unavailable"):
        add_nearby_draft(db, dish, SAT, budget_limit=2290)
    assert not list_pending(db_path=db)
    save_preferences(db, Preferences(2290, "any", ()))
    draft_id = add_nearby_draft(db, dish, SAT, budget_limit=2290)
    assert get_pending(draft_id, db_path=db)["status"] == "ready"


def test_halal_uses_outlet_evidence_and_retains_allergy_exclusions(tmp_path):
    prefs = Preferences(None, "halal", ())
    def matches(p):
        cards = recommend_nearby(LANDMARKS["ntu"]["coords"], SAT, preferences=p, evening=False)["cards"]
        assert all(c["halal_source"].startswith("https://www.ntu.edu.sg/") for c in cards)
        return {c["id"] for c in cards}
    assert matches(prefs) == {"ntu-fishballs", "ntu-veg-sub"}
    assert matches(Preferences(None, "halal", ("fish",))) == {"ntu-veg-sub"}
    assert plan_dinner(prefs) is None  # No certification data for generic home ingredients.
    db = tmp_path / "diary.db"
    save_preferences(db, prefs)
    with pytest.raises(ValueError, match="unavailable"):
        add_nearby_draft(db, "ntu-mutton", SAT, evening=False)
    with pytest.raises(ValueError, match="unavailable"):
        add_nearby_draft(db, "ntu-veg-sub", SAT, side_key="egg", evening=False)
