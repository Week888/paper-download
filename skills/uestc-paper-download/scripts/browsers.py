#!/usr/bin/env python3
"""Discover Chromium-family browsers on this machine.

Playwright can only drive Chromium/Chrome/Edge. Firefox and Safari are
listed if present but never selected.

Priority when launching WebVPN:
  1. PAPER_CHROME (must exist)
  2. Playwright-managed Chromium (dedicated, no singleton lock)
  3. None → Playwright bundled Chromium from `playwright install`
  4. Microsoft Edge, then Chrome, then Chromium, then Brave
"""

from __future__ import annotations

import json
import os
import shutil
import sys
from pathlib import Path

CONFIG_NAME = "browser.json"

Kind = str  # playwright | edge | chrome | chromium | brave | env | other


def _ok(path: Path | None) -> Path | None:
    if path is None:
        return None
    try:
        p = path.expanduser()
        if p.is_file():
            return p.resolve()
    except OSError:
        return None
    return None


def _which(name: str) -> Path | None:
    found = shutil.which(name)
    return _ok(Path(found)) if found else None


def _win_app_path(exe: str) -> Path | None:
    if sys.platform != "win32":
        return None
    try:
        import winreg
    except ImportError:
        return None
    sub = rf"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\{exe}"
    flags = [0]
    if hasattr(winreg, "KEY_WOW64_64KEY"):
        flags.append(winreg.KEY_WOW64_64KEY)
    if hasattr(winreg, "KEY_WOW64_32KEY"):
        flags.append(winreg.KEY_WOW64_32KEY)
    for hive in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
        for wow in flags:
            try:
                key = winreg.OpenKey(hive, sub, 0, winreg.KEY_READ | wow)
                val, _ = winreg.QueryValueEx(key, None)
                winreg.CloseKey(key)
            except OSError:
                continue
            hit = _ok(Path(os.path.expandvars(val)))
            if hit:
                return hit
    return None


def _playwright_cache() -> list[Path]:
    roots: list[Path] = []
    env = os.environ.get("PLAYWRIGHT_BROWSERS_PATH")
    if env and env != "0":
        roots.append(Path(env))
    home = Path.home()
    roots.extend(
        [
            home / "AppData" / "Local" / "ms-playwright",
            home / ".cache" / "ms-playwright",
            home / "Library" / "Caches" / "ms-playwright",
        ]
    )
    out: list[Path] = []
    patterns = (
        "chromium-*/chrome-win64/chrome.exe",
        "chromium-*/chrome-win/chrome.exe",
        "chromium_headless_shell-*/chrome-win64/chrome.exe",
        "chromium-*/chrome-linux64/chrome",
        "chromium-*/chrome-linux/chrome",
        "chromium-*/chrome-mac/Chromium.app/Contents/MacOS/Chromium",
        "chromium-*/chrome-mac-arm64/Chromium.app/Contents/MacOS/Chromium",
    )
    seen: set[Path] = set()
    for root in roots:
        if not root.is_dir():
            continue
        for pat in patterns:
            for p in sorted(root.glob(pat), reverse=True):
                hit = _ok(p)
                if hit and hit not in seen:
                    seen.add(hit)
                    out.append(hit)
    return out


def _system_candidates() -> list[tuple[Kind, Path]]:
    raw: list[tuple[Kind, str | Path]] = []
    home = Path.home()

    if sys.platform == "win32":
        pf = Path(os.environ.get("ProgramFiles", r"C:\Program Files"))
        pf86 = Path(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)"))
        local = Path(os.environ.get("LOCALAPPDATA", home / "AppData" / "Local"))
        raw.extend(
            [
                ("edge", pf / "Microsoft/Edge/Application/msedge.exe"),
                ("edge", pf86 / "Microsoft/Edge/Application/msedge.exe"),
                ("chrome", pf / "Google/Chrome/Application/chrome.exe"),
                ("chrome", pf86 / "Google/Chrome/Application/chrome.exe"),
                ("chrome", local / "Google/Chrome/Application/chrome.exe"),
                ("chromium", local / "Chromium/Application/chrome.exe"),
                ("brave", pf / "BraveSoftware/Brave-Browser/Application/brave.exe"),
                ("brave", local / "BraveSoftware/Brave-Browser/Application/brave.exe"),
            ]
        )
        for exe, kind in (
            ("msedge.exe", "edge"),
            ("chrome.exe", "chrome"),
            ("brave.exe", "brave"),
            ("chromium.exe", "chromium"),
        ):
            hit = _win_app_path(exe) or _which(exe)
            if hit:
                raw.append((kind, hit))
    else:
        raw.extend(
            [
                ("chrome", "/usr/bin/google-chrome"),
                ("chrome", "/usr/bin/google-chrome-stable"),
                ("chrome", "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"),
                ("edge", "/usr/bin/microsoft-edge"),
                ("edge", "/usr/bin/microsoft-edge-stable"),
                ("edge", "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge"),
                ("chromium", "/usr/bin/chromium"),
                ("chromium", "/usr/bin/chromium-browser"),
                ("chromium", "/snap/bin/chromium"),
                ("chromium", "/Applications/Chromium.app/Contents/MacOS/Chromium"),
                ("brave", "/usr/bin/brave-browser"),
                ("brave", "/Applications/Brave Browser.app/Contents/MacOS/Brave Browser"),
            ]
        )
        for name, kind in (
            ("google-chrome", "chrome"),
            ("google-chrome-stable", "chrome"),
            ("microsoft-edge", "edge"),
            ("chromium", "chromium"),
            ("chromium-browser", "chromium"),
            ("brave-browser", "brave"),
        ):
            hit = _which(name)
            if hit:
                raw.append((kind, hit))

    seen: set[Path] = set()
    out: list[tuple[Kind, Path]] = []
    for kind, item in raw:
        hit = _ok(Path(item) if not isinstance(item, Path) else item)
        if hit and hit not in seen:
            seen.add(hit)
            out.append((kind, hit))
    return out


def scan_browsers() -> list[tuple[Kind, Path]]:
    found: list[tuple[Kind, Path]] = []
    for p in _playwright_cache():
        found.append(("playwright", p))
    found.extend(_system_candidates())
    return found


def pick_chromium(found: list[tuple[Kind, Path]] | None = None) -> Path | None:
    """Return an executable, or None to use Playwright's bundled Chromium."""
    env = os.environ.get("PAPER_CHROME")
    if env:
        p = _ok(Path(env))
        if not p:
            raise SystemExit(f"PAPER_CHROME not found: {env}")
        print(f"BROWSER_PICK env {p}", flush=True)
        return p

    found = found if found is not None else scan_browsers()
    for kind, path in found:
        if kind == "playwright":
            print(f"BROWSER_PICK playwright {path}", flush=True)
            return path

    # No cached Playwright build: omit executable_path so Playwright uses
    # the copy from `python -m playwright install chromium`.
    print("BROWSER_PICK playwright-bundled (no system executable pinned)", flush=True)
    return None


def log_scan(found: list[tuple[Kind, Path]] | None = None) -> list[tuple[Kind, Path]]:
    found = found if found is not None else scan_browsers()
    if not found:
        print("BROWSER_SCAN none (will use Playwright bundled Chromium)", flush=True)
        return found
    for kind, path in found:
        print(f"BROWSER_SCAN {kind} {path}", flush=True)
    return found


def fallbacks_after(picked: Path | None, found: list[tuple[Kind, Path]]) -> list[Path | None]:
    """Later launch attempts if the first executable fails.

    Always includes None (Playwright bundled Chromium) plus Edge/Chrome/etc.
    """
    order = ("edge", "chrome", "chromium", "brave")
    out: list[Path | None] = []
    if picked is not None:
        out.append(None)
    for want in order:
        for kind, path in found:
            if kind == want and path != picked and path not in out:
                out.append(path)
    return out


def skill_root() -> Path:
    return Path(__file__).resolve().parent.parent


def config_path(root: Path | None = None) -> Path:
    return (root or skill_root()) / CONFIG_NAME


def write_config(root: Path | None = None) -> Path:
    """Scan once (install / --configure) and freeze the result."""
    root = root or skill_root()
    found = log_scan()
    picked = pick_chromium(found)
    kind = "bundled"
    if os.environ.get("PAPER_CHROME") and picked is not None:
        kind = "env"
    elif picked is not None:
        for label, path in found:
            if path == picked:
                kind = label
                break
    fallbacks = [str(p) for p in fallbacks_after(picked, found) if p is not None]
    data = {
        "browser": str(picked) if picked else None,
        "kind": kind,
        "fallbacks": fallbacks,
        "profile": None,
    }
    path = config_path(root)
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    print(f"BROWSER_CONFIG {path}", flush=True)
    return path


def read_configured_browser(root: Path | None = None) -> tuple[bool, Path | None, str]:
    """Return (usable, executable_or_None, reason). Does not scan.

    usable True + executable None means Playwright bundled Chromium.
    """
    env = os.environ.get("PAPER_CHROME")
    if env:
        p = _ok(Path(env))
        if not p:
            return False, None, f"PAPER_CHROME not found: {env}"
        return True, p, "env"

    path = config_path(root)
    if not path.is_file():
        return False, None, "missing browser.json"
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        return False, None, f"invalid browser.json: {exc}"

    raw = data.get("browser")
    if not raw:
        return True, None, "bundled"
    picked = _ok(Path(raw))
    if picked is None:
        return False, None, f"stale browser path: {raw}"
    return True, picked, str(data.get("kind") or "config")


def ensure_configured_browser(root: Path | None = None) -> Path | None:
    """Use browser.json if the path still exists; otherwise rescan and rewrite."""
    root = root or skill_root()
    ok, exe, why = read_configured_browser(root)
    if ok:
        print(f"BROWSER_CONFIG {why} {exe or '(playwright bundled)'}", flush=True)
        return exe
    print(f"BROWSER_RECONFIG {why}", flush=True)
    write_config(root)
    ok, exe, why = read_configured_browser(root)
    if not ok:
        raise SystemExit(f"browser reconfigure failed: {why}")
    print(f"BROWSER_CONFIG {why} {exe or '(playwright bundled)'}", flush=True)
    return exe


def reconfigure_browser(root: Path | None = None) -> Path | None:
    """Force a rescan after a launch error."""
    root = root or skill_root()
    print("BROWSER_RECONFIG launch failed; scanning again", flush=True)
    write_config(root)
    ok, exe, why = read_configured_browser(root)
    if not ok:
        raise SystemExit(f"browser reconfigure failed: {why}")
    print(f"BROWSER_CONFIG {why} {exe or '(playwright bundled)'}", flush=True)
    return exe


def load_launch_plan(root: Path | None = None) -> tuple[Path | None, list[Path | None]]:
    """Back-compat: configured executable plus bundled fallback only."""
    exe = ensure_configured_browser(root)
    fallbacks: list[Path | None] = [None] if exe is not None else []
    return exe, fallbacks


if __name__ == "__main__":
    if "--write-config" in sys.argv:
        write_config()
    else:
        print("usage: python browsers.py --write-config", flush=True)
        raise SystemExit(2)
