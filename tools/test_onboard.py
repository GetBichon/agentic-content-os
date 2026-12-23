"""Onboarding check replays on disposable brands. Never reads the live workspace."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

import onboard


def edit(path, change):
    data = json.loads(path.read_text())
    change(data)
    path.write_text(json.dumps(data))


class OnboardTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / "brand"
        shutil.copytree(onboard.STARTER, self.root)
        (self.root / "intel").mkdir()
        for name, markers in onboard.MARKERS.items():
            (self.root / name).write_text("\n".join(markers))

    def finish(self):
        """Apply every BOOTSTRAP step with unrelated values."""
        def config(cfg):
            cfg["brand"] = dict(name="Clinic", domain="clinic.tw", baseUrl="https://clinic.tw", forbiddenUrls=[])
            cfg["northStar"]["metric"] = "booked_visits"
            cfg["feedback"]["topics"] = ["whitening"]
            cfg["allowlistedProfiles"] = [
                dict(id="17841", key="clinic_threads", handle="@clinic", platform="threads", autonomy="L1")]

        def state(data):
            data["northStar"].update(metric="booked_visits", baseline=4, lastSnapshotDate="2026-12-23")
            data["goal"]["windowStart"] = "2026-12-23"
            data["experiments"] = {}
            data["arms"]["personas"] = {"parent": data["arms"]["personas"]["agency"]}

        edit(self.root / "config.json", config)
        edit(self.root / "state/arms.json", state)
        edit(self.root / "state/creative_eval_gold.json", lambda gold: gold.update(items=[]))
        for name in onboard.MARKERS:
            (self.root / name).write_text("Clinic facts")
        policy = self.root / "tools/brand_policy.py"
        policy.write_text(policy.read_text().replace("TIMEZONE = None", "TIMEZONE = dt.timezone.utc").replace(
            "return True", "return profile.get('handle') == '@clinic'"))

    def files(self, rows):
        return {name for name, _ in rows}

    def run_cli(self):
        return subprocess.run([sys.executable, onboard.__file__, str(self.root)], capture_output=True, text=True)

    def test_untouched_starter_is_blocked_in_every_file(self):
        todo, confirm = onboard.check(self.root)
        self.assertEqual(self.files(todo), {"config.json", "state/arms.json", "tools/brand_policy.py",
                                            "state/creative_eval_gold.json", *onboard.MARKERS})
        self.assertEqual(len(confirm), 4)
        self.assertEqual(self.run_cli().returncode, 1)

    def test_finished_brand_passes_without_writing_files(self):
        self.finish()
        self.assertEqual(onboard.check(self.root), ([], []))
        before = sorted(self.root.rglob("*"))
        result = self.run_cli()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(sorted(self.root.rglob("*")), before)

    def test_one_forgotten_step_is_reported(self):
        self.finish()
        policy = self.root / "tools/brand_policy.py"
        arms, config = self.root / "state/arms.json", self.root / "config.json"
        for path, change, name in (
            (policy, lambda s: s.replace("== '@clinic'", "!= ''"), "tools/brand_policy.py"),
            (policy, lambda s: s.replace("'@clinic'", "'@typo'"), "tools/brand_policy.py"),
            (policy, lambda s: s.replace('"threads_carousel"', '"renamed"'), "tools/brand_policy.py"),
            (arms, lambda s: s.replace("booked_visits", "other"), "state/arms.json"),
            (config, lambda s: s.replace("clinic_threads", "Clinic-1"), "config.json"),
            (config, lambda s: s.replace('"L1"', '"L0"'), "config.json"),
            (self.root / "PLAYBOOK.md", lambda s: s + onboard.MARKERS["PLAYBOOK.md"][0], "PLAYBOOK.md"),
        ):
            original = path.read_text()
            changed = change(original)
            self.assertNotEqual(changed, original)
            path.write_text(changed)
            self.assertEqual(self.files(onboard.check(self.root)[0]), {name})
            path.write_text(original)

    def test_values_that_may_be_intentional_only_ask_for_confirmation(self):
        self.finish()
        edit(self.root / "config.json", lambda cfg: cfg["allowlistedProfiles"].append(
            dict(id="9", key="clinic_x", handle="@clinic", platform="x", autonomy="L1")))
        todo, confirm = onboard.check(self.root)
        self.assertEqual((todo, len(confirm)), ([], 1))

    def test_pushing_brand_data_to_the_public_repository_is_blocked(self):
        self.finish()
        def git(*args):
            subprocess.run(["git", "-C", str(self.root), *args], check=True, capture_output=True)
        git("init")
        git("remote", "add", "upstream", "https://github.com/GetBichon/agentic-content-os.git")
        self.assertEqual(self.files(onboard.check(self.root)[0]), {"git"})
        git("remote", "set-url", "--push", "upstream", "DISABLED")
        git("remote", "add", "origin", "git@github.com:clinic/agentic-content-os.git")
        self.assertEqual(onboard.check(self.root)[0], [])

    def test_unreadable_settings_fail_without_a_traceback(self):
        (self.root / "config.json").write_text("{")
        result = self.run_cli()
        self.assertEqual((result.returncode, result.stderr), (2, ""))


if __name__ == "__main__":
    unittest.main()
