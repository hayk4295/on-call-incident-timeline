"""Record and review human on-call notes in a local SQLite incident timeline."""
import argparse
from contextlib import closing
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import sqlite3
import sys

KINDS = ("opened", "acknowledged", "observation", "mitigation", "resolved", "handoff")
ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}")


def timestamp(value=None):
    if value is None:
        return datetime.now(timezone.utc)
    if "T" not in value:
        raise ValueError("Timestamp requires an ISO date-time with an offset")
    moment = datetime.fromisoformat(value[:-1] + "+00:00" if value.endswith("Z") else value)
    if moment.tzinfo is None:
        raise ValueError("Timestamp requires a UTC offset or Z")
    return moment.astimezone(timezone.utc)


def utc(value):
    return value.isoformat(timespec="microseconds")


def add(db, incident, kind, at, actor, note):
    db.execute("""CREATE TABLE IF NOT EXISTS timeline (
               seq INTEGER PRIMARY KEY, incident TEXT NOT NULL, kind TEXT NOT NULL,
               at TEXT NOT NULL, actor TEXT NOT NULL, note TEXT NOT NULL)""")
    db.execute("CREATE INDEX IF NOT EXISTS incident_time ON timeline(incident, at, seq)")
    cursor = db.execute("INSERT INTO timeline(incident,kind,at,actor,note) VALUES (?,?,?,?,?)",
                        (incident, kind, utc(at), actor, note))
    return {"recorded": True, "event_id": cursor.lastrowid}


def duration(events, start, end):
    beginning = next((e["at"] for e in events if e["kind"] == start), None)
    if beginning is None:
        return None
    finish = next((e["at"] for e in events if e["kind"] == end and e["at"] >= beginning), None)
    return (timestamp(finish) - timestamp(beginning)).total_seconds() if finish is not None else None


def review(db, incident):
    schema = db.execute("SELECT 1 FROM sqlite_schema WHERE name='timeline' AND type='table'").fetchone()
    rows = db.execute("SELECT seq,kind,at,actor,note FROM timeline WHERE incident=? ORDER BY at,seq",
                      (incident,)).fetchall() if schema else []
    events = [dict(zip(("id", "kind", "at", "actor", "note"), row)) for row in rows]
    return {"incident": incident, "events": events,
            "seconds_to_ack": duration(events, "opened", "acknowledged"),
            "seconds_to_resolve": duration(events, "opened", "resolved")}


def main(argv=None):
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--db", required=True, type=Path)
    sub = cli.add_subparsers(dest="operation", required=True)
    a = sub.add_parser("add")
    show = sub.add_parser("show")
    for item in (a, show):
        item.add_argument("incident")
    a.add_argument("kind", choices=KINDS)
    a.add_argument("--actor", required=True)
    a.add_argument("--note", required=True)
    a.add_argument("--at")
    args = cli.parse_args(argv)
    try:
        if not ID.fullmatch(args.incident):
            raise ValueError("Incident ID must be 1–64 letters, digits, periods, dashes, or underscores")
        if args.operation == "add":
            actor, note = args.actor.strip(), args.note.strip()
            if not 1 <= len(actor) <= 80 or not 1 <= len(note) <= 4000:
                raise ValueError("Enter an actor and a note of at most 80 and 4,000 characters")
            instant = timestamp(args.at)
            with closing(sqlite3.connect(args.db, timeout=5)) as db, db:
                result = add(db, args.incident, args.kind, instant, actor, note)
        elif args.db.is_file():
            with closing(sqlite3.connect(args.db.resolve().as_uri() + "?mode=ro", uri=True)) as db:
                result = review(db, args.incident)
        else:
            result = {"incident": args.incident, "events": [], "seconds_to_ack": None, "seconds_to_resolve": None}
    except (ValueError, OSError, OverflowError, sqlite3.Error) as exc:
        print(f"incident-timeline: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
