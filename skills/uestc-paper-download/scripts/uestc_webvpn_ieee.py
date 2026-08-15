#!/usr/bin/env python3
"""IEEE-only leftover. Prefer uestc_webvpn_download.py (IEEE + Elsevier + Springer + Nature + Wiley + ACM).

Download IEEE PDFs through UESTC WebVPN after the user logs in once.

Flow:
  1. Open https://webvpn.uestc.edu.cn/ in a dedicated Chromium window
  2. Wait until the user finishes CAS / MFA login
  3. Fetch IEEE PDFs in the background with the same session (no clicks)

Environment:
  PAPER_CHROME   optional path to chrome.exe (avoid daily Chrome; it is often a singleton)
  PAPER_PROFILE  optional Chromium user-data dir (default: ~/.uestc-webvpn-chrome)
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
import urllib.request
from pathlib import Path

IEEE_HOST_TOKEN = "77726476706e69737468656265737421f9f244993f20645f6c0dc7a59d50267b1ab4a9"
WEBVPN_HOME = "https://webvpn.uestc.edu.cn/"
IEEE_VPN = f"https://webvpn.uestc.edu.cn/https/{IEEE_HOST_TOKEN}"
DEFAULT_PROFILE = Path.home() / ".uestc-webvpn-chrome"


def resolve_chrome() -> Path | None:
    """Return an explicit chrome.exe, or None to use Playwright's bundled Chromium."""
    env = os.environ.get("PAPER_CHROME")
    if env:
        p = Path(env)
        if p.is_file():
            return p
        raise SystemExit(f"PAPER_CHROME not found: {env}")

    extras: list[Path] = []
    ms_win = Path.home() / r"AppData\Local\ms-playwright"
    ms_unix = Path.home() / ".cache" / "ms-playwright"
    if ms_win.is_dir():
        extras.extend(ms_win.glob("chromium-*/chrome-win64/chrome.exe"))
    if ms_unix.is_dir():
        extras.extend(ms_unix.glob("chromium-*/chrome-linux64/chrome"))
        extras.extend(ms_unix.glob("chromium-*/chrome-linux/chrome"))
    extras.extend(
        [
            Path(r"D:\Chrome\App\chrome.exe"),
            Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe"),
            Path(r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe"),
            Path.home() / r"AppData\Local\Google\Chrome\Application\chrome.exe",
            Path("/usr/bin/google-chrome"),
            Path("/usr/bin/google-chrome-stable"),
            Path("/usr/bin/chromium"),
            Path("/usr/bin/chromium-browser"),
            Path("/snap/bin/chromium"),
        ]
    )

    # Prefer Playwright Chromium so we do not collide with the user's daily browser.
    for p in extras:
        if p.is_file() and "ms-playwright" in str(p).replace("\\", "/"):
            return p
    return None


def ieee_url(path: str) -> str:
    if not path.startswith("/"):
        path = "/" + path
    return IEEE_VPN + path


def looks_like_pdf(data: bytes, content_type: str = "") -> bool:
    return data.startswith(b"%PDF")


def extract_arnumber(text: str) -> str | None:
    patterns = [
        r"arnumber=(\d+)",
        r"/document/(\d+)",
        r"/(\d{6,})\.pdf",
    ]
    for pat in patterns:
        m = re.search(pat, text, re.I)
        if m:
            return m.group(1)
    return None


def resolve_to_arnumber(item: str) -> str:
    item = item.strip()
    if item.isdigit():
        return item
    n = extract_arnumber(item)
    if n:
        return n
    if item.lower().startswith("10."):
        url = f"https://api.crossref.org/works/{item}"
        req = urllib.request.Request(url, headers={"User-Agent": "uestc-paper-download/1.0"})
        with urllib.request.urlopen(req, timeout=20) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        blob = json.dumps(data, ensure_ascii=False)
        n = extract_arnumber(blob)
        if n:
            return n
        raise SystemExit(f"Could not resolve DOI to IEEE arnumber: {item}")
    raise SystemExit(f"Unrecognized paper id (use arnumber or IEEE DOI): {item}")


def is_login_page(url: str) -> bool:
    u = url.lower()
    return any(
        token in u
        for token in (
            "authserver",
            "reauth",
            "cas_login",
            "/login?",
            "/login#",
        )
    ) or u.rstrip("/").endswith("/login")


def session_ready(context, page) -> bool:
    url = page.url or ""
    if is_login_page(url):
        return False
    cookies = context.cookies()
    names = {c.get("name", "") for c in cookies}
    has_ticket = any("vpn_ticket" in n or n.startswith("wengine") for n in names)
    title = ""
    try:
        title = page.title() or ""
    except Exception:
        pass
    on_portal = "webvpn.uestc.edu.cn" in url and "authserver" not in url
    titled_ok = ("资源" in title) or ("校园VPN" in title)
    return bool(on_portal and (has_ticket or titled_ok))


def wait_for_login(context, page, timeout_s: int) -> None:
    print("WAIT_LOGIN: 请在弹出的窗口中完成 WebVPN 登录（含验证码/二次认证），不要关闭窗口", flush=True)
    deadline = time.time() + timeout_s
    last = ""
    while time.time() < deadline:
        url = page.url or ""
        if url != last:
            print(f"NAV {url}", flush=True)
            last = url
        if session_ready(context, page):
            print("LOGIN_OK", flush=True)
            return
        page.wait_for_timeout(1000)
    raise SystemExit("LOGIN_TIMEOUT: 等待登录超时，请重试")


def save_pdf(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    print(f"SAVED {path} ({len(data)} bytes)", flush=True)


def fetch_bytes(context, url: str) -> tuple[bytes, str, str]:
    resp = context.request.get(
        url,
        timeout=60000,
        headers={
            "Accept": "application/pdf,application/octet-stream,text/html;q=0.9,*/*;q=0.8",
            "Referer": ieee_url("/Xplore/home.jsp"),
        },
    )
    body = resp.body()
    ctype = resp.headers.get("content-type", "")
    return body, ctype, str(resp.url)


def rewrite_ieee_to_vpn(url: str) -> str:
    if url.startswith("https://ieeexplore.ieee.org"):
        return ieee_url(url.split("ieeexplore.ieee.org", 1)[1])
    if url.startswith("/"):
        return ieee_url(url)
    return url


def download_one(context, page, arnumber: str, dest: Path) -> Path:
    # Campus IEEE must be entered via /Xplore/home.jsp. DOI suffix != document id.
    # Resolve the real arnumber from search, then fetch stampPDF (not /Xplore/stamp...).
    search_url = ieee_url(f"/search/searchresult.jsp?newsearch=true&queryText={arnumber}")
    print(f"SEARCH {search_url}", flush=True)
    page.goto(search_url, wait_until="domcontentloaded", timeout=90000)
    page.wait_for_timeout(2500)
    html = ""
    try:
        html = page.content()
    except Exception:
        html = ""
    found = re.search(r"/document/(\d{6,})", html)
    if found:
        arnumber = found.group(1)
        print(f"RESOLVED_ARNUMBER {arnumber}", flush=True)
    doc_url = ieee_url(f"/document/{arnumber}")
    pdf_candidates = [
        ieee_url(f"/stampPDF/getPDF.jsp?tp=&arnumber={arnumber}"),
        ieee_url(f"/stamp/stamp.jsp?tp=&arnumber={arnumber}"),
    ]

    print(f"OPEN_DOC {arnumber} {doc_url}", flush=True)
    page.goto(doc_url, wait_until="domcontentloaded", timeout=60000)
    page.wait_for_timeout(1500)

    html = ""
    try:
        html = page.content()
    except Exception:
        html = ""

    extra = re.findall(r"(?:/iel\d+/[^\s\"']+\.pdf|/stampPDF/getPDF\.jsp[^\"']+)", html)
    for rel in extra:
        pdf_candidates.append(rewrite_ieee_to_vpn(rel.replace("&amp;", "&")))

    tried: list[str] = []
    for url in pdf_candidates:
        if url in tried:
            continue
        tried.append(url)
        print(f"GET {url}", flush=True)
        try:
            body, ctype, final = fetch_bytes(context, url)
        except Exception as exc:
            print(f"FAIL {url} {exc}", flush=True)
            continue
        if looks_like_pdf(body, ctype):
            save_pdf(dest, body)
            return dest
        print(f"NOT_PDF type={ctype} final={final} bytes={len(body)}", flush=True)
        if body.lstrip()[:1] == b"<":
            text = body.decode("utf-8", "ignore")
            iframe = re.search(r'(?:src|href)=["\']([^"\']+\.pdf[^"\']*)["\']', text, re.I)
            if iframe:
                inner = rewrite_ieee_to_vpn(iframe.group(1).replace("&amp;", "&"))
                print(f"FOLLOW {inner}", flush=True)
                try:
                    body2, ctype2, _ = fetch_bytes(context, inner)
                    if looks_like_pdf(body2, ctype2):
                        save_pdf(dest, body2)
                        return dest
                except Exception as exc:
                    print(f"FAIL {inner} {exc}", flush=True)

    stamp = ieee_url(f"/stamp/stamp.jsp?tp=&arnumber={arnumber}")
    print(f"STAMP_NAV {stamp}", flush=True)
    try:
        with page.expect_download(timeout=15000) as handle:
            page.goto(stamp, wait_until="domcontentloaded", timeout=60000)
        download = handle.value
        download.save_as(str(dest))
        data = dest.read_bytes()
        if looks_like_pdf(data):
            print(f"SAVED {dest} ({len(data)} bytes)", flush=True)
            return dest
    except Exception:
        try:
            page.goto(stamp, wait_until="domcontentloaded", timeout=60000)
            page.wait_for_timeout(2000)
            frames_html = page.content()
            m = re.search(r'(?:src|href)=["\']([^"\']+\.pdf[^"\']*)["\']', frames_html, re.I)
            if m:
                inner = rewrite_ieee_to_vpn(m.group(1).replace("&amp;", "&"))
                body, ctype, _ = fetch_bytes(context, inner)
                if looks_like_pdf(body, ctype):
                    save_pdf(dest, body)
                    return dest
        except Exception as exc:
            print(f"STAMP_FAIL {exc}", flush=True)

    raise RuntimeError(f"Failed to download arnumber={arnumber} as PDF")


def parse_items(raw_items: list[str]) -> list[tuple[str, str | None]]:
    out = []
    for raw in raw_items:
        if ":" in raw and not raw.lower().startswith("10."):
            ident, name = raw.split(":", 1)
            out.append((ident, name))
        else:
            out.append((raw, None))
    return out


def main() -> int:
    parser = argparse.ArgumentParser(description="UESTC WebVPN IEEE silent downloader")
    parser.add_argument("--out", required=True, help="Output directory")
    parser.add_argument("--timeout", type=int, default=300, help="Login wait seconds")
    parser.add_argument(
        "items",
        nargs="+",
        help="IEEE arnumber, DOI, or id:filename.pdf",
    )
    args = parser.parse_args()

    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)

    jobs = []
    for ident, name in parse_items(args.items):
        arnumber = resolve_to_arnumber(ident)
        filename = name or f"ieee_{arnumber}.pdf"
        if not filename.lower().endswith(".pdf"):
            filename += ".pdf"
        jobs.append((arnumber, out_dir / filename))

    chrome = resolve_chrome()
    profile = Path(os.environ.get("PAPER_PROFILE") or DEFAULT_PROFILE)
    print(f"CHROME {chrome or '(playwright bundled)'}", flush=True)
    print(f"PROFILE {profile}", flush=True)

    from playwright.sync_api import sync_playwright

    profile.mkdir(parents=True, exist_ok=True)
    launch_kwargs = {
        "user_data_dir": str(profile),
        "headless": False,
        "accept_downloads": True,
        "viewport": {"width": 1280, "height": 860},
        "ignore_default_args": ["--enable-automation"],
        "args": [
            "--disable-blink-features=AutomationControlled",
            "--new-window",
        ],
    }
    if chrome is not None:
        launch_kwargs["executable_path"] = str(chrome)

    results = []
    with sync_playwright() as p:
        context = p.chromium.launch_persistent_context(**launch_kwargs)
        page = context.pages[0] if context.pages else context.new_page()
        page.goto(WEBVPN_HOME, wait_until="domcontentloaded", timeout=60000)
        wait_for_login(context, page, args.timeout)
        print(f"OPEN_HOME {ieee_url('/Xplore/home.jsp')}", flush=True)
        page.goto(ieee_url("/Xplore/home.jsp"), wait_until="domcontentloaded", timeout=90000)
        page.wait_for_timeout(2000)

        for arnumber, dest in jobs:
            try:
                download_one(context, page, arnumber, dest)
                results.append({"arnumber": arnumber, "path": str(dest), "ok": True})
            except Exception as exc:
                print(f"ERROR {arnumber}: {exc}", flush=True)
                results.append({"arnumber": arnumber, "path": str(dest), "ok": False, "error": str(exc)})

        context.close()

    print("SUMMARY " + json.dumps(results, ensure_ascii=False), flush=True)
    return 0 if all(r["ok"] for r in results) else 1


if __name__ == "__main__":
    sys.exit(main())
