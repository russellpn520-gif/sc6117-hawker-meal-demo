"""Recovery days survive full availability, calendar changes, and diary upgrades."""
from datetime import date, timedelta

import pytest

from coach import _move_preview
from meals import move_workout, open_db, planned_days, save_profile
from planning import Profile, TrainingPreferences, training_theme
from training_coach import read_logs, save_training_log, save_training_preferences, session_for_day


MON = date(2026, 11, 2)


def profile(activity="athlete", weekdays=tuple(range(7)), mode="strength"):
    prefs = TrainingPreferences(weekdays=weekdays, mode=mode, equipment="gym", minutes=45, since=MON)
    return Profile(start=MON, activity=activity, age=30, height_cm=170, weight_kg=70, training=prefs)


@pytest.mark.parametrize(("tier", "count"), [("inactive", 2), ("occasional", 3), ("regular", 5), ("athlete", 6)])
def test_full_availability_keeps_recovery_across_any_rolling_week(tmp_path, tier, count):
    p = profile(tier)
    end = MON + timedelta(days=20)
    actual = planned_days(p, MON, end, db_path=tmp_path / "diary.db")
    assert len(actual) == count * 3
    for i in range(15):
        assert sum(MON + timedelta(days=i+j) in actual for j in range(7)) == count
    if tier == "inactive":
        assert all(d + timedelta(days=1) not in actual for d in actual)


def test_coach_and_database_both_reject_creating_seven_consecutive_days(tmp_path):
    db = tmp_path / "diary.db"
    p = profile()
    save_profile(p, db_path=db)
    next_mon, sunday, next_sat = (MON + timedelta(days=i) for i in (7, 6, 12))
    before = planned_days(p, MON, next_sat, db_path=db)
    assert sunday not in before and next_mon in before and next_sat in before
    # Removing next Saturday or Monday cannot break the six Mon–Sat workouts before Sunday.
    for origin in (next_sat, next_mon):
        reply, proposal, targets = _move_preview(p, origin.isoformat(), sunday.isoformat(), MON, db, True)
        assert proposal is None and targets is None and "constraints" in reply
        assert not move_workout(p, origin, sunday, db_path=db)
    assert planned_days(p, MON, next_sat, db_path=db) == before
    # Swapping across a week in a lighter schedule still works.
    p = profile("regular", weekdays=(0, 2, 4, 5), mode="mixed")
    save_profile(p, db_path=db)
    assert move_workout(p, MON, sunday, db_path=db)


def test_changing_weekdays_midweek_never_bridges_rest_out_of_the_calendar(tmp_path):
    db = tmp_path / "diary.db"
    p = profile(weekdays=(0, 1, 2, 3, 4, 5))
    save_profile(p, db_path=db)
    sunday = MON + timedelta(days=6)
    updated = save_training_preferences(p, p.training.model_copy(update={"weekdays": (1, 2, 3, 4, 5, 6),
                                                                         "since": sunday}), db_path=db)
    days = planned_days(updated, MON, MON + timedelta(days=21), db_path=db)
    assert sunday not in days
    assert all(not all(MON + timedelta(days=i+j) in days for j in range(7)) for i in range(16))
    for i in range(21):
        day = MON + timedelta(days=i)
        assert bool(planned_days(updated, day, day, db_path=db)) == (day in days)


def test_legacy_logged_date_keeps_old_session_and_accepts_record_edits(tmp_path):
    db = tmp_path / "diary.db"
    p = profile("inactive", mode="mixed")
    save_profile(p, db_path=db)
    sunday = MON + timedelta(days=6)
    assert sunday not in planned_days(p, sunday, sunday, db_path=db)
    # A pre-upgrade diary had no theme snapshot and all seven available days were used.
    with open_db(db) as conn:
        conn.execute("CREATE TABLE IF NOT EXISTS training_log (day TEXT PRIMARY KEY, status TEXT, actuals TEXT, targets TEXT)")
        conn.execute("INSERT INTO training_log VALUES (?, 'comfortable', ?, ?)",
                     (sunday.isoformat(), '{"minutes":20,"rpe":4}', '{"minutes":45,"theme":"run"}'))
    days = planned_days(p, sunday, sunday, db_path=db)
    assert training_theme(p, sunday, days) == "run"
    assert session_for_day(p, sunday, db_path=db)["mode"] == "cardio"
    save_training_log(p, sunday, sunday, "comfortable", {"minutes": 22, "rpe": 4}, db_path=db)
    assert read_logs(sunday, sunday, db_path=db)[0]["actuals"]["minutes"] == 22
    assert not move_workout(p, sunday, sunday+timedelta(days=2), db_path=db)
    # Old unlogged moves also keep their programme when the original weekday is now a rest day.
    moved, old_sunday = MON + timedelta(days=9), MON + timedelta(days=13)
    with open_db(db) as conn:
        conn.execute("INSERT INTO workouts VALUES (?)", (moved.isoformat(),))
        conn.execute("INSERT INTO workout_moves VALUES (?,?)", (moved.isoformat(), old_sunday.isoformat()))
        conn.execute("INSERT INTO rest_days VALUES (?)", (old_sunday.isoformat(),))
    active = planned_days(p, moved, moved, db_path=db)
    assert training_theme(p, moved, active) == "run"


def test_legacy_and_new_reschedules_keep_their_different_themes_on_the_same_weekday(tmp_path):
    p = profile("inactive", weekdays=(0, 1, 2, 3, 4), mode="mixed")
    p = p.model_copy(update={"training": p.training.model_copy(update={"cardio": "swim"})})
    thu, sat, sun = (MON + timedelta(days=i) for i in (3, 5, 6))
    for old_diary, theme in ((True, "legs"), (False, "swim")):
        db = tmp_path / f"moves-{old_diary}.db"
        save_profile(p, db_path=db)
        if old_diary:
            with open_db(db) as conn:
                conn.execute("INSERT INTO workouts VALUES (?)", (sat.isoformat(),))
                conn.execute("INSERT INTO workout_moves VALUES (?,?)", (sat.isoformat(), thu.isoformat()))
                conn.execute("INSERT INTO rest_days VALUES (?)", (thu.isoformat(),))
        else:
            assert move_workout(p, thu, sat, db_path=db)
        for current, destination in ((sat, sun), (sun, thu)):
            session = session_for_day(p, current, db_path=db)
            assert session["theme"] == theme
            assert session["mode"] == ("strength" if old_diary else "cardio")
            assert move_workout(p, current, destination, db_path=db)
        assert session_for_day(p, thu, db_path=db)["theme"] == theme
        with open_db(db) as conn:
            assert not conn.execute("SELECT day FROM workout_moves").fetchall()
            assert not conn.execute("SELECT day FROM workout_session_theme WHERE day IN (?,?)",
                                    (sat.isoformat(), sun.isoformat())).fetchall()



def test_move_preserves_recovery_days_hidden_by_upgrade(tmp_path):
    from plan_ui import _move_options, calendar_for_view

    db = tmp_path / "legacy-moves.db"
    p = profile(weekdays=(0, 1, 2, 3, 4, 5))
    save_profile(p, db_path=db)
    sun, wed = (MON + timedelta(days=i) for i in (6, 9))
    with open_db(db) as conn:
        conn.execute("INSERT INTO workouts VALUES (?)", (sun.isoformat(),))
        conn.execute("INSERT INTO rest_days VALUES (?)", (wed.isoformat(),))
        conn.execute("INSERT INTO workout_moves VALUES (?, ?)", (sun.isoformat(), wed.isoformat()))
    days = calendar_for_view(p, MON, db)
    assert sun not in days
    assert (MON, wed) not in _move_options(p, MON, MON, days, {})
    assert _move_preview(p, MON.isoformat(), wed.isoformat(), MON, db, True)[1] is None
    assert not move_workout(p, MON, wed, db_path=db)
    assert calendar_for_view(p, MON, db) == days


def test_stale_training_log_cannot_restore_a_previous_activity_tier_or_theme(tmp_path):
    db = tmp_path / "stale-tab.db"
    before = profile("regular", weekdays=(0, 1, 2, 3, 4), mode="mixed")
    save_profile(before, db_path=db)
    assert session_for_day(before, MON, db_path=db)["theme"] == "push"
    current = before.model_copy(update={"activity": "inactive"})
    save_profile(current, db_path=db)
    assert session_for_day(current, MON, db_path=db)["theme"] == "full"
    with pytest.raises(ValueError, match="schedule changed"):
        save_training_log(before, MON, MON, "comfortable", {"machine_press": [{"kg": 5, "reps": 8}]}, db_path=db)
    with pytest.raises(ValueError, match="schedule changed"):
        save_training_log(current, MON, MON, "missed", {}, expected_theme="push", db_path=db)
    assert not read_logs(MON, MON, db_path=db)
    save_training_log(current, MON, MON, "missed", {}, expected_theme="full", db_path=db)
    assert session_for_day(current, MON, db_path=db)["theme"] == "full"



def test_new_cardio_programme_refreshes_a_previously_moved_session(tmp_path):
    db = tmp_path / "new-programme.db"
    p = profile("regular", weekdays=(0, 2, 4), mode="strength")
    save_profile(p, db_path=db)
    wed, thu = MON + timedelta(days=2), MON + timedelta(days=3)
    assert move_workout(p, wed, thu, db_path=db)
    assert session_for_day(p, thu, db_path=db)["theme"] == "pull"
    changed = save_training_preferences(p, p.training.model_copy(update={"mode": "cardio", "cardio": "swim"}), db_path=db)
    assert session_for_day(changed, thu, db_path=db)["theme"] == "swim"
    assert session_for_day(changed, wed, db_path=db)["mode"] == "rest"
