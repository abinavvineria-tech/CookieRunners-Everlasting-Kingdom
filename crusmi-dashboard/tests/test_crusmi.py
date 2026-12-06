"""Tests for the CRUSMI Training Dashboard.

Run:  python3 -m unittest discover -s tests -v
Standard library only (unittest), no third-party packages required.
"""

from __future__ import annotations

import json
import shutil
import sys
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import crusmi_core as core  # noqa: E402


class DashboardTestCase(unittest.TestCase):
    """Every test runs against a throwaway copy of the data directory."""

    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="crusmi-test-"))
        self.data = self.tmp / "data"
        shutil.copytree(core.DATA_DIR, self.data)

        self._orig_dir = core.DATA_DIR
        self._orig_squad = core.SQUAD_FILE
        self._orig_training = core.TRAINING_FILE
        self._orig_matches = core.MATCHES_FILE

        core.DATA_DIR = self.data
        core.SQUAD_FILE = self.data / "squad.json"
        core.TRAINING_FILE = self.data / "training_log.json"
        core.MATCHES_FILE = self.data / "matches.json"

        self.today = date(2026, 12, 6)

    def tearDown(self) -> None:
        core.DATA_DIR = self._orig_dir
        core.SQUAD_FILE = self._orig_squad
        core.TRAINING_FILE = self._orig_training
        core.MATCHES_FILE = self._orig_matches
        shutil.rmtree(self.tmp, ignore_errors=True)


class TestDataLoading(DashboardTestCase):
    def test_squad_loads_with_metadata_and_members(self):
        squad = core.load_squad()
        self.assertIn("metadata", squad)
        self.assertGreater(len(squad["members"]), 0)
        self.assertEqual(squad["metadata"]["motto"], "One Run. One Dream. One United.")

    def test_confirmed_crusi_continuity_is_present(self):
        squad = core.load_squad()
        names = [m["name"] for m in squad["members"]]
        self.assertIn("Shadow Milk Cookie", names)
        self.assertIn("Captain Abinav", names)
        self.assertIn("OG White Lily", names)
        self.assertIn("Pure Vanilla Cookie", names)

    def test_head_coach_is_shadow_milk_cookie(self):
        squad = core.load_squad()
        self.assertEqual(squad["metadata"]["head_coach"], "Shadow Milk Cookie")
        coach = core.find_member(squad, "shadow milk cookie")
        self.assertIsNotNone(coach)
        assert coach is not None
        self.assertEqual(coach["role"], "Head Coach")

    def test_find_member_is_case_insensitive(self):
        squad = core.load_squad()
        self.assertIsNotNone(core.find_member(squad, "PURE VANILLA COOKIE"))
        self.assertIsNone(core.find_member(squad, "Nobody Cookie"))

    def test_invalid_json_raises_dashboard_error(self):
        broken = self.data / "broken.json"
        broken.write_text("{not valid json", encoding="utf-8")
        with self.assertRaises(core.DashboardError):
            core._read_json(broken)


class TestReadiness(DashboardTestCase):
    def test_member_with_no_sessions_scores_zero(self):
        squad = core.load_squad()
        member = {
            "id": "m-test",
            "name": "Test Cookie",
            "status": "active",
            "availability": "fit",
        }
        perf = core.member_performance(member, [], self.today)
        self.assertEqual(perf["readiness"], 0.0)
        self.assertEqual(perf["band"], "No Sessions Logged")
        self.assertIn("No training sessions logged yet", perf["flags"])

    def test_recent_training_raises_readiness(self):
        member = {"id": "m-test", "name": "Test Cookie", "status": "active", "availability": "fit"}
        entries = [
            {
                "member": "m-test",
                "date": (self.today - timedelta(days=i)).isoformat(),
                "minutes": 45,
                "rating": 8,
            }
            for i in range(4)
        ]
        perf = core.member_performance(member, entries, self.today)
        self.assertGreater(perf["readiness"], 70)
        self.assertEqual(perf["sessions_7d"], 4)
        self.assertEqual(perf["minutes_7d"], 180)
        self.assertEqual(perf["band"], "Match Sharp")
        self.assertEqual(perf["member_id"], "m-test")

    def test_old_sessions_do_not_count_towards_current_week(self):
        member = {"id": "m-test", "name": "Test Cookie", "status": "active", "availability": "fit"}
        entries = [
            {
                "member": "m-test",
                "date": (self.today - timedelta(days=20)).isoformat(),
                "minutes": 90,
                "rating": 10,
            }
        ]
        perf = core.member_performance(member, entries, self.today)
        self.assertEqual(perf["sessions_7d"], 0)
        self.assertEqual(perf["minutes_7d"], 0)
        self.assertEqual(perf["sessions_14d"], 0)

    def test_heavy_load_raises_a_flag(self):
        member = {"id": "m-test", "name": "Test Cookie", "status": "active", "availability": "fit"}
        entries = [
            {
                "member": "m-test",
                "date": (self.today - timedelta(days=i)).isoformat(),
                "minutes": 120,
                "rating": 8,
            }
            for i in range(3)
        ]
        perf = core.member_performance(member, entries, self.today)
        self.assertTrue(any("Heavy load" in f for f in perf["flags"]))

    def test_unavailable_member_is_flagged(self):
        member = {"id": "m-test", "name": "Test Cookie", "status": "active", "availability": "out"}
        perf = core.member_performance(member, [], self.today)
        self.assertTrue(any("Availability: out" in f for f in perf["flags"]))


class TestMutations(DashboardTestCase):
    def test_log_training_writes_entry(self):
        entry = core.add_training_entry(
            member_name="Shadow Milk Cookie",
            session="Morning drills",
            minutes=30,
            rating=7,
            date_str="2026-12-06",
            focus=["speed"],
        )
        self.assertEqual(entry["member_name"], "Shadow Milk Cookie")
        entries = core.load_training()["entries"]
        self.assertTrue(any(e["id"] == entry["id"] for e in entries))
        # persisted to disk, not just in memory
        raw = json.loads((self.data / "training_log.json").read_text(encoding="utf-8"))
        self.assertTrue(any(e["id"] == entry["id"] for e in raw["entries"]))

    def test_log_training_rejects_unknown_member(self):
        with self.assertRaises(core.DashboardError):
            core.add_training_entry("Ghost Cookie", "Drills", 30, 5)

    def test_log_training_rejects_bad_rating(self):
        with self.assertRaises(core.DashboardError):
            core.add_training_entry("Shadow Milk Cookie", "Drills", 30, 99)

    def test_log_training_rejects_bad_minutes(self):
        with self.assertRaises(core.DashboardError):
            core.add_training_entry("Shadow Milk Cookie", "Drills", 0, 5)

    def test_log_training_rejects_bad_date(self):
        with self.assertRaises(core.DashboardError):
            core.add_training_entry("Shadow Milk Cookie", "Drills", 30, 5, date_str="06-12-2026")

    def test_record_match_persists(self):
        match = core.record_match("Opponent FC", "W", "2-0", date_str="2026-12-06")
        raw = json.loads((self.data / "matches.json").read_text(encoding="utf-8"))
        self.assertTrue(any(m["id"] == match["id"] for m in raw["matches"]))

    def test_record_match_rejects_bad_result(self):
        with self.assertRaises(core.DashboardError):
            core.record_match("Opponent FC", "X", "2-0")

    def test_add_member_and_reject_duplicate(self):
        member = core.add_member("New Cookie", "Striker", position="Front")
        squad = core.load_squad()
        self.assertTrue(any(m["id"] == member["id"] for m in squad["members"]))
        with self.assertRaises(core.DashboardError):
            core.add_member("New Cookie", "Striker")

    def test_update_member_changes_fields(self):
        member = core.update_member("Pure Vanilla Cookie", availability="limited", position="Support")
        self.assertEqual(member["availability"], "limited")
        self.assertEqual(member["position"], "Support")

    def test_update_member_rejects_unknown_field(self):
        with self.assertRaises(core.DashboardError):
            core.update_member("Pure Vanilla Cookie", secret_field="x")


class TestDashboardPayload(DashboardTestCase):
    def test_payload_has_expected_sections(self):
        dash = core.build_dashboard(today=self.today)
        for key in ("metadata", "team", "members", "training_log", "matches", "alerts", "formula"):
            self.assertIn(key, dash)

    def test_team_summary_counts_records(self):
        dash = core.build_dashboard(today=self.today)
        team = dash["team"]
        self.assertEqual(team["squad_size"], len(dash["members"]))
        self.assertEqual(team["total_sessions"], len(dash["training_log"]))
        self.assertEqual(team["record"]["wins"], sum(1 for m in dash["matches"] if m["result"] == "W"))

    def test_purelily_members_both_present(self):
        dash = core.build_dashboard(today=self.today)
        names = [m["name"] for m in dash["members"]]
        self.assertIn("OG White Lily", names)
        self.assertIn("Pure Vanilla Cookie", names)

    def test_everbloom_agent_is_not_a_team_member(self):
        dash = core.build_dashboard(today=self.today)
        names = [m["name"].lower() for m in dash["members"]]
        self.assertNotIn("everbloom", names)
        self.assertNotIn("everbloom kingdom", names)


if __name__ == "__main__":
    unittest.main(verbosity=2)
