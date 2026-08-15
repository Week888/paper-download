#!/usr/bin/env python3
"""Download campus-subscribed PDFs via UESTC WebVPN library tiles.

Covers IEEE, Elsevier/ScienceDirect, Springer, Nature, Wiley, ACM.
IEEE-only leftover: uestc_webvpn_ieee.py

Examples:
  python uestc_webvpn_download.py --out ./out 10.1109/TMC.2023.3319544:SwarmAuth.pdf
  python uestc_webvpn_download.py --out ./out 10.1016/j.comnet.2024.110602:DTPBFT.pdf
  python uestc_webvpn_download.py --out ./out 10.1007/s11704-024-3467-8:ShardingSAR.pdf
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
from pathlib import Path
from urllib.parse import quote

WEBVPN = "https://webvpn.uestc.edu.cn/"
DEFAULT_PROFILE = Path.home() / ".uestc-webvpn-chrome"

# Recorded landing pages after clicking 图书馆常用外文数据库 tiles.
HOMES = {
    "ieee": "https://webvpn.uestc.edu.cn/https/77726476706e69737468656265737421f9f244993f20645f6c0dc7a59d50267b1ab4a9/Xplore/home.jsp",
    "elsevier": "https://webvpn.uestc.edu.cn/https/77726476706e69737468656265737421e7e056d234336155700b8ca891472636a6d29e640e/",
    "nature": "https://webvpn.uestc.edu.cn/https/77726476706e69737468656265737421e7e056d229317c456c0dc7af9758/",
    "springer": "https://webvpn.uestc.edu.cn/https/77726476706e69737468656265737421fcfe4f976923784277068ea98a1b203a54/",
    "wiley": "https://webvpn.uestc.edu.cn/https/77726476706e69737468656265737421fff94d95293564597c1a88be811b343cb55cc5e3193677/",
    "acm": "https://webvpn.uestc.edu.cn/https/77726476706e69737468656265737421f4fb0f9d243d265f6c0f/",
}

TILES = {
    "ieee": ("IEL", "IEEE/IET", "ieeexplore"),
    "elsevier": ("Elsevier", "ScienceDirect"),
    "nature": ("Nature",),
    "springer": ("Springer电子书刊", "Springer"),
    "wiley": ("Wiley Online Library",),
    "acm": ("ACM",),
}

PREFIX_PUB = (
    ("10.1109", "ieee"),
    ("10.1016", "elsevier"),
    ("10.1007", "springer"),
    ("10.1038", "nature"),
    ("10.1002", "wiley"),
    ("10.1145", "acm"),
)


def vpn_base(url: str) -> str:
    m = re.match(r"(https://webvpn\.uestc\.edu\.cn/https/[^/]+)", url or "")
    return m.group(1) if m else url.rstrip("/")


def stay_vpn(url: str, page_url: str) -> str:
    if not url:
        return url
    base = vpn_base(page_url)
    hosts = (
        "https://www.sciencedirect.com",
        "http://www.sciencedirect.com",
        "https://ieeexplore.ieee.org",
        "https://link.springer.com",
        "https://www.nature.com",
        "https://onlinelibrary.wiley.com",
        "https://dl.acm.org",
    )
    for host in hosts:
        if url.startswith(host):
            return base + url[len(host) :]
    if url.startswith("/https/"):
        return "https://webvpn.uestc.edu.cn" + url
    if url.startswith("/") and not url.startswith("//"):
        return base + url
    return url


def looks_pdf(data: bytes) -> bool:
    return data.startswith(b"%PDF")


def is_bad_page(title: str, url: str) -> bool:
    blob = f"{title}\n{url}".lower()
    return any(
        k in blob
        for k in (
            "404",
            "page not found",
            "pagenotfound",
            "denied=",
            "访问出错",
            "wengine-vpn/failed",
        )
    )


def publisher_of(doi: str) -> str:
    low = doi.lower()
    for prefix, pub in PREFIX_PUB:
        if low.startswith(prefix):
            return pub
    return "unknown"


def parse_item(raw: str) -> tuple[str, str | None]:
    raw = raw.strip()
    if raw.lower().startswith("doi:"):
        raw = raw[4:]
    if raw.lower().startswith("https://doi.org/"):
        raw = raw[16:]
    if raw.startswith("10.") and ":" in raw[3:]:
        doi, name = raw.split(":", 1)
        return doi, name
    return raw, None


def default_name(doi: str) -> str:
    return re.sub(r"[^A-Za-z0-9._-]+", "_", doi).strip("_") + ".pdf"


def resolve_chrome() -> tuple[Path | None, list]:
    scripts = Path(__file__).resolve().parent
    if str(scripts) not in sys.path:
        sys.path.insert(0, str(scripts))
    from browsers import fallbacks_after, log_scan, pick_chromium

    found = log_scan()
    picked = pick_chromium(found)
    return picked, fallbacks_after(picked, found)


def dump(page, tag: str) -> None:
    try:
        print(f"{tag} title={page.title()} url={page.url}", flush=True)
    except Exception as exc:
        print(f"{tag} {exc}", flush=True)


def wait_login(context, page, timeout_s: int) -> None:
    print("WAIT_LOGIN: 请在弹出窗口完成 WebVPN 登录，不要关窗口", flush=True)
    deadline = time.time() + timeout_s
    last = ""
    while time.time() < deadline:
        url = page.url or ""
        if url != last:
            print(f"NAV {url}", flush=True)
            last = url
        title = ""
        try:
            title = page.title() or ""
        except Exception:
            pass
        if "authserver" in url.lower() or "统一身份" in title:
            page.wait_for_timeout(800)
            continue
        cookies = {c.get("name", "") for c in context.cookies()}
        has_ticket = any("vpn_ticket" in n or n.startswith("wengine") for n in cookies)
        if "webvpn.uestc.edu.cn" in url and ("资源" in title or "校园VPN" in title or has_ticket):
            print("LOGIN_OK", flush=True)
            return
        page.wait_for_timeout(800)
    raise SystemExit("LOGIN_TIMEOUT")


def assert_ok(page, where: str) -> None:
    title = ""
    try:
        title = page.title() or ""
    except Exception:
        pass
    if is_bad_page(title, page.url or ""):
        raise RuntimeError(f"404/denied at {where}: {title} {page.url}")


def click_tile(page, pub: str) -> bool:
    needles = TILES[pub]
    try:
        page.locator("div.anchor__item", has_text="图书馆常用外文数据库").first.click(timeout=4000)
        page.wait_for_timeout(400)
    except Exception:
        pass
    locs = page.locator("a.block-group__item")
    try:
        n = min(locs.count(), 120)
    except Exception:
        return False
    for i in range(n):
        el = locs.nth(i)
        try:
            text = (el.inner_text(timeout=400) or "").replace("\n", " ")
        except Exception:
            continue
        if any(n in text for n in needles):
            print(f"CLICK_TILE {text!r}", flush=True)
            try:
                with page.context.expect_page(timeout=7000) as newp:
                    el.click(timeout=5000)
                nxt = newp.value
                nxt.wait_for_load_state("domcontentloaded", timeout=45000)
                nxt.wait_for_timeout(1500)
                dump(nxt, "TILE_TAB")
                return True
            except Exception:
                el.click(timeout=5000)
                page.wait_for_timeout(2000)
                dump(page, "TILE_SAME")
                return True
    return False


def publisher_page(context, pub: str):
    home = HOMES[pub]
    token = vpn_base(home)
    for p in context.pages:
        if token in (p.url or "") or HOMES[pub].split("/https/")[-1].split("/")[0] in (p.url or ""):
            if "webvpn.uestc.edu.cn/" != (p.url or "").rstrip("/"):
                return p
    return context.pages[-1]


def enter_db(page, pub: str):
    """Prefer clicking the portal tile; fall back to recorded homepage."""
    if "webvpn.uestc.edu.cn" in (page.url or "") and "资源" in (page.title() or ""):
        if click_tile(page, pub):
            dest = publisher_page(page.context, pub)
            dest.wait_for_timeout(1000)
            assert_ok(dest, f"{pub} tile")
            return dest
    dest = page
    print(f"OPEN_HOME {HOMES[pub]}", flush=True)
    dest.goto(HOMES[pub], wait_until="domcontentloaded", timeout=90000)
    dest.wait_for_timeout(2000)
    dump(dest, f"HOME_{pub}")
    assert_ok(dest, f"{pub} home")
    return dest


def sniff_pdfs(page, bucket: list[bytes]) -> None:
    def on_resp(resp):
        try:
            ct = (resp.headers.get("content-type") or "").lower()
            if "application/pdf" in ct:
                body = resp.body()
                if looks_pdf(body) and len(body) > 80000:
                    print(f"PDFRESP {len(body)}", flush=True)
                    bucket.append(body)
        except Exception:
            pass

    page.on("response", on_resp)


def save_bucket(bucket: list[bytes], dest: Path) -> bool:
    if not bucket:
        return False
    data = max(bucket, key=len)
    dest.write_bytes(data)
    print(f"SAVED {dest} ({len(data)} bytes)", flush=True)
    return True


def click_download(page, dest: Path, selectors: list[str], skip: tuple[str, ...] = ()) -> bool:
    from playwright.sync_api import TimeoutError as PwTimeout

    for sel in selectors:
        loc = page.locator(sel)
        try:
            n = loc.count()
        except Exception:
            continue
        for i in range(min(n, 8)):
            el = loc.nth(i)
            href = ""
            try:
                href = el.get_attribute("href") or ""
            except Exception:
                pass
            if any(s in href.lower() for s in skip):
                continue
            print(f"CLICK_PDF {sel}[{i}] {href[:120]}", flush=True)
            try:
                with page.expect_download(timeout=18000) as handle:
                    el.click(timeout=6000)
                dl = handle.value
                dl.save_as(str(dest))
                data = dest.read_bytes()
                if looks_pdf(data) and len(data) > 80000:
                    print(f"SAVED {dest} ({len(data)} bytes)", flush=True)
                    return True
            except PwTimeout:
                print("  no download event", flush=True)
            except Exception as exc:
                print(f"  click fail {exc}", flush=True)
    return dest.exists() and dest.stat().st_size > 80000 and dest.read_bytes()[:4] == b"%PDF"


def download_ieee(page, doi: str, dest: Path) -> bool:
    base = vpn_base(page.url or HOMES["ieee"])
    search = f"{base}/search/searchresult.jsp?newsearch=true&queryText={quote(doi)}"
    print(f"IEEE_SEARCH {search}", flush=True)
    page.goto(search, wait_until="domcontentloaded", timeout=90000)
    page.wait_for_timeout(3000)
    dump(page, "IEEE_SEARCH")
    assert_ok(page, "ieee search")
    loc = page.locator('a[href*="/document/"]').first
    if loc.count() == 0:
        raise RuntimeError("IEEE search had no document link")
    loc.click(timeout=8000)
    page.wait_for_timeout(2500)
    dump(page, "IEEE_DOC")
    assert_ok(page, "ieee document")
    m = re.search(r"/document/(\d+)", page.url or "")
    if not m:
        raise RuntimeError("IEEE document id missing")
    arn = m.group(1)
    pdf = f"{base}/stampPDF/getPDF.jsp?tp=&arnumber={arn}"
    print(f"IEEE_PDF {pdf}", flush=True)
    resp = page.context.request.get(pdf, timeout=90000, headers={"Referer": page.url or HOMES["ieee"]})
    body = resp.body()
    print(f"  status={resp.status} type={resp.headers.get('content-type')} bytes={len(body)}", flush=True)
    if looks_pdf(body) and len(body) > 80000:
        dest.write_bytes(body)
        print(f"SAVED {dest} ({len(body)} bytes)", flush=True)
        return True
    raise RuntimeError("IEEE stampPDF was not a PDF")


def download_elsevier(page, doi: str, dest: Path) -> bool:
    base = vpn_base(page.url or HOMES["elsevier"])
    search = f"{base}/search?qs={quote(doi)}"
    print(f"SD_SEARCH {search}", flush=True)
    page.goto(search, wait_until="domcontentloaded", timeout=90000)
    page.wait_for_timeout(3500)
    dump(page, "SD_SEARCH")
    assert_ok(page, "elsevier search")
    for sel in (
        "a.result-list-title-link",
        'a[href*="/science/article/pii/"]',
        'h2 a',
    ):
        loc = page.locator(sel).first
        try:
            if loc.count():
                loc.click(timeout=8000)
                page.wait_for_timeout(4000)
                break
        except Exception as exc:
            print(f"SD_RESULT_FAIL {exc}", flush=True)
    dump(page, "SD_ART")
    assert_ok(page, "elsevier article")
    bucket: list[bytes] = []
    sniff_pdfs(page, bucket)
    hrefs = page.evaluate(
        """() => Array.from(document.querySelectorAll('a[href*="pdfft"]'))
            .map(a => a.getAttribute('href') || a.href)"""
    )
    print(f"SD_HREFS {hrefs}", flush=True)
    for raw in hrefs or []:
        if any(x in (raw or "") for x in ("S1383762123", "S2452414")) and doi.split("/")[-1] not in raw:
            continue
        url = stay_vpn(raw, page.url or base)
        if "/pdfft" not in url:
            continue
        print(f"SD_PDF {url}", flush=True)
        page.goto(url, wait_until="domcontentloaded", timeout=90000)
        page.wait_for_timeout(6000)
        dump(page, "SD_PDFVIEW")
        if save_bucket(bucket, dest):
            return True
    if click_download(page, dest, ['a[href*="pdfft"]', 'a:has-text("View PDF")', 'a[aria-label*="PDF" i]']):
        return True
    if save_bucket(bucket, dest):
        return True
    raise RuntimeError("Elsevier PDF not captured")


def download_springer(page, doi: str, dest: Path) -> bool:
    base = vpn_base(page.url or HOMES["springer"])
    url = f"{base}/article/{doi}"
    print(f"SP_OPEN {url}", flush=True)
    page.goto(url, wait_until="domcontentloaded", timeout=90000)
    page.wait_for_timeout(3000)
    dump(page, "SP_ART")
    assert_ok(page, "springer article")
    if click_download(
        page,
        dest,
        [
            'a[data-track-action="download pdf"]',
            'a.c-pdf-download__link',
            'a[href*="/content/pdf/"]',
        ],
        skip=("moesm", "esm/", "mediaobjects"),
    ):
        return True
    raise RuntimeError("Springer PDF button failed")


def download_generic(page, pub: str, doi: str, dest: Path) -> bool:
    base = vpn_base(page.url or HOMES[pub])
    searches = {
        "nature": f"{base}/search?q={quote(doi)}",
        "wiley": f"{base}/action/doSearch?AllField={quote(doi)}",
        "acm": f"{base}/action/doSearch?AllField={quote(doi)}",
    }
    url = searches.get(pub, f"{base}/search?query={quote(doi)}")
    print(f"GEN_SEARCH {url}", flush=True)
    page.goto(url, wait_until="domcontentloaded", timeout=90000)
    page.wait_for_timeout(3500)
    dump(page, "GEN_SEARCH")
    if is_bad_page(page.title() or "", page.url or ""):
        page.goto(HOMES[pub], wait_until="domcontentloaded", timeout=90000)
        page.wait_for_timeout(1500)
    for sel in (
        f'a[href*="{doi}"]',
        "h3 a",
        "h2 a",
        "a.item__title",
        "span.hlFld-Title a",
    ):
        loc = page.locator(sel).first
        try:
            if loc.count():
                loc.click(timeout=8000)
                page.wait_for_timeout(3000)
                break
        except Exception:
            continue
    dump(page, "GEN_ART")
    assert_ok(page, f"{pub} article")
    bucket: list[bytes] = []
    sniff_pdfs(page, bucket)
    if click_download(
        page,
        dest,
        [
            'a[href*=".pdf"]',
            'a:has-text("PDF")',
            'a:has-text("Download PDF")',
            'button:has-text("PDF")',
        ],
        skip=("moesm", "supplement"),
    ):
        return True
    if save_bucket(bucket, dest):
        return True
    raise RuntimeError(f"{pub} PDF not captured")


def download_one(page, doi: str, dest: Path) -> bool:
    pub = publisher_of(doi)
    print(f"PUB {pub} doi={doi}", flush=True)
    if pub == "unknown":
        raise RuntimeError(f"no library tile mapped for {doi}")
    # return to portal for tile click when possible
    try:
        if "资源" not in (page.title() or ""):
            page.goto(WEBVPN, wait_until="domcontentloaded", timeout=60000)
            page.wait_for_timeout(800)
    except Exception:
        pass
    page = enter_db(page, pub)
    if pub == "ieee":
        return download_ieee(page, doi, dest)
    if pub == "elsevier":
        return download_elsevier(page, doi, dest)
    if pub == "springer":
        return download_springer(page, doi, dest)
    return download_generic(page, pub, doi, dest)


def launch_browser():
    from playwright.sync_api import sync_playwright

    chrome, fallbacks = resolve_chrome()
    profile = Path(os.environ.get("PAPER_PROFILE") or DEFAULT_PROFILE)
    profile.mkdir(parents=True, exist_ok=True)
    print(f"PROFILE {profile}", flush=True)
    p = sync_playwright().start()
    kwargs = {
        "user_data_dir": str(profile),
        "headless": False,
        "accept_downloads": True,
        "viewport": {"width": 1400, "height": 900},
        "ignore_default_args": ["--enable-automation"],
        "args": ["--disable-blink-features=AutomationControlled", "--new-window"],
    }
    tried: list[str] = []
    last_exc: Exception | None = None
    for exe in [chrome, *fallbacks]:
        launch_kw = dict(kwargs)
        label = str(exe) if exe is not None else "(playwright bundled)"
        if exe is not None:
            launch_kw["executable_path"] = str(exe)
        print(f"BROWSER_TRY {label}", flush=True)
        try:
            context = p.chromium.launch_persistent_context(**launch_kw)
            page = context.pages[0] if context.pages else context.new_page()
            print(f"BROWSER_OK {label}", flush=True)
            return p, context, page
        except Exception as exc:
            last_exc = exc
            tried.append(f"{label}: {exc}")
            print(f"BROWSER_FAIL {label} {exc}", flush=True)
    p.stop()
    detail = "; ".join(tried) or "no chromium-family browser found"
    raise SystemExit(
        "No usable Chromium/Chrome/Edge. "
        "Install one, or run: uv run --with playwright python -m playwright install chromium. "
        f"Tried: {detail}"
        + (f" last={last_exc}" if last_exc else "")
    )


def main() -> int:
    parser = argparse.ArgumentParser(description="UESTC WebVPN multi-publisher downloader")
    parser.add_argument("--out", required=True)
    parser.add_argument("--timeout", type=int, default=300)
    parser.add_argument("items", nargs="+", help="DOI or DOI:filename.pdf")
    args = parser.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    jobs = []
    for raw in args.items:
        doi, name = parse_item(raw)
        dest = out / (name or default_name(doi))
        if not dest.name.lower().endswith(".pdf"):
            dest = dest.with_suffix(dest.suffix + ".pdf")
        jobs.append((doi, dest))

    pw, context, page = launch_browser()
    results = []
    try:
        page.goto(WEBVPN, wait_until="domcontentloaded", timeout=90000)
        wait_login(context, page, args.timeout)
        for doi, dest in jobs:
            print("=" * 72, flush=True)
            try:
                ok = download_one(page, doi, dest)
                results.append({"doi": doi, "path": str(dest), "ok": ok})
                print(("OK" if ok else "FAIL"), dest.name, flush=True)
            except Exception as exc:
                print(f"ERROR {doi}: {exc}", flush=True)
                results.append({"doi": doi, "path": str(dest), "ok": False, "error": str(exc)})
            # go back to portal for the next tile
            try:
                page.bring_to_front()
                page.goto(WEBVPN, wait_until="domcontentloaded", timeout=60000)
                page.wait_for_timeout(800)
            except Exception:
                pass
    finally:
        context.close()
        pw.stop()

    print("SUMMARY " + json.dumps(results, ensure_ascii=False), flush=True)
    return 0 if all(r.get("ok") for r in results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
