"""Strength dose through the calendar and the same log flow used on the phone."""
from datetime import date, timedelta

import pytest

from meals import open_db, save_profile
from planning import Profile, TrainingPreferences
from training_coach import WEIGHTED, save_training_log, session_for_day, training_context


MONDAY = date(2026, 12, 7)


def strength_profile(activity="regular", minutes=45, weight_kg=70, equipment="gym"):
    preferences = TrainingPreferences(weekdays=(0, 3), equipment=equipment, mode="strength",
                                      minutes=minutes, since=MONDAY)
    return Profile(start=MONDAY, activity=activity, age=30, height_cm=175, weight_kg=weight_kg,
                   goal="recomp", training=preferences)


def working_sets(session):
    return sum(ex["sets"] for ex in session["exercises"])


def complete_session(profile, day, db, status="comfortable"):
    session = session_for_day(profile, day, db_path=db)
    actuals = {
        ex["id"]: [{"reps": ex["reps"], "kg": 10 if ex["id"] in WEIGHTED else 0}
                   for _ in range(ex["sets"])]
        for ex in session["exercises"]
    }
    save_training_log(profile, day, day, status, actuals, db_path=db)
    return session


@pytest.mark.parametrize(("lower", "higher"), [
    (("regular", 45), ("regular", 60)),
    (("occasional", 20), ("occasional", 30)),
    (("inactive", 20), ("regular", 20)),
])
def test_available_time_and_experience_change_working_sets(tmp_path, lower, higher):
    totals = []
    for activity, minutes in (lower, higher):
        db = tmp_path / f"{activity}-{minutes}.db"
        p = strength_profile(activity, minutes)
        save_profile(p, db_path=db)
        session = session_for_day(p, MONDAY, db_path=db)
        assert session["mode"] == "strength"
        assert 0 < session["planned_minutes"] <= minutes
        totals.append(working_sets(session))
    assert 0 < totals[0] < totals[1]


@pytest.mark.parametrize(("activity", "equipment", "weight_kg"), [
    ("regular", "gym", 50),        # BMI 16.3
    ("occasional", "bodyweight", 100),  # BMI 32.7 with bodyweight resistance
])
def test_new_exercises_start_conservatively_with_body_data(tmp_path, activity, equipment, weight_kg):
    volumes = []
    for weight in (weight_kg, 70):
        p = strength_profile(activity, 45, weight, equipment)
        db = tmp_path / f"weight-{weight}.db"
        save_profile(p, db_path=db)
        session = session_for_day(p, MONDAY, db_path=db)
        assert session["mode"] == "strength" and session["exercises"]
        assert all(ex["kg"] == (None if ex["id"] in WEIGHTED else 0) for ex in session["exercises"])
        volumes.append(sum(ex["sets"] * ex["reps"] for ex in session["exercises"]))
    assert 0 < volumes[0] < volumes[1]


def test_deload_is_temporary_when_prescribed_sets_are_completed(tmp_path):
    db = tmp_path / "five-weeks.db"
    p = strength_profile()
    save_profile(p, db_path=db)
    mondays = []
    for week in range(5):
        monday = MONDAY + timedelta(weeks=week)
        mondays.append(complete_session(p, monday, db))
        complete_session(p, monday + timedelta(days=3), db)
    normal, lighter, resumed = mondays[2:]
    assert lighter["mode"] == "deload" and resumed["mode"] == "strength"
    assert working_sets(lighter) < working_sets(resumed) <= working_sets(normal)


def test_rebuild_after_partial_sets_waits_for_a_comfortable_completion(tmp_path):
    db = tmp_path / "partial.db"
    p = strength_profile(minutes=60)
    save_profile(p, db_path=db)
    first = session_for_day(p, MONDAY, db_path=db)["exercises"][0]
    assert first["sets"] > 2
    partial = {first["id"]: [{"reps": first["reps"], "kg": 10}]}
    save_training_log(p, MONDAY, MONDAY, "challenging", partial, db_path=db)
    week_two = complete_session(p, MONDAY + timedelta(weeks=1), db)
    week_three = session_for_day(p, MONDAY + timedelta(weeks=2), db_path=db)
    assert week_two["exercises"][0]["sets"] == 1
    assert week_three["exercises"][0]["sets"] == 2
    assert week_three["exercises"][0]["kg"] == 10


def test_difficult_sessions_still_reduce_the_next_dose(tmp_path):
    db = tmp_path / "effort.db"
    p = strength_profile(minutes=60)
    save_profile(p, db_path=db)
    first = complete_session(p, MONDAY, db, "challenging")
    complete_session(p, MONDAY + timedelta(days=3), db, "challenging")
    following = session_for_day(p, MONDAY + timedelta(weeks=1), db_path=db)
    assert following["mode"] == "deload"
    assert 0 < working_sets(following) < working_sets(first)


def test_logged_legacy_dose_and_duration_match_in_calendar_and_coach(tmp_path):
    import json

    db = tmp_path / "legacy-dose.db"
    p = strength_profile()
    save_profile(p, db_path=db)
    complete_session(p, MONDAY, db)
    original = {"bench": {"sets": 1, "reps": 8, "kg": 10}}
    with open_db(db) as conn:
        conn.execute("UPDATE training_log SET targets=? WHERE day=?", (json.dumps(original), MONDAY.isoformat()))
    card = session_for_day(p, MONDAY, db_path=db)
    coach = training_context(p, MONDAY, db_path=db)["sessions"][0]
    assert card == coach
    assert working_sets(card) == 1
    assert card["planned_minutes"] == 11  # warm-up, one working set incl. rest, five-minute walk
