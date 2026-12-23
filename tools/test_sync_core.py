"""Offline tests for the release gate. No real checkout is enrolled."""
import json
from pathlib import Path
import shutil
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

import sync_core as sync
import feedback


class ReleaseTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name).resolve()
        self.roots = [self.root / name for name in ("one", "two")]
        self.registry = self.root / "registry"
        self.pending = self.root / "journal"
        for name, value in (("REGISTRY", self.registry), ("JOURNAL", self.pending)):
            p = patch.object(sync, name, value)
            p.start()
            self.addCleanup(p.stop)
        self.source = {name: b"release" for name in sync.SHARED + sync.TEMPLATE}
        self.targets = {}
        for root in self.roots:
            root.mkdir()
            (root / "config.json").write_text(root.name)
            (root / "state").mkdir()
            (root / "state/arms.json").write_text(root.name)
            self.targets[str(root)] = {"hashes": {}, "template": False}

    def test_sync_and_replay_leave_brand_policy_and_data_local(self):
        changes, targets = sync.build_changes(self.source, self.targets)
        sync.install(changes, {"targets": targets})
        self.assertFalse(sync.build_changes(self.source, targets)[0])
        for root in self.roots:
            self.assertEqual((root / "config.json").read_text(), root.name)
            self.assertEqual((root / "state/arms.json").read_text(), root.name)
            self.assertFalse((root / "tools/brand_policy.py").exists())
            for name in sync.SHARED:
                self.assertEqual((root / name).read_bytes(), b"release")

    def test_local_edit_and_symlink_are_never_overwritten(self):
        changes, targets = sync.build_changes(self.source, self.targets)
        sync.install(changes, {"targets": targets})
        local = self.roots[1] / "SKILL.md"
        local.write_text("workspace edits")
        with self.assertRaises(ValueError):
            sync.build_changes(self.source, targets)
        local.unlink()
        local.symlink_to(self.roots[0] / "SKILL.md")
        with self.assertRaises(ValueError):
            sync.build_changes(self.source, targets)

    def test_second_brand_failure_restores_first_even_after_interruption(self):
        changes, targets = sync.build_changes(self.source, self.targets)
        sync.install(changes, {"targets": targets})
        changes, updated = sync.build_changes(dict.fromkeys(self.source, b"next"), targets)
        original = sync.atomic
        def fail(path, data):
            if self.roots[1] in path.parents and data == b"next":
                raise OSError("simulated interrupted write")
            original(path, data)
        with patch.object(sync, "atomic", fail), self.assertRaises(OSError):
            sync.install(changes, {"targets": updated})
        self.assertFalse(self.pending.exists())
        self.assertFalse(sync.build_changes(self.source, targets)[0])

    def test_failed_replay_does_not_modify_a_target(self):
        root = self.roots[0]
        (root / "tools").mkdir()
        (root / "tools/test_broken.py").write_text("raise RuntimeError('bad release')")
        with self.assertRaises(ValueError):
            sync.test_tree(root, self.source)
        self.assertFalse((root / "SKILL.md").exists())
        self.assertEqual((root / "config.json").read_text(), root.name)

    def test_legacy_store_stays_readable_before_and_after_slot_migration(self):
        import datetime as dt
        path = self.root / "legacy.sqlite3"
        now = dt.datetime.now(dt.timezone.utc)
        at = (now - dt.timedelta(days=3)).replace(microsecond=0).isoformat()
        cutoff = now - dt.timedelta(days=30)
        with sqlite3.connect(path) as db:
            db.execute("CREATE TABLE events(kind, at, hours, data, PRIMARY KEY(kind, at, hours))")
            db.execute("INSERT INTO events VALUES ('reply', ?, 0, ?)", (at, '{"kind":"reply"}'))
            db.execute("INSERT INTO events VALUES ('reply', ?, 48, ?)", (at, '{"responses":1}'))
            db.commit()
            before = feedback.load_events(path, cutoff, cutoff)
            feedback.record(db, [dict(kind="reply", at=at, hours=24, responses=1, qualified=0, negative=0)],
                            {}, {}, "threads", False, now)
            after = feedback.load_events(path, cutoff, cutoff)
        self.assertEqual(before[1], after[1])
        self.assertEqual(after[0][0]["slot"], 0)
        self.assertEqual(after[0][0][48], before[0][0][48])
        self.assertEqual(after[0][0][24]["responses"], 1)

    def new_brand(self, name, **changes):
        """A workspace after BOOTSTRAP, sharing no profile key, topic, persona or price with the starter."""
        brand = self.root / name
        shutil.copytree(sync.STARTER, brand)
        shutil.copytree(sync.ROOT / "tools", brand / "tools", ignore=shutil.ignore_patterns(
            "__pycache__", "sync_core.py", "test_sync_core.py", "test_blog.py", "test_audio_timing.py"),
            dirs_exist_ok=True)
        cfg = json.loads((brand / "config.json").read_text())
        cfg["brand"].update(name="Clinic", domain="clinic.example", monthlyPriceAnchor="$88/mo")
        cfg["northStar"]["metric"] = "booked_visits"
        cfg["allowlistedProfiles"] = [
            dict(id="p1", key="clinic_threads", handle="@clinic", platform="threads", autonomy="L1"),
            dict(id="p2", key="clinic_reels", handle="@clinic", platform="instagram", autonomy="L2")]
        cfg["feedback"].update(topics=["whitening", "implants"], minTrials=4, minDays=3)
        cfg["feedback"]["coldReplies"].update(start=3, max=6)
        cfg["language"]["bannedCliches"].append("checklist")
        cfg.update(changes)
        (brand / "config.json").write_text(json.dumps(cfg))
        state = json.loads((brand / "state/arms.json").read_text())
        personas = state["arms"]["personas"]
        state["arms"]["personas"] = {"parent": personas["agency"], "retiree": personas["small_brand"]}
        state["arms"]["channels"].pop("threads_carousel")
        state["experiments"] = {}
        (brand / "state/arms.json").write_text(json.dumps(state))
        (brand / "state/creative_eval_gold.json").write_text('{"items": []}')
        shutil.rmtree(brand / "drafts")
        (brand / "tools/brand_policy.py").write_text(
            (brand / "tools/brand_policy.py").read_text().split("def matches_profile")[0]
            + "def matches_profile(cfg, profile):\n    return profile.get('handle') == '@clinic'\n")
        return brand

    def test_unrelated_brand_can_enrol(self):
        sync.test_tree(self.new_brand("clinic"), {})

    def test_threads_only_brand_can_enrol(self):
        brand = self.new_brand("threads-only", allowlistedProfiles=[
            dict(id="p1", key="clinic_threads", handle="@clinic", platform="threads", autonomy="L1")])
        cfg = json.loads((brand / "config.json").read_text())
        del cfg["feedback"]["formats"]["instagram"]
        (brand / "config.json").write_text(json.dumps(cfg))
        sync.test_tree(brand, {})

    def test_profile_policy_that_rejects_every_account_blocks_enrolment(self):
        brand = self.new_brand("mismatch")
        policy = brand / "tools/brand_policy.py"
        policy.write_text(policy.read_text().replace("@clinic", "@someone_else"))
        with self.assertRaisesRegex(ValueError, "mismatch replay failed"):
            sync.test_tree(brand, {})

    def test_replay_copies_only_snapshots_named_by_brand_tests(self):
        brand = self.root / "snap"
        (brand / "tools").mkdir(parents=True)
        (brand / "snapshots").mkdir()
        for name in ("needed.json", "private.json"):
            (brand / "snapshots" / name).write_text("{}")
        (brand / "tools/test_local.py").write_text(
            "import unittest\nfrom pathlib import Path\n"
            "class T(unittest.TestCase):\n"
            "    def test_files(self):\n"
            "        self.assertEqual([p.name for p in Path('snapshots').iterdir()], ['needed.json'])\n")
        sync.test_tree(brand, {})
