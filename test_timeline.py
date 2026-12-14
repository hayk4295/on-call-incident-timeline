import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

ROOT = Path(__file__).resolve().parent


class TimelineTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.db = Path(temp.name) / "ops.db"

    def cli(self, *args):
        return subprocess.run([sys.executable, str(ROOT / "timeline.py"), "--db", str(self.db), *args],
                              capture_output=True, text=True, timeout=10)

    def test_notes_ordered_by_utc_even_when_entered_late(self):
        for kind, at in (("resolved","2027-01-12T09:18Z"),("opened","2027-01-12T13:00+04:00"),
                         ("acknowledged","2027-01-12T09:04Z")):
            result = self.cli("add","INC-1",kind,"--actor","ops","--note",kind,"--at",at)
            self.assertEqual(result.returncode,0,result.stderr)
        report = json.loads(self.cli("show","INC-1").stdout)
        self.assertEqual([e["kind"] for e in report["events"]],["opened","acknowledged","resolved"])
        self.assertEqual((report["seconds_to_ack"],report["seconds_to_resolve"]),(240,1080))

    def test_show_does_not_create_missing_database(self):
        self.assertEqual(json.loads(self.cli("show","INC-1").stdout)["events"],[])
        self.assertFalse(self.db.exists())

    def test_offset_and_incident_id_validation(self):
        result = self.cli("add","INC-1","opened","--actor","ops","--note","test","--at","2027-01-12T09:00")
        self.assertEqual(result.returncode,2)
        self.assertIn("offset",result.stderr)
        self.assertEqual(self.cli("show","bad id").returncode,2)

    def test_incident_filters_and_missing_metrics(self):
        self.cli("add","INC-1","handoff","--actor","ops","--note","See owner")
        self.cli("add","INC-2","opened","--actor","ops","--note","Investigate")
        report = json.loads(self.cli("show","INC-1").stdout)
        self.assertEqual(len(report["events"]),1)
        self.assertIsNone(report["seconds_to_resolve"])
