#!/usr/bin/env python3
"""Report starter values a brand still has to replace. Read only, no network."""
import argparse
import importlib.util
import json
from pathlib import Path
import re
import subprocess
import sys

sys.dont_write_bytecode = True  # Importing the brand policy must not leave a cache behind.
ROOT = Path(__file__).resolve().parents[1]
STARTER = ROOT / "tools/fixtures/starter"
SUPPORTED = ("threads", "instagram")
# Text that exists only in the unfilled starter documents.
MARKERS = {
    "PLAYBOOK.md": ("*(replace with real pricing)*", "*(List exact paid unlocks)*", "*(List Pro unlocks)*",
                    "*(Example: if Monthly converts"),
    "METRICS.md": ("*(Define in `config.json`", "`YYYY-MM-DD"),
    "HYPOTHESES.md": ("*(Example)*", "exp-001-starter-example.md", "*(Add next highest-leverage"),
    "intel/SOURCES.md": ("r/<your_niche>", "@reference_creator_1", "@reference_creator_2", "@competitor_1"),
}
PLACEHOLDER = re.compile(r"yourbrand|example\.com", re.I)
PUBLIC_CORE = re.compile(r"github\.com[:/](getbichon|stiffjobs)/agentic-content-os(\.git)?/?$", re.I)


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def check_config(cfg, base, todo, confirm):
    brand = cfg["brand"] if isinstance(cfg["brand"], dict) else {"name": cfg["brand"]}
    for key, value in brand.items():
        if PLACEHOLDER.search(json.dumps(value)):
            todo.append(("config.json", f"brand.{key} still has the starter value"))
    if brand.get("monthlyPriceAnchor") == base["brand"]["monthlyPriceAnchor"]:
        confirm.append(("config.json", "brand.monthlyPriceAnchor equals the starter example"))
    if cfg["northStar"]["metric"] == base["northStar"]["metric"]:
        confirm.append(("config.json", "northStar.metric equals the starter example"))
    if cfg["feedback"]["topics"] == base["feedback"]["topics"]:
        confirm.append(("config.json", "feedback.topics equals the starter example"))


def check_profiles(cfg, policy, todo, confirm):
    keys = [p.get("key") for p in cfg["allowlistedProfiles"]]
    if len(set(keys)) != len(keys):
        todo.append(("config.json", "allowlistedProfiles has duplicate keys"))
    active = [p for p in cfg["allowlistedProfiles"]
              if p.get("autonomy") in ("L1", "L2") and not p.get("paused")]
    if not active:
        todo.append(("config.json", "allowlistedProfiles has no active L1 or L2 account"))
    for profile in active:
        key = profile.get("key")
        if not re.fullmatch("[a-z][a-z_]{1,39}", key or ""):
            todo.append(("config.json", f"profile key {key!r} needs lowercase letters and underscores"))
        if PLACEHOLDER.search(profile.get("handle") or "yourbrand"):
            todo.append(("config.json", f"profile {key} needs its real handle"))
        if not profile.get("id") or profile["id"].startswith("profile_official_"):
            todo.append(("config.json", f"profile {key} needs the account ID from the publishing tool"))
        if profile.get("platform") not in SUPPORTED:
            confirm.append(("config.json", f"profile {key} uses {profile.get('platform')}, "
                            "which the draft checks do not accept yet"))
        if not policy.matches_profile(cfg, profile):
            todo.append(("tools/brand_policy.py", f"matches_profile rejects profile {key}"))
    if active and policy.matches_profile(cfg, dict(active[0], handle="@someone_else")):
        todo.append(("tools/brand_policy.py", "matches_profile accepts any handle"))


def check_state(cfg, state, base, policy, todo, confirm):
    name = "state/arms.json"
    if state["northStar"]["metric"] != cfg["northStar"]["metric"]:
        todo.append((name, "northStar.metric differs from config.json"))
    if state["northStar"].get("lastSnapshotDate") == base["northStar"]["lastSnapshotDate"]:
        todo.append((name, "northStar still has the starter baseline and date"))
    if state.get("goal", {}).get("windowStart") == base["goal"]["windowStart"]:
        todo.append((name, "goal still has the starter window"))
    starter_specs = {e["specFile"] for e in base["experiments"].values()}
    for key, experiment in state.get("experiments", {}).items():
        if experiment.get("specFile") in starter_specs:
            todo.append((name, f"{key} is the starter experiment"))
    if state["arms"]["personas"].keys() == base["arms"]["personas"].keys():
        confirm.append((name, "arms.personas equals the starter example"))
    for channel in sorted(set(policy.CHANNELS.values()) - state["arms"]["channels"].keys()):
        todo.append(("tools/brand_policy.py", f"CHANNELS maps to {channel}, which is missing from arms.channels"))
    if policy.TIMEZONE is None:
        todo.append(("tools/brand_policy.py", "TIMEZONE is not set"))


def push_targets(root):
    try:
        out = subprocess.run(["git", "-C", str(root), "remote", "-v"], capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.SubprocessError):
        return []
    return [line.split()[:2] for line in out.stdout.splitlines() if line.endswith("(push)")]


def check(root):
    """Return (todo, confirm) lists of (file, message). An empty todo list means the brand is set up."""
    todo, confirm = [], []
    base_cfg, base_state = read(STARTER / "config.json"), read(STARTER / "state/arms.json")
    cfg, state = read(root / "config.json"), read(root / "state/arms.json")
    spec = importlib.util.spec_from_file_location("onboard_brand_policy", root / "tools/brand_policy.py")
    policy = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(policy)
    check_config(cfg, base_cfg, todo, confirm)
    check_profiles(cfg, policy, todo, confirm)
    check_state(cfg, state, base_state, policy, todo, confirm)
    for name, markers in MARKERS.items():
        path = root / name
        text = path.read_text(encoding="utf-8") if path.is_file() else None
        if text is None:
            todo.append((name, "file is missing"))
        elif left := [marker for marker in markers if marker in text]:
            todo.append((name, "still has starter text: " + ", ".join(left)))
    gold = root / "state/creative_eval_gold.json"
    starter_ids = {item["id"] for item in read(STARTER / "state/creative_eval_gold.json")["items"]}
    if gold.is_file() and starter_ids & {item.get("id") for item in read(gold).get("items", [])}:
        todo.append(("state/creative_eval_gold.json", "still has starter examples"))
    for remote, url in push_targets(root):
        if PUBLIC_CORE.search(url):
            todo.append(("git", f"remote {remote} would push brand data to the public repository"))
    return todo, confirm


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", nargs="?", type=Path, default=ROOT, help="Brand workspace, default is this one")
    root = parser.parse_args().root.resolve()
    try:
        todo, confirm = check(root)
    except (OSError, ValueError, KeyError, AttributeError, TypeError, SyntaxError) as exc:
        print(f"ONBOARDING CHECK FAILED: cannot read the brand settings ({type(exc).__name__}: {exc})")
        return 2
    for title, rows in (("Replace before any brand work", todo), ("Confirm these are intentional", confirm)):
        if rows:
            print(f"{title}:")
            for name, message in rows:
                print(f"  - {name}: {message}")
    if todo:
        print(f"ONBOARDING INCOMPLETE: {len(todo)} items. Follow BOOTSTRAP.md and interview the owner.")
        return 1
    print("ONBOARDING COMPLETE: no starter values block this brand.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
