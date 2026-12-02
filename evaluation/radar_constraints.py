"""Compare every returned page with independently filtered local menu and NEA source rows."""

import csv
import json
from collections import Counter
from datetime import date, datetime, timedelta
from itertools import product
from math import ceil, cos, dist, radians
from pathlib import Path

from meal_targets import MealTarget
from nearby_hawker import LANDMARKS, recommend_nearby
from nutrition_coach import ALLERGENS, DIETS, Preferences


DATA = Path(__file__).resolve().parents[1] / "data"
OPEN_DAY = date(2026, 11, 28)
TARGET = MealTarget("one", {"kcal": 900, "protein_g": 65, "fat_g": 30, "carb_g": 95}, {}, True)


def source_calendar():
    periods, positions = {}, {}
    with (DATA / "hawker_nea.csv").open(encoding="utf-8-sig", newline="") as stream:
        for row in csv.DictReader(stream):
            name = row["name"]
            positions[name] = (float(row["latitude_hc"]), float(row["longitude_hc"]))
            periods[name] = []
            for key, value in row.items():
                if not key.endswith("startdate") or "/" not in value:
                    continue
                start = datetime.strptime(value, "%d/%m/%Y").date()
                end_text = row[key.replace("startdate", "enddate")]
                end = datetime.strptime(end_text, "%d/%m/%Y").date() if "/" in end_text else start
                periods[name].append((start, end))
    return periods, positions


def radar_constraints():
    menu = json.loads((DATA / "hawker_orders.json").read_text("utf-8"))
    venues = menu["venues"]
    periods, positions = source_calendar()
    counts = Counter()
    closure_days = set()
    for intervals in periods.values():
        for start, end in intervals:
            # Test every affected date plus both reopening boundaries.
            closure_days.update(start + timedelta(days=i) for i in range(-1, (end - start).days + 2))
    allergy_profiles = [(), *((a,) for a in ALLERGENS), ("fish", "shellfish"), ("egg", "milk")]
    prices = sorted({o["online_menu_cents"] for o in menu["orders"] if "online_menu_cents" in o})
    assert prices and periods, "Missing price or cleaning fixtures"

    def check(nearby_orders, coords, day, prefs, request_cap=None, target=None):
        caps = [c for c in (request_cap, prefs.budget_cents) if c is not None]
        eligible = set()
        for o in nearby_orders:
            centre = venues[o["venue"]].get("nea_name")
            if any(start <= day <= end for start, end in periods.get(centre, ())):
                continue
            if prefs.diet != "any" and prefs.diet not in o["diets"]:
                continue
            if prefs.diet == "halal" and not o.get("halal_source", "").startswith("https://"):
                continue
            unsafe = set(prefs.allergies or ()) - (set(o.get("checked_allergens", ())) - set(o["allergens"]))
            if unsafe or (caps and o.get("online_menu_cents", float("inf")) > min(caps)):
                continue
            eligible.add(o["id"])
        args = dict(preferences=prefs, budget_limit=request_cap, target=target, evening=False)
        first = recommend_nearby(coords, day, **args)
        cards = list(first["cards"])
        for page in range(1, ceil(first["total"] / 3)):
            cards.extend(recommend_nearby(coords, day, page=page, **args)["cards"])
        ids = {c["id"] for c in cards}
        case = (coords, day, prefs, request_cap, target is not None)
        assert len(eligible) == first["total"] and ids == eligible, (case, eligible - ids, ids - eligible)
        if caps or prefs.allergies or prefs.diet == "halal":
            assert all(c["booster"] is None for c in cards), case
        counts["queries"] += 1
        counts["eligible_order_checks"] += len(eligible)
        counts["excluded_order_checks"] += len(nearby_orders) - len(eligible)
        counts["halal_matches"] += len(eligible) if prefs.diet == "halal" else 0
        counts["budget_matches"] += len(eligible) if caps else 0
        counts["allergy_matches"] += len(eligible) if prefs.allergies else 0

    for location in LANDMARKS.values():
        lat, lon = coords = location["coords"]
        local = []
        for order in menu["orders"]:
            venue = venues[order["venue"]]
            y, x = positions[venue["nea_name"]] if "nea_name" in venue else venue["coords"]
            # Independent local-plane approximation; no fixture may straddle its error band.
            metres = dist((lat, lon * cos(radians(lat))), (y, x * cos(radians(lat)))) * 111195
            assert abs(metres - 5000) > 20
            if metres < 5000:
                local.append(order)
        for diet, allergies, cap in product(DIETS, allergy_profiles, (None, *prices)):
            check(local, coords, OPEN_DAY, Preferences(cap, diet, allergies), target=TARGET)
        for price in prices:
            for saved, requested in product((None, price-1, price, price+1), repeat=2):
                for target in (None, TARGET):
                    check(local, coords, OPEN_DAY, Preferences(saved, "any", ()), requested, target)
        for day in sorted(closure_days):
            check(local, coords, day, Preferences(None, "any", ()))
    assert all(counts[key] > 0 for key in ("eligible_order_checks", "excluded_order_checks",
                                            "halal_matches", "budget_matches", "allergy_matches"))
    return {**counts, "nea_centres": len(periods), "closure_and_boundary_dates": len(closure_days),
            "violations": 0}
