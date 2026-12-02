"""Independent reference checks for adult day plans and the sessions shown in the app."""

from collections import Counter
from datetime import date, timedelta
from itertools import combinations, product
from math import ceil

from planning import Profile, TrainingCalendar, TrainingPreferences, day_plan
from training_coach import _session


MONDAY = date(2026, 11, 2)
GOALS = ("lose", "gain", "recomp")
CARDIO = ("run", "swim", "cycle", "walk")
# Independent movement families by equipment, so editing a production split can't
# silently change both the plan and its expected result.
PUSH = {
    "bodyweight": {"wall_push", "incline_push", "pushup", "pike", "scap_push", "wall_slide"},
    "dumbbells": {"floor_press", "squeeze", "single_press", "db_press", "lateral", "scaption"},
    "gym": {"bench", "incline", "pec", "machine_press", "cable_raise"},
}
PULL = {
    "bodyweight": {"self_row", "prone_lat", "self_curl", "prone_w"},
    "dumbbells": {"db_row", "db_pullover", "curl", "reverse_fly"},
    "gym": {"pulldown", "row", "cable_curl", "face_pull"},
}


def modern_schedules():
    counts = Counter()
    patterns = [days for n in range(1, 8) for days in combinations(range(7), n)]
    for goal, mode, gear, minutes, weekdays in product(
        GOALS, ("strength", "mixed", "cardio"), PUSH, (10, 20, 30, 45, 60), patterns
    ):
        n = len(weekdays)
        for aerobic in (("run",) if mode == "strength" else CARDIO):
            prefs = TrainingPreferences(equipment=gear, weekdays=weekdays, minutes=minutes,
                                        since=MONDAY, mode=mode, cardio=aerobic)
            p = Profile(age=32, height_cm=174, weight_kg=91, start=MONDAY, activity="inactive",
                        goal=goal, training=prefs)
            days = {MONDAY + timedelta(days=i) for i in weekdays}
            kinds, ordered_themes = [], []
            # High BMI + inactive covers adjusted protein and its strength-program exception.
            ideal = 25 * 1.74 ** 2
            rate = {"lose": 2, "gain": 1.7, "recomp": 1.6 if mode == "cardio" else 2.1}[goal]
            expected_protein = round((ideal + .4 * (91 - ideal)) * rate)
            for day in sorted(days):
                session = _session(p, day, days, [], "en")
                context = (goal, mode, gear, minutes, weekdays, day, session["theme"])
                plan = day_plan(p, day, days)
                assert plan.theme == session["theme"], context
                assert plan.protein_g == expected_protein, context
                assert 0 < session["planned_minutes"] <= minutes, context
                if session["mode"] == "cardio":
                    assert session["theme"] == aerobic and not session["exercises"], context
                    counts["cardio_sessions"] += 1
                else:
                    assert session["mode"] == "strength" and session["exercises"], context
                    ids = {item["id"] for item in session["exercises"]}
                    if session["theme"] in ("push", "chest"):
                        assert ids <= PUSH[gear], (context, ids)
                        counts["push_or_chest_checked"] += 1
                    if session["theme"] in ("pull", "back"):
                        assert ids <= PULL[gear], (context, ids)
                        counts["pull_or_back_checked"] += 1
                    if mode == "mixed" and n == 1:
                        assert session["aerobic_finish"] == aerobic, context
                kinds.append(session["mode"])
                ordered_themes.append(session["theme"])
            cardio_days = n if mode == "cardio" else (int(n >= 2) + int(n >= 5) if mode == "mixed" else 0)
            assert kinds.count("cardio") == cardio_days, context
            assert kinds.count("strength") == n - cardio_days, context
            strength_themes = [theme for theme in ordered_themes if theme not in CARDIO]
            if len(strength_themes) == 3:
                assert strength_themes == ["push", "pull", "legs"], context
            elif len(strength_themes) >= 4:
                assert strength_themes[:4] == ["chest", "back", "legs", "core"], context
            counts["profiles"] += 1
            counts["sessions"] += n
    return dict(counts)


def nutrition_and_health():
    counts = Counter()
    worst_error = 0
    pals = {"inactive": 1.20, "occasional": 1.375, "regular": 1.50, "athlete": 1.90}
    factors = {"lose": (.80, .90, .90), "gain": (1.05, 1.14, 1.14), "recomp": (.88, 1.03, .95)}
    for goal, activity, sex, bmi, theme in product(
        GOALS, pals, (None, "male", "female"), (17, 18.5, 23, 25, 32),
        ("rest", "chest", "back", "legs", *CARDIO)
    ):
        # Height 1.5 m makes both BMI boundary values exactly representable.
        kg = bmi * 2.25
        p = Profile(age=38, height_cm=150, weight_kg=kg, sex=sex, activity=activity, goal=goal, start=MONDAY)
        days = TrainingCalendar({MONDAY}, {MONDAY: theme}) if theme != "rest" else set()
        terms = {"male": (5, 1500), "female": (-161, 1200)}
        sexes = (sex, sex) if sex else ("female", "male")
        bmrs = [10 * kg + 6.25 * 150 - 5 * 38 + terms[s][0] for s in sexes]
        guarded = activity == "athlete" or (bmi < 18.5 and goal != "gain")
        factor = 1 if guarded else factors[goal][0 if theme == "rest" else 2 if theme in CARDIO else 1]
        ref = kg if bmi <= 25 else 56.25 + .4 * (kg - 56.25)
        rate = {"lose": 2, "gain": 1.7, "recomp": 1.6 if activity == "inactive" else 2.1}[goal]
        for active in (None, 0, 127.5, 460, 5000):
            plan = day_plan(p, MONDAY, days, active_kcal=active)
            context = (goal, activity, sex, bmi, theme, active)
            output = [v * pals[activity] if active is None else v + active for v in bmrs]
            expected_output = None if active is None else tuple(map(round, output))
            assert plan.output_kcal == expected_output, (context, plan.output_kcal, expected_output)
            assert plan.theme == theme and plan.maintenance == guarded, context
            raw = [round(v * factor) for v in output]
            targets = tuple(max(v, ceil(b), terms[s][1]) if goal != "gain" and bmi >= 18.5 else v
                            for v, b, s in zip(raw, bmrs, sexes))
            assert plan.kcal == targets and plan.protein_g == round(ref * rate), context
            energy = sum(targets) / 2
            fat_share = (.30 if theme == "rest" else .24) if goal == "recomp" else .25
            assert plan.fat_g == max(round(ref * .7), round(energy * fat_share / 9)), context
            assert plan.carb_g == max(0, round((energy - 4 * plan.protein_g - 9 * plan.fat_g) / 4)), context
            error = abs(energy - (4 * (plan.carb_g + plan.protein_g) + 9 * plan.fat_g))
            assert error <= 2, (context, error)
            worst_error = max(worst_error, error)
            counts["static_plans" if active is None else "synced_plans"] += 1
            counts["adjusted_weight_plans"] += bmi > 25
            counts["underweight_maintenance_plans"] += bmi < 18.5 and goal != "gain"
            counts["floor_changed_target"] += tuple(raw) != targets
    return {**counts, "max_macro_rounding_kcal": worst_error}
