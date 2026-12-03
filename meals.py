import json
import base64
import binascii
import os
import re
import sqlite3
from contextlib import closing
from dataclasses import dataclass
from math import isfinite
from datetime import date, datetime, timedelta, timezone
from io import BytesIO
from pathlib import Path
from uuid import uuid4
from time import time

from PIL import Image, ImageOps

from planning import Profile
from catalog import NUTRIENTS, ROOT, load_foods


SG_TIME = timezone(timedelta(hours=8))


def make_draft(method, description, suggested, unmatched):
    return {
        "id": str(uuid4()),
        "input": {"method": method, "description": description,
                  "suggested_grams": suggested, "unmatched": unmatched},
    }


def match_text(text, foods):
    """Match listed dish names. Accept an optional weight or a half portion per item."""
    grams = {}
    unknown = []
    # Database names may themselves contain a comma (e.g. "Salsa, red").
    entries = re.split(r"[、，；;＋+\n]", text)
    parts = []
    for entry in entries:
        raw_name = re.sub(r"\s*\d+\s*(?:g|克)\s*$", "", entry.strip(), flags=re.I).removeprefix("半份").strip()
        parts.extend([entry] if foods.exact_food(raw_name) else entry.split(","))
    for entry in parts:
        entry = entry.strip()
        if not entry:
            continue
        name = entry
        weight = re.search(r"(\d+)\s*(?:克|g)\s*$", name, re.IGNORECASE)
        if weight:
            name = name[:weight.start()].strip()
        half = name.startswith("半份") or name.endswith("半份")
        if half:
            name = name.removeprefix("半份").removesuffix("半份").strip()
        key = foods.exact_food(name)
        if key is None or (weight and half):
            unknown.append(entry)
            continue
        food = foods[key]
        amount = int(weight[1]) if weight else food.serving_g // (2 if half else 1)
        combined = grams.get(food.food_id, 0) + amount
        if not 1 <= amount <= 3000 or combined > 3000:
            unknown.append(entry)
            continue
        grams[food.food_id] = combined
    return make_draft("text", text, grams, unknown)


def portion_items(foods, grams):
    """Keep the reference and the confirmed portion together for later inspection."""
    items = []
    for food_id, weight in grams.items():
        if type(weight) is not int or not 1 <= weight <= 3000:
            raise ValueError("请将每项重量设为 1–3000 克。")
        food = foods[food_id]
        items.append({
            "food_id": food_id, "name": food.name, "confirmed_g": weight,
            "reference_g": food.reference_g, "reference_nutrients": food.nutrients,
            "source_name": food.source_name, "source_url": food.source_url,
            "source_label": food.source_label, "source_code": food.code,
            "nutrients": {key: value * weight / food.reference_g
                          for key, value in food.nutrients.items()},
        })
    return items


def total_nutrients(rows):
    return {key: sum(row[key] for row in rows) for key in NUTRIENTS}


def allocate_grams(weights, total, minimum=0):
    """Round proportional amounts to whole grams while preserving the given total."""
    remaining = total - minimum * len(weights)
    if not weights or remaining < 0:
        raise ValueError("总重不足以分配给所选项目。")
    ratios = {k: max(0, v - minimum) for k, v in weights.items()}
    if not any(ratios.values()):
        ratios = dict.fromkeys(weights, 1)
    denominator = sum(ratios.values())
    divisions = {k: divmod(v * remaining, denominator) for k, v in ratios.items()}
    grams = {k: minimum + q for k, (q, _) in divisions.items()}
    ordered = sorted(grams, key=lambda k: divisions[k][1], reverse=True)
    for k in ordered[:total - sum(grams.values())]:
        grams[k] += 1
    return grams


def open_db(db_path=None):
    path = Path(db_path or os.environ.get("TRACK3_DB") or ROOT / ".local" / "meals.sqlite3")
    path.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(path, timeout=5)
    db.executescript("""
        CREATE TABLE IF NOT EXISTS meals (
            id TEXT PRIMARY KEY, day TEXT NOT NULL, confirmed_at TEXT NOT NULL,
            input TEXT NOT NULL, items TEXT NOT NULL, totals TEXT NOT NULL, thumbnail BLOB
        );
        CREATE INDEX IF NOT EXISTS meals_by_day ON meals(day);
        CREATE TABLE IF NOT EXISTS health_sync (
            day TEXT PRIMARY KEY, active_kcal REAL NOT NULL CHECK(active_kcal BETWEEN 0 AND 5000),
            steps INTEGER CHECK(steps BETWEEN 0 AND 150000), source TEXT NOT NULL, synced_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS workouts (day TEXT PRIMARY KEY);
        CREATE TABLE IF NOT EXISTS workout_moves (day TEXT PRIMARY KEY, original_day TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS rest_days (day TEXT PRIMARY KEY);
        CREATE TABLE IF NOT EXISTS workout_session_theme (day TEXT PRIMARY KEY, theme TEXT NOT NULL);
        CREATE TRIGGER IF NOT EXISTS remove_session_theme AFTER DELETE ON workouts BEGIN
            DELETE FROM workout_session_theme WHERE day=OLD.day;
        END;
        CREATE TABLE IF NOT EXISTS training_log_theme (day TEXT PRIMARY KEY, theme TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS profile (id INTEGER PRIMARY KEY CHECK(id = 1), data TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS photo_access (id INTEGER PRIMARY KEY CHECK(id = 1), proof TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS pending (
            id TEXT PRIMARY KEY, captured_at TEXT NOT NULL, data TEXT NOT NULL,
            photo BLOB NOT NULL, lease TEXT, lease_until REAL
        );
        CREATE TABLE IF NOT EXISTS discarded (id TEXT PRIMARY KEY);
        CREATE TABLE IF NOT EXISTS draft_sync (
            id INTEGER PRIMARY KEY CHECK(id = 1), generation TEXT NOT NULL,
            revision INTEGER NOT NULL, hydrated INTEGER NOT NULL
        );
        INSERT OR IGNORE INTO draft_sync VALUES (1, lower(hex(randomblob(16))), 0, 0);
        CREATE TRIGGER IF NOT EXISTS pending_added AFTER INSERT ON pending BEGIN
            UPDATE draft_sync SET revision = revision + 1;
        END;
        CREATE TRIGGER IF NOT EXISTS pending_changed AFTER UPDATE OF data ON pending BEGIN
            UPDATE draft_sync SET revision = revision + 1;
        END;
        CREATE TRIGGER IF NOT EXISTS pending_removed AFTER DELETE ON pending BEGIN
            UPDATE draft_sync SET revision = revision + 1;
        END;
    """)
    if "thumbnail" not in {row[1] for row in db.execute("PRAGMA table_info(meals)")}:
        # Another tab can open and upgrade the same old diary at the same time.
        with db:
            db.execute("BEGIN IMMEDIATE")
            if "thumbnail" not in {row[1] for row in db.execute("PRAGMA table_info(meals)")}:
                db.execute("ALTER TABLE meals ADD COLUMN thumbnail BLOB")
    return db


@dataclass(frozen=True)
class HealthSync:
    active_kcal: float
    steps: int | None
    source: str
    synced_at: str


def sync_health(day, active_kcal, steps, source, *, db_path=None):
    if type(active_kcal) not in (int, float) or not isfinite(active_kcal) or not 0 <= active_kcal <= 5000:
        raise ValueError("Invalid active energy")
    if steps is not None and (type(steps) is not int or not 0 <= steps <= 150000):
        raise ValueError("Invalid step count")
    if source not in {"apple_shortcut", "sample_watch"}:
        raise ValueError("Unknown activity source")
    with closing(open_db(db_path)) as db, db:
        db.execute("""INSERT INTO health_sync(day,active_kcal,steps,source,synced_at) VALUES (?,?,?,?,?)
                      ON CONFLICT(day) DO UPDATE SET active_kcal=excluded.active_kcal,steps=excluded.steps,
                      source=excluded.source,synced_at=excluded.synced_at""",
                   (day.isoformat(), active_kcal, steps, source, datetime.now(SG_TIME).isoformat()))


def get_health(day, *, db_path=None):
    with closing(open_db(db_path)) as db:
        row = db.execute("SELECT active_kcal,steps,source,synced_at FROM health_sync WHERE day=?",
                         (day.isoformat(),)).fetchone()
    return HealthSync(*row) if row else None


def clear_health(day, *, db_path=None):
    with closing(open_db(db_path)) as db, db:
        db.execute("DELETE FROM health_sync WHERE day=?", (day.isoformat(),))


def diary_day_plan(profile, day, days, db_path):
    from planning import day_plan
    health = get_health(day, db_path=db_path)
    return day_plan(profile, day, days, active_kcal=health.active_kcal if health else None)


def _move_estimates(db, profile, origin, destination, active):
    from planning import move_targets
    readings = db.execute("SELECT day,active_kcal FROM health_sync WHERE day IN (?,?)",
                          (origin.isoformat(), destination.isoformat()))
    return move_targets(profile, origin, destination, active, {date.fromisoformat(d): kcal for d, kcal in readings})


def diary_move_targets(profile, origin, destination, active, db_path):
    with closing(open_db(db_path)) as db:
        return _move_estimates(db, profile, origin, destination, active)


def _pending_data(draft, photo):
    data = {k: v for k, v in draft.items() if k not in {"photo", "captured_at", "id"}}
    data.setdefault("status", "queued" if photo else "ready")
    return json.dumps(data, ensure_ascii=False)


def create_pending(draft, photo=b"", *, db_path=None):
    now = datetime.now(SG_TIME)
    when = now
    if draft.get("captured_at"):
        try:
            supplied = datetime.fromisoformat(draft["captured_at"])
            if supplied.tzinfo and now - timedelta(days=365) <= supplied <= now + timedelta(minutes=5):
                when = supplied.astimezone(SG_TIME)
        except (TypeError, ValueError):
            pass
    with closing(open_db(db_path)) as db, db:
        return db.execute("""
            INSERT OR IGNORE INTO pending(id, captured_at, data, photo)
            SELECT ?, ?, ?, ? WHERE NOT EXISTS (SELECT 1 FROM meals WHERE id = ?)
              AND NOT EXISTS (SELECT 1 FROM discarded WHERE id = ?)
        """, (draft["id"], when.isoformat(), _pending_data(draft, photo), photo, draft["id"], draft["id"])).rowcount == 1


def _pending_record(row):
    key, captured_at, data, photo = row
    return {**json.loads(data), "id": key, "captured_at": captured_at, "photo": photo}


def has_pending(*, db_path=None):
    with closing(open_db(db_path)) as db:
        return db.execute("SELECT 1 FROM pending LIMIT 1").fetchone() is not None


def list_pending(*, db_path=None):
    with closing(open_db(db_path)) as db:
        return [_pending_record(row) for row in db.execute(
            "SELECT id, captured_at, data, photo FROM pending ORDER BY captured_at DESC, id")]


def get_pending(key, *, db_path=None):
    with closing(open_db(db_path)) as db:
        row = db.execute("SELECT id, captured_at, data, photo FROM pending WHERE id = ?", (key,)).fetchone()
    return _pending_record(row) if row else None


def update_pending(draft, *, db_path=None):
    """A manual edit takes priority over an in-flight photo recognition."""
    with closing(open_db(db_path)) as db, db:
        return db.execute("UPDATE pending SET data = ?, lease = NULL, lease_until = NULL WHERE id = ?",
                          (_pending_data(draft, draft.get("photo")), draft["id"])).rowcount == 1


def update_pending_portion(key, method, variant, *, food_id=None, scope=None, quarters=None, db_path=None):
    """Merge one user action into a ready draft, preserving edits made in other tabs."""
    choice = {"variant": variant}
    if food_id is not None:
        if type(quarters) is not int or quarters not in range(5):
            raise ValueError("Eaten portion must be between zero and four quarters")
        choice["shares"] = {scope: {food_id: quarters}}
    with closing(open_db(db_path)) as db, db:
        return db.execute("""
            UPDATE pending SET data = json_patch(data, ?)
            WHERE id = ? AND json_extract(data, '$.status') = 'ready'
              AND json_extract(data, '$.input.method') = ? AND ? <> 'label'
        """, (json.dumps({"portion_review": choice}, ensure_ascii=False), key, method, method)).rowcount == 1


def update_review_foods(key, view, edits, *, db_path=None):
    """Persist only changed foods in this view. Zero grams means explicitly removed."""
    if any(type(g) is not int or not 0 <= g <= 3000 for g in edits.values()):
        raise ValueError("Invalid serving weight")
    patch = json.dumps({"review_edits": {view: edits}}, ensure_ascii=False)
    with closing(open_db(db_path)) as db, db:
        return db.execute("""
            UPDATE pending SET data=json_patch(data, ?)
            WHERE id=? AND json_extract(data, '$.status')='ready'
        """, (patch, key)).rowcount == 1


def claim_pending(key, *, db_path=None):
    """Allow at most one worker to recognize this dish during the model timeout."""
    token = uuid4().hex
    now = time()
    with closing(open_db(db_path)) as db, db:
        changed = db.execute("""
            UPDATE pending SET lease = ?, lease_until = ? WHERE id = ?
              AND (lease IS NULL OR lease_until < ?)
              AND json_extract(data, '$.status') IN ('queued', 'failed')
        """, (token, now + 120, key, now)).rowcount
    return token if changed else None


def finish_pending(draft, *, claim, db_path=None):
    with closing(open_db(db_path)) as db, db:
        return db.execute("""
            UPDATE pending SET data = ?, lease = NULL, lease_until = NULL WHERE id = ? AND lease = ?
        """, (_pending_data(draft, draft.get("photo")), draft["id"], claim)).rowcount == 1


def discard_pending(key, *, db_path=None):
    with closing(open_db(db_path)) as db, db:
        changed = db.execute("DELETE FROM pending WHERE id = ?", (key,)).rowcount
        if changed:
            db.execute("INSERT OR IGNORE INTO discarded VALUES (?)", (key,))
        return bool(changed)


def draft_cursor(*, db_path):
    with closing(open_db(db_path)) as db:
        return db.execute("SELECT generation, revision, hydrated FROM draft_sync").fetchone()


def export_pending(*, db_path):
    with closing(open_db(db_path)) as db:
        db.execute("BEGIN")
        generation, revision = db.execute("SELECT generation, revision FROM draft_sync").fetchone()
        rows = [{"id": k, "at": at, "data": data, "jpeg": base64.b64encode(photo).decode("ascii")}
                for k, at, data, photo in db.execute("SELECT id, captured_at, data, photo FROM pending")]
    return {"generation": generation, "revision": revision, "rows": rows}


def restore_pending(rows, *, db_path):
    """Recover only this device's unfinished meals after a cloud disk reset."""
    with closing(open_db(db_path)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        if db.execute("SELECT hydrated FROM draft_sync").fetchone()[0]:
            return
        for row in rows if isinstance(rows, list) else ():
            try:
                key, at, raw, jpeg = (row[c] for c in ("id", "at", "data", "jpeg"))
                if not re.fullmatch(r"[a-f0-9-]{32,36}", key) or len(raw) > 250_000 or len(jpeg) > 3_000_000:
                    continue
                capture = datetime.fromisoformat(at)
                data = json.loads(raw)
                if (capture.tzinfo is None or data["status"] not in {"queued", "ready", "failed"}
                        or not isinstance(data["input"]["suggested_grams"], dict)):
                    continue
                photo = base64.b64decode(jpeg, validate=True)
            except (AttributeError, TypeError, KeyError, ValueError, binascii.Error):
                continue
            db.execute("""
                INSERT OR IGNORE INTO pending(id, captured_at, data, photo)
                SELECT ?, ?, ?, ? WHERE NOT EXISTS (SELECT 1 FROM meals WHERE id = ?)
                  AND NOT EXISTS (SELECT 1 FROM discarded WHERE id = ?)
            """, (key, at, raw, photo, key, key))
        db.execute("UPDATE draft_sync SET hydrated = 1")


class IncompleteMealError(ValueError):
    """The caller must resolve missing foods or explicitly save a partial meal."""


class MealChangedError(ValueError):
    """The confirmation view predates a change to the items in this draft."""


def _meal_thumbnail(photo):
    if not photo:
        return None
    try:
        with Image.open(BytesIO(photo)) as original:
            if original.format not in {"JPEG", "PNG"} or original.width * original.height > 25_000_000:
                return None
            original.draft("RGB", (640, 640))
            image = ImageOps.exif_transpose(original).convert("RGB")
            for edge, quality in ((320, 78), (256, 66), (192, 54), (128, 45)):
                image.thumbnail((edge, edge), Image.Resampling.LANCZOS)
                output = BytesIO()
                image.save(output, "JPEG", quality=quality, optimize=True)
                if output.tell() <= 25_000:
                    return output.getvalue()
    except (OSError, ValueError, Image.DecompressionBombError):
        # A damaged photo from an older draft must not block logging the meal.
        return None
    return None


def save_meal(draft, items, *, db_path=None):
    if not items:
        raise ValueError("请至少选一项食物。")
    meal_input = draft["input"]
    missing = meal_input.get("unmatched_foods") or meal_input.get("missing_items")
    if missing and meal_input.get("partial_record") is not True:
        raise IncompleteMealError("这餐还有食物未计入，请补选或选择仅记录已选食物。")
    now = datetime.now(SG_TIME)
    sums = total_nutrients([item["nutrients"] for item in items])
    with closing(open_db(db_path)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        saved = db.execute("SELECT captured_at, photo, json_extract(data, '$.quick_drinks'), json_extract(data, '$.review_edits') FROM pending WHERE id = ?",
                           (draft["id"],)).fetchone()
        if not saved and ("captured_at" in draft or
                          db.execute("SELECT 1 FROM discarded WHERE id = ?", (draft["id"],)).fetchone()):
            return False
        if saved and (json.loads(saved[2] or "[]") != draft.get("quick_drinks", [])
                      or json.loads(saved[3] or "{}") != draft.get("review_edits", {})):
            raise MealChangedError("The foods or drinks on this draft have changed.")
        day = datetime.fromisoformat(saved[0]).astimezone(SG_TIME).date() if saved else now.date()
        original = {**draft["input"], "captured_at": saved[0]} if saved else draft["input"]
        photo = saved[1] if saved else draft.get("photo")
        thumbnail = _meal_thumbnail(photo) if original.get("method") != "label" else None
        payload = [json.dumps(part, ensure_ascii=False) for part in (original, items, sums)]
        inserted = db.execute("""
            INSERT INTO meals(id, day, confirmed_at, input, items, totals, thumbnail)
            VALUES (?, ?, ?, ?, ?, ?, ?) ON CONFLICT(id) DO NOTHING
        """, (draft["id"], day.isoformat(), now.isoformat(), *payload, thumbnail)).rowcount
        if saved:
            db.execute("DELETE FROM pending WHERE id = ?", (draft["id"],))
        return bool(inserted)


def delete_meal(meal_id, db_path=None):
    """Delete a confirmed meal and prevent an older device draft from restoring it."""
    with closing(open_db(db_path)) as db, db:
        deleted = db.execute("DELETE FROM meals WHERE id=?", (meal_id,)).rowcount
        if deleted:
            db.execute("INSERT OR IGNORE INTO discarded(id) VALUES (?)", (meal_id,))
        return bool(deleted)


def list_meals(day, *, db_path=None):
    return list_meals_between(day, day, db_path=db_path)


def list_meals_between(start, end, *, db_path=None):
    with closing(open_db(db_path)) as db:
        records = db.execute("""
            SELECT id, day, confirmed_at, input, items, totals, thumbnail IS NOT NULL FROM meals
            WHERE day BETWEEN ? AND ? ORDER BY confirmed_at DESC
        """, (start.isoformat(), end.isoformat())).fetchall()
    return [{"id": key, "day": date.fromisoformat(day), "at": datetime.fromisoformat(at), "input": json.loads(raw),
             "items": json.loads(items), "totals": json.loads(totals), "has_thumbnail": bool(has_photo)}
            for key, day, at, raw, items, totals, has_photo in records]


def meal_thumbnail(key, *, db_path=None):
    with closing(open_db(db_path)) as db:
        row = db.execute("SELECT thumbnail FROM meals WHERE id = ?", (key,)).fetchone()
    return row[0] if row else None


def recent_activity(today, *, db_path=None):
    """Dates with a saved meal or a completed session, including today and the six days before."""
    from training_coach import LOG_SCHEMA

    start = today - timedelta(days=6)
    with closing(open_db(db_path)) as db:
        db.execute(LOG_SCHEMA)
        days = db.execute("""
            SELECT day FROM meals WHERE day BETWEEN :start AND :end UNION
            SELECT day FROM training_log WHERE day BETWEEN :start AND :end AND status IN ('comfortable', 'challenging')
        """, {"start": start.isoformat(), "end": today.isoformat()})
        return {date.fromisoformat(day) for day, in days}


def coverage_status(record):
    """Describe the evidence stored at confirmation without rewriting an old meal."""
    source = record.get("input", {})
    if "partial_record" in source:
        return "partial" if source["partial_record"] else "complete"
    if source.get("method") == "photo" and source.get("unmatched_foods"):
        confirmed = {item["food_id"] for item in record.get("items", [])}
        if confirmed and confirmed.issubset(source.get("suggested_grams", {})):
            return "legacy_review"
    return "complete"


def workout_days(start, end, *, db_path=None):
    with closing(open_db(db_path)) as db:
        rows = db.execute("SELECT day FROM workouts WHERE day BETWEEN ? AND ?",
                          (start.isoformat(), end.isoformat()))
        return {row[0] for row in rows}


def schedule_workout(destination, origin=None, *, db_path=None):
    with closing(open_db(db_path)) as db, db:
        if origin is None:
            result = db.execute("INSERT OR IGNORE INTO workouts(day) VALUES (?)",
                                (destination.isoformat(),))
        else:
            result = db.execute("UPDATE OR IGNORE workouts SET day = ? WHERE day = ?",
                                (destination.isoformat(), origin.isoformat()))
        return result.rowcount == 1


def get_profile(*, db_path=None):
    with closing(open_db(db_path)) as db:
        row = db.execute("SELECT data FROM profile WHERE id = 1").fetchone()
    return Profile.model_validate_json(row[0]) if row else None


def save_profile(profile, *, db_path=None):
    with closing(open_db(db_path)) as db, db:
        db.execute("INSERT INTO profile VALUES (1, ?) ON CONFLICT(id) DO UPDATE SET data = excluded.data",
                   (profile.model_dump_json(),))


def _calendar_entries(db, profile, start, end):
    from training_coach import LOG_SCHEMA
    db.execute(LOG_SCHEMA)
    days = {start + timedelta(days=i) for i in range((end - start).days + 1)
            if profile.scheduled_by_default(start + timedelta(days=i))}
    bounds = (start.isoformat(), end.isoformat())
    days.update(date.fromisoformat(d) for d, in db.execute("SELECT day FROM workouts WHERE day BETWEEN ? AND ?", bounds))
    days.difference_update(date.fromisoformat(d) for d, in db.execute("SELECT day FROM rest_days WHERE day BETWEEN ? AND ?", bounds))
    themes = {date.fromisoformat(d): theme for d, theme in db.execute(
        "SELECT day, theme FROM workout_session_theme WHERE day BETWEEN ? AND ?", bounds)}
    sources = {}
    for d, source in db.execute("SELECT day, original_day FROM workout_moves WHERE day BETWEEN ? AND ?", bounds):
        day, origin = date.fromisoformat(d), date.fromisoformat(source)
        sources[day] = origin
        if day not in themes:
            # Pre-recovery versions stored only the original date. Its uncapped split is
            # authoritative even if the capped programme assigns a different theme there.
            prefs = profile.training_for(origin)
            previous_plan = prefs.split_for_days(prefs.weekdays) if prefs and prefs.mode else {}
            themes[day] = previous_plan.get(origin.weekday(), "general")
    logged = set()
    rows = db.execute("""SELECT l.day, t.theme, l.targets FROM training_log l
                         LEFT JOIN training_log_theme t ON t.day=l.day WHERE l.day BETWEEN ? AND ?""", bounds)
    for d, saved_theme, raw_targets in rows:
        day = date.fromisoformat(d)
        logged.add(day)
        # Old diaries stored the original four-column log but had no theme snapshot.
        # Recover its original split from the historical (uncapped) course template.
        if saved_theme is None:
            origin = sources.get(day, day)
            prefs = profile.training_for(origin)
            old_schedule = prefs.split_for_days(prefs.weekdays) if prefs and prefs.mode else {}
            saved_theme = json.loads(raw_targets).get("theme") or old_schedule.get(origin.weekday(), "general")
        themes[day] = saved_theme
    return days | logged, themes, logged


def _planned_days(db, profile, start, end, *, for_moves=False):
    from planning import RECOVERY_WINDOW, TrainingCalendar, recovered_training_days

    # Legacy moves and a midweek change of template may bridge two otherwise safe
    # weeks. Count from a real break so a one-day query agrees with a calendar view.
    lookback = start - timedelta(days=RECOVERY_WINDOW)
    days, themes, logged = _calendar_entries(db, profile, lookback, end)
    while all(lookback + timedelta(days=i) in days for i in range(RECOVERY_WINDOW)):
        previous = lookback - timedelta(days=RECOVERY_WINDOW)
        older, _, older_logs = _calendar_entries(db, profile, previous, lookback - timedelta(days=1))
        days.update(older)
        logged.update(older_logs)
        lookback = previous

    if for_moves:
        # Include the whole trailing run. A logged streak in an old diary can extend
        # beyond the visible fortnight; only a real day off ends its effects.
        cursor = end
        while cursor in days:
            tail = cursor + timedelta(days=RECOVERY_WINDOW)
            upcoming, _, next_logs = _calendar_entries(db, profile, cursor + timedelta(days=1), tail)
            days.update(upcoming)
            logged.update(next_logs)
            if len(upcoming) < RECOVERY_WINDOW:
                break
            cursor = tail
    visible = recovered_training_days(days, logged)
    scheduled = {d for d in visible if start <= d <= end}
    move_context = (days, logged, visible) if for_moves else None
    return TrainingCalendar(scheduled, {d: themes[d] for d in scheduled if d in themes}, move_context)


def planned_days(profile, start, end, *, db_path=None, for_moves=False):
    with closing(open_db(db_path)) as db:
        return _planned_days(db, profile, start, end, for_moves=for_moves)


def move_workout(profile, origin, destination, *, db_path=None, require_current_profile=False, expected_targets=None):
    from planning import training_theme, valid_training_move
    from training_coach import already_logged

    if origin == destination:
        return False
    with closing(open_db(db_path)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        current = db.execute("SELECT data FROM profile WHERE id=1").fetchone()
        if require_current_profile and (not current or Profile.model_validate_json(current[0]) != profile):
            return False
        if current:
            profile = Profile.model_validate_json(current[0])
        active = _planned_days(db, profile, min(origin, destination) - timedelta(days=6),
                               max(origin, destination) + timedelta(days=6), for_moves=True)
        if origin not in active or destination in active or not valid_training_move(profile, origin, destination, active):
            return False
        if already_logged(db, origin) or already_logged(db, destination):
            return False
        if expected_targets is not None and _move_estimates(db, profile, origin, destination, active) != expected_targets:
            return False
        session_theme = training_theme(profile, origin, active)
        old, new = (origin.isoformat(),), (destination.isoformat(),)
        previous = db.execute("SELECT original_day FROM workout_moves WHERE day=?", old).fetchone()
        source = previous[0] if previous else old[0]
        db.execute("DELETE FROM workout_moves WHERE day=?", old)
        if new[0] != source:
            db.execute("INSERT OR REPLACE INTO workout_moves VALUES (?,?)", (*new, source))
        db.execute("DELETE FROM workouts WHERE day = ?", old)
        if profile.scheduled_by_default(origin):
            db.execute("INSERT OR IGNORE INTO rest_days VALUES (?)", old)
        db.execute("DELETE FROM rest_days WHERE day = ?", new)
        db.execute("INSERT OR IGNORE INTO workouts VALUES (?)", new)
        # Returning a legacy appointment to its original date can still override the
        # new default theme. Snapshot the actual class for chained moves and nutrition.
        if new[0] != source or session_theme != training_theme(profile, destination, {destination}):
            db.execute("INSERT OR REPLACE INTO workout_session_theme VALUES (?,?)", (*new, session_theme))
        return True


def clear_diary(*, db_path=None):
    with closing(open_db(db_path)) as db, db:
        db.execute("DELETE FROM pending")
        db.execute("DELETE FROM discarded")
        db.execute("DELETE FROM meals")
        db.execute("DELETE FROM health_sync")
        db.execute("DELETE FROM workout_moves")
        db.execute("DELETE FROM workouts")
        db.execute("DELETE FROM rest_days")
        db.execute("DELETE FROM profile")
        db.execute("DELETE FROM photo_access")
        db.execute("DROP TABLE IF EXISTS nutrition_preferences")
        db.execute("DROP TABLE IF EXISTS dinner_mode")
        db.execute("DROP TABLE IF EXISTS nearby_landmark")
        db.execute("DROP TABLE IF EXISTS training_log")
        db.execute("DELETE FROM training_log_theme")
