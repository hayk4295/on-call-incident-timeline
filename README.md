# On-call Incident Timeline

Append human-written operational notes to a local SQLite file, then review events in UTC order. Useful for shift handoff and incident reviews. Python 3.10+, standard library.

```text
python timeline.py --db lab.db add INC-42 opened --actor primary --note "Health check failed" --at 2027-01-12T13:00+04:00
python timeline.py --db lab.db add INC-42 acknowledged --actor primary --note "Started investigation" --at 2027-01-12T09:04Z
python timeline.py --db lab.db add INC-42 resolved --actor primary --note "Health check recovered" --at 2027-01-12T09:18Z
python timeline.py --db lab.db show INC-42
```

Expected: 240 seconds to acknowledge, 1,080 seconds to resolve. Metrics use the first qualifying event at or after the first opening; unavailable metrics are null. Supply an offset when backdating a note or omit the time to use now. The CLI only appends, but the SQLite file is not tamper-proof. Keep it private and never record credentials or unrelated personal details.

**Exercise:** Append a late-arriving observation with an earlier timestamp. Show the timeline again and check that the original notes are preserved in chronological order.

```text
python -m unittest discover -v
```
