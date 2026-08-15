#!/usr/bin/env python3
"""Install uestc-paper-download into agent skill directories.

Examples:
  python install.py
  python install.py --link
  python install.py --targets grok,claude,codex,pi
  python install.py --project
  python install.py --playwright
  python install.py --configure
"""

from __future__ import annotations

import argparse
import os
import shutil
import sys
from pathlib import Path

NAME = "uestc-paper-download"
ROOT = Path(__file__).resolve().parent
SRC = ROOT / "skills" / NAME

# User-scope destinations. Keys are --targets names.
USER_SKILL_PARENTS = {
    "grok": Path.home() / ".grok" / "skills",
    "claude": Path.home() / ".claude" / "skills",
    "codex": Path.home() / ".codex" / "skills",
    "pi": Path.home() / ".pi" / "skills",
    "agents": Path.home() / ".agents" / "skills",
}

PROJECT_SKILL_PARENTS = {
    "grok": Path(".grok") / "skills",
    "claude": Path(".claude") / "skills",
    "codex": Path(".codex") / "skills",
    "pi": Path(".pi") / "skills",
    "agents": Path(".agents") / "skills",
}

DEFAULT_TARGETS = ("grok", "claude", "codex", "pi", "agents")


def die(msg: str) -> None:
    print(f"ERROR {msg}", file=sys.stderr)
    raise SystemExit(1)


def remove_dest(dest: Path) -> None:
    if dest.is_symlink() or dest.is_file():
        dest.unlink()
        return
    if dest.is_dir():
        shutil.rmtree(dest)


def install_one(dest: Path, link: bool) -> str:
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists() or dest.is_symlink():
        remove_dest(dest)
    if link:
        try:
            os.symlink(SRC, dest, target_is_directory=True)
            return f"link {dest} -> {SRC}"
        except OSError as exc:
            print(f"WARN symlink failed ({exc}); copying instead", flush=True)
    shutil.copytree(SRC, dest)
    return f"copy {dest}"


def configure_skill(skill_root: Path) -> None:
    scripts = skill_root / "scripts"
    if str(scripts) not in sys.path:
        sys.path.insert(0, str(scripts))
    from browsers import write_config

    write_config(skill_root)


def maybe_playwright() -> None:
    import subprocess

    cmd = [sys.executable, "-m", "pip", "install", "playwright"]
    print("RUN", " ".join(cmd), flush=True)
    subprocess.check_call(cmd)
    cmd = [sys.executable, "-m", "playwright", "install", "chromium"]
    print("RUN", " ".join(cmd), flush=True)
    subprocess.check_call(cmd)


def main() -> int:
    parser = argparse.ArgumentParser(description="Install uestc-paper-download for Grok/Claude/Codex/Pi")
    parser.add_argument(
        "--targets",
        default=",".join(DEFAULT_TARGETS),
        help="Comma list: grok,claude,codex,pi,agents (default: all)",
    )
    parser.add_argument("--project", action="store_true", help="Also install into the current project (./.claude/skills/...)")
    parser.add_argument("--link", action="store_true", help="Symlink to this repo instead of copying")
    parser.add_argument("--playwright", action="store_true", help="pip install playwright and Chromium")
    parser.add_argument(
        "--configure",
        action="store_true",
        help="Rescan browsers and rewrite browser.json (no copy)",
    )
    parser.add_argument("--uninstall", action="store_true", help="Remove installed skill dirs only")
    args = parser.parse_args()

    if not (SRC / "SKILL.md").is_file():
        die(f"missing skill payload: {SRC / 'SKILL.md'}")

    wanted = [t.strip().lower() for t in args.targets.split(",") if t.strip()]
    unknown = [t for t in wanted if t not in USER_SKILL_PARENTS]
    if unknown:
        die(f"unknown targets: {unknown}")

    jobs: list[Path] = [USER_SKILL_PARENTS[t] / NAME for t in wanted]
    if args.project:
        jobs.extend(PROJECT_SKILL_PARENTS[t] / NAME for t in wanted)

    print(f"SRC {SRC}", flush=True)

    if args.playwright and not args.uninstall:
        maybe_playwright()

    if not args.uninstall:
        configure_skill(SRC)

    if args.configure and not args.uninstall:
        for dest in jobs:
            if dest.resolve() == SRC.resolve() or dest.is_symlink():
                continue
            if (dest / "SKILL.md").is_file():
                shutil.copy2(SRC / "browser.json", dest / "browser.json")
                print(f"BROWSER_CONFIG {dest / 'browser.json'}", flush=True)
            else:
                print(f"SKIP configure missing {dest}", flush=True)
        print("DONE", flush=True)
        return 0

    for dest in jobs:
        if args.uninstall:
            if dest.exists() or dest.is_symlink():
                remove_dest(dest)
                print(f"REMOVED {dest}", flush=True)
            else:
                print(f"SKIP missing {dest}", flush=True)
            continue
        print(install_one(dest, args.link), flush=True)

    print("DONE", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
