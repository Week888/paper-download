#!/usr/bin/env python3
"""Download open-access PDFs via a Zotero-style resolver chain.

Legal OA only (Unpaywall, EuropePMC, Semantic Scholar, OpenAlex, Crossref,
arXiv, publisher landing-page HTML). Never Sci-Hub.

Examples:
  python download_oa.py --out ./out 10.3390/s21093049
  python download_oa.py --out ./out arxiv:1706.03762:Vaswani_2017.pdf
  python download_oa.py --out ./out url:https://arxiv.org/pdf/1706.03762
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import urllib.parse
import urllib.request
from html.parser import HTMLParser
from pathlib import Path
from typing import Iterable

EMAIL = "research@localhost"
API_UA = f"uestc-paper-download/1.0 (mailto:{EMAIL})"
HTML_UA = f"Mozilla/5.0 (compatible; uestc-paper-download/1.0; mailto:{EMAIL})"

DOI_RE = re.compile(
    r"10\.\d{4,9}/[-._;()/:A-Z0-9]+",
    re.IGNORECASE,
)


def looks_like_pdf(data: bytes) -> bool:
    return data.startswith(b"%PDF")


def normalize_doi(raw: str) -> str:
    text = raw.strip()
    text = re.sub(r"^https?://(dx\.)?doi\.org/", "", text, flags=re.I)
    text = re.sub(r"^doi:\s*", "", text, flags=re.I)
    match = DOI_RE.search(text)
    if not match:
        raise ValueError(f"No DOI in: {raw}")
    return match.group(0).rstrip(").,;")


def http_get(
    url: str,
    *,
    ua: str = API_UA,
    timeout: int = 45,
    accept: str = "*/*",
) -> tuple[bytes, str, str]:
    req = urllib.request.Request(
        url,
        headers={"User-Agent": ua, "Accept": accept},
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read(), resp.headers.get("Content-Type", ""), resp.geturl()


def http_json(url: str, timeout: int = 30) -> dict | list | None:
    try:
        data, _, _ = http_get(url, accept="application/json", timeout=timeout)
        return json.loads(data.decode("utf-8", errors="replace"))
    except Exception as exc:
        print(f"JSON_FAIL {url} {exc}", flush=True)
        return None


def unique(urls: Iterable[str | None]) -> list[str]:
    seen: set[str] = set()
    out: list[str] = []
    for url in urls:
        if not url or not isinstance(url, str):
            continue
        url = url.strip()
        if url.startswith("//"):
            url = "https:" + url
        if url.startswith("http://"):
            url = "https://" + url[7:]
        if not url.startswith("https://"):
            continue
        if url in seen:
            continue
        seen.add(url)
        out.append(url)
    return out


def crossref_work(doi: str) -> dict:
    payload = http_json(f"https://api.crossref.org/works/{urllib.parse.quote(doi)}")
    if isinstance(payload, dict):
        msg = payload.get("message")
        if isinstance(msg, dict):
            return msg
    return {}


def meta_from_crossref(work: dict) -> dict:
    title = ""
    titles = work.get("title") or []
    if titles:
        title = titles[0]
    author = ""
    authors = work.get("author") or []
    if authors:
        author = authors[0].get("family") or authors[0].get("name") or ""
    year = None
    for key in ("published-print", "published-online", "issued"):
        parts = ((work.get(key) or {}).get("date-parts") or [[]])[0]
        if parts:
            year = parts[0]
            break
    return {
        "title": title,
        "author": author,
        "year": year,
        "container": (work.get("container-title") or [""])[0],
        "publisher": work.get("publisher") or "",
        "type": work.get("type") or "",
        "url": work.get("URL") or "",
    }


def _xml_first(text: str, tag: str) -> str:
    m = re.search(rf"<{tag}[^>]*>([^<]+)</{tag}>", text)
    return m.group(1).strip() if m else ""


def meta_from_arxiv(doi: str) -> dict:
    m = re.search(r"10\.48550/arxiv\.(.+)$", doi, re.I)
    if not m:
        return {}
    ident = m.group(1)
    try:
        data, _, _ = http_get(
            f"https://export.arxiv.org/api/query?id_list={urllib.parse.quote(ident)}",
            timeout=20,
        )
    except Exception as exc:
        print(f"ARXIV_META_FAIL {exc}", flush=True)
        return {}
    xml = data.decode("utf-8", errors="ignore")
    titles = re.findall(r"<title[^>]*>([^<]+)</title>", xml)
    title = re.sub(r"\s+", " ", titles[1]).strip() if len(titles) >= 2 else ""
    name = _xml_first(xml, "name")
    author = name.split()[-1] if name else ""
    published = _xml_first(xml, "published")
    year = int(published[:4]) if published[:4].isdigit() else None
    return {
        "title": title,
        "author": author,
        "year": year,
        "container": "arXiv",
        "publisher": "arXiv",
        "type": "posted-content",
        "url": f"https://arxiv.org/abs/{ident}",
    }


def default_filename(doi: str, meta: dict) -> str:
    author = re.sub(r"[^A-Za-z0-9]+", "", meta.get("author") or "") or "Unknown"
    year = str(meta.get("year") or "0000")
    title = meta.get("title") or doi
    words = re.findall(r"[A-Za-z0-9]+", title)
    short = "-".join(words[:6]) or "paper"
    return f"{author}_{year}_{short}.pdf"


class _PDFLinkParser(HTMLParser):
    def __init__(self, base: str) -> None:
        super().__init__()
        self.base = base
        self.pdfs: list[str] = []

    def _abs(self, href: str) -> str:
        return urllib.parse.urljoin(self.base, href)

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        a = {k.lower(): (v or "") for k, v in attrs}
        tag = tag.lower()
        if tag == "meta":
            name = (a.get("name") or a.get("property") or "").lower()
            content = a.get("content") or ""
            if name in {"citation_pdf_url", "og:pdf"} and content:
                self.pdfs.append(self._abs(content))
        elif tag == "link":
            rel = (a.get("rel") or "").lower()
            typ = (a.get("type") or "").lower()
            href = a.get("href") or ""
            if href and ("pdf" in typ or "pdf" in rel):
                self.pdfs.append(self._abs(href))
        elif tag in {"embed", "iframe", "object"}:
            src = a.get("src") or a.get("data") or ""
            ident = (a.get("id") or "").lower()
            typ = (a.get("type") or "").lower()
            if src and (ident == "pdf" or "pdf" in typ or src.lower().endswith(".pdf")):
                self.pdfs.append(self._abs(src))
        elif tag == "a":
            href = a.get("href") or ""
            title = (a.get("title") or "").lower()
            if href and (
                href.lower().endswith(".pdf")
                or "pdf" in href.lower()
                or "pdf" in title
            ):
                self.pdfs.append(self._abs(href))


def extract_pdfs_from_html(html: bytes, base: str) -> list[str]:
    parser = _PDFLinkParser(base)
    try:
        parser.feed(html.decode("utf-8", errors="ignore"))
    except Exception:
        return []
    return unique(parser.pdfs)


def resolver_arxiv(doi: str) -> list[str]:
    m = re.search(r"10\.48550/arxiv\.(.+)$", doi, re.I)
    if not m:
        return []
    ident = m.group(1)
    return [f"https://arxiv.org/pdf/{ident}", f"https://arxiv.org/pdf/{ident}.pdf"]


def resolver_unpaywall(doi: str) -> tuple[list[str], list[str]]:
    payload = http_json(
        f"https://api.unpaywall.org/v2/{urllib.parse.quote(doi)}?email={EMAIL}"
    )
    pdfs: list[str] = []
    landings: list[str] = []
    if not isinstance(payload, dict):
        return pdfs, landings
    locs = []
    if payload.get("best_oa_location"):
        locs.append(payload["best_oa_location"])
    locs.extend(payload.get("oa_locations") or [])
    for loc in locs:
        if not isinstance(loc, dict):
            continue
        if loc.get("url_for_pdf"):
            pdfs.append(loc["url_for_pdf"])
        if loc.get("url"):
            landings.append(loc["url"])
    return unique(pdfs), unique(landings)


def resolver_europepmc(doi: str) -> list[str]:
    q = urllib.parse.quote(f"DOI:{doi}")
    payload = http_json(
        "https://www.ebi.ac.uk/europepmc/webservices/rest/search"
        f"?query={q}&format=json&resultType=core"
    )
    urls: list[str] = []
    if not isinstance(payload, dict):
        return urls
    for rec in (payload.get("resultList") or {}).get("result") or []:
        pmcid = rec.get("pmcid")
        if pmcid:
            urls.append(f"https://europepmc.org/articles/{pmcid}?pdf=render")
            urls.append(f"https://www.ncbi.nlm.nih.gov/pmc/articles/{pmcid}/pdf/")
        for item in (rec.get("fullTextUrlList") or {}).get("fullTextUrl") or []:
            if str(item.get("documentStyle", "")).lower() == "pdf":
                urls.append(item.get("url"))
    return unique(urls)


def resolver_semanticscholar(doi: str) -> list[str]:
    payload = http_json(
        "https://api.semanticscholar.org/graph/v1/paper/"
        f"DOI:{urllib.parse.quote(doi)}?fields=openAccessPdf,title,year"
    )
    if not isinstance(payload, dict):
        return []
    oa = payload.get("openAccessPdf") or {}
    return unique([oa.get("url")] if isinstance(oa, dict) else [])


def resolver_openalex(doi: str) -> list[str]:
    payload = http_json(
        "https://api.openalex.org/works/https://doi.org/"
        f"{urllib.parse.quote(doi)}?mailto={EMAIL}"
    )
    if not isinstance(payload, dict):
        return []
    urls: list[str] = []
    for key in ("best_oa_location", "primary_location"):
        loc = payload.get(key) or {}
        if isinstance(loc, dict):
            urls.append(loc.get("pdf_url"))
    for loc in payload.get("locations") or []:
        if isinstance(loc, dict):
            urls.append(loc.get("pdf_url"))
    return unique(urls)


def resolver_crossref_links(work: dict) -> list[str]:
    urls: list[str] = []
    for link in work.get("link") or []:
        if not isinstance(link, dict):
            continue
        href = link.get("URL")
        ctype = (link.get("content-type") or "").lower()
        if href and ("pdf" in ctype or (href or "").lower().endswith(".pdf")):
            urls.append(href)
    return unique(urls)


def resolver_publisher(doi: str) -> list[str]:
    lower = doi.lower()
    suffix = doi.split("/", 1)[1] if "/" in doi else doi
    urls: list[str] = []
    if lower.startswith("10.3390/"):
        urls.append(f"https://www.mdpi.com/{suffix}/pdf")
    elif lower.startswith("10.3389/"):
        urls.append(f"https://www.frontiersin.org/articles/{doi}/pdf")
    elif lower.startswith("10.1371/"):
        urls.append(f"https://journals.plos.org/plosone/article/file?id={doi}&type=printable")
    elif lower.startswith("10.1038/"):
        urls.append(f"https://www.nature.com/articles/{suffix}.pdf")
    elif lower.startswith("10.1145/"):
        urls.append(f"https://dl.acm.org/doi/pdf/{doi}")
    return unique(urls)


def harvest_landing_pages(landings: list[str], limit: int = 4) -> list[str]:
    found: list[str] = []
    for url in landings[:limit]:
        print(f"HTML {url}", flush=True)
        try:
            data, ctype, final = http_get(url, ua=HTML_UA, timeout=30)
        except Exception as exc:
            print(f"HTML_FAIL {url} {exc}", flush=True)
            continue
        if looks_like_pdf(data):
            found.append(url)
            continue
        if "html" not in (ctype or "").lower() and not data.lstrip()[:1] == b"<":
            continue
        found.extend(extract_pdfs_from_html(data, final))
    return unique(found)


def try_urls(dest: Path, urls: list[str], source_hint: str) -> tuple[bool, str | None]:
    for url in unique(urls):
        print(f"GET [{source_hint}] {url}", flush=True)
        try:
            data, ctype, _final = http_get(url, ua=API_UA, timeout=60)
        except Exception as exc:
            print(f"FAIL {url} {exc}", flush=True)
            continue
        if looks_like_pdf(data):
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(data)
            print(f"SAVED {dest} ({len(data)} bytes) via {source_hint}", flush=True)
            return True, source_hint
        print(f"NOT_PDF bytes={len(data)} ctype={ctype}", flush=True)
    return False, None


def download_one(doi: str, out_dir: Path, filename: str | None) -> dict:
    doi = normalize_doi(doi)
    print(f"DOI {doi}", flush=True)
    work = crossref_work(doi)
    meta = meta_from_crossref(work)
    if not meta.get("title"):
        extra = meta_from_arxiv(doi)
        for key, value in extra.items():
            if value and not meta.get(key):
                meta[key] = value
    dest = out_dir / (filename or default_filename(doi, meta))
    if not dest.name.lower().endswith(".pdf"):
        dest = dest.with_suffix(dest.suffix + ".pdf")

    result = {
        "doi": doi,
        "ok": False,
        "path": str(dest),
        "title": meta.get("title") or "",
        "author": meta.get("author") or "",
        "year": meta.get("year"),
        "publisher": meta.get("publisher") or "",
        "prefix": doi.split("/")[0],
        "source": None,
        "reason": None,
    }

    def succeed(source: str) -> dict:
        result["ok"] = True
        result["source"] = source
        result["bytes"] = dest.stat().st_size
        return result

    ok, used = try_urls(dest, resolver_arxiv(doi), "arxiv")
    if ok:
        return succeed(used or "arxiv")

    up_pdfs, up_landings = resolver_unpaywall(doi)
    ok, used = try_urls(dest, up_pdfs, "unpaywall")
    if ok:
        return succeed(used or "unpaywall")

    for source, urls in (
        ("europepmc", resolver_europepmc(doi)),
        ("semanticscholar", resolver_semanticscholar(doi)),
        ("openalex", resolver_openalex(doi)),
        ("crossref", resolver_crossref_links(work)),
        ("publisher", resolver_publisher(doi)),
    ):
        ok, used = try_urls(dest, urls, source)
        if ok:
            return succeed(used or source)

    html_pdfs = harvest_landing_pages(
        unique(
            up_landings
            + ([meta.get("url")] if meta.get("url") else [])
            + [f"https://doi.org/{doi}"]
        )
    )
    ok, used = try_urls(dest, html_pdfs, "html")
    if ok:
        return succeed(used or "html")

    result["reason"] = "paywalled_or_not_found"
    print(f"ERROR {doi}: no legal OA PDF found", flush=True)
    return result


def parse_item(raw: str) -> tuple[str, str, str | None]:
    """Return (kind, ident, filename). kind in {doi, arxiv, url}."""
    text = raw.strip()
    filename = None
    if ":" in text:
        left, right = text.rsplit(":", 1)
        if (
            right.lower().endswith(".pdf")
            and not right.lower().startswith("http")
            and "/" not in right
            and "\\" not in right
        ):
            text, filename = left, right

    lower = text.lower()
    if lower.startswith("url:"):
        return "url", text.split(":", 1)[1], filename
    if lower.startswith("arxiv:"):
        return "arxiv", text.split(":", 1)[1], filename
    if lower.startswith("doi:"):
        return "doi", text.split(":", 1)[1], filename
    if lower.startswith("http://") or lower.startswith("https://"):
        if "arxiv.org/" in lower:
            ident = re.sub(
                r"^https?://(www\.)?arxiv\.org/(abs|pdf)/",
                "",
                text,
                flags=re.I,
            )
            ident = ident.removesuffix(".pdf")
            return "arxiv", ident, filename
        return "doi" if "doi.org/" in lower else "url", text, filename
    if DOI_RE.search(text):
        return "doi", text, filename
    if re.match(r"^\d{4}\.\d{4,5}(v\d+)?$", text, re.I):
        return "arxiv", text, filename
    raise ValueError(f"Unrecognized item: {raw}")


def download_url(url: str, out_dir: Path, filename: str | None) -> dict:
    slug = re.sub(r"[^A-Za-z0-9._-]+", "_", url).strip("_")
    dest = out_dir / (filename or f"url_{slug[:80]}.pdf")
    if not dest.name.lower().endswith(".pdf"):
        dest = dest.with_suffix(dest.suffix + ".pdf")
    result = {"doi": url, "ok": False, "path": str(dest), "source": None, "reason": None}
    ok, used = try_urls(dest, [url], "url")
    if ok:
        result["ok"] = True
        result["source"] = used or "url"
        result["bytes"] = dest.stat().st_size
    else:
        result["reason"] = "not_pdf"
    return result


def download_item(raw: str, out_dir: Path, filename: str | None = None) -> dict:
    kind, ident, parsed_name = parse_item(raw)
    name = filename or parsed_name
    if kind == "url":
        return download_url(ident, out_dir, name)
    if kind == "arxiv":
        ident = ident.replace("arxiv:", "").removesuffix(".pdf")
        return download_one(f"10.48550/arXiv.{ident}", out_dir, name)
    return download_one(ident, out_dir, name)


def main() -> int:
    parser = argparse.ArgumentParser(description="Open-access paper downloader")
    parser.add_argument("--out", required=True, help="Output directory")
    parser.add_argument(
        "--name",
        help="Output filename for a single item (ignored when multiple items)",
    )
    parser.add_argument(
        "items",
        nargs="+",
        help="DOI | doi:DOI | arxiv:ID | URL | any of those :Name.pdf",
    )
    args = parser.parse_args()

    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    results = []
    name = args.name if len(args.items) == 1 else None
    for raw in args.items:
        try:
            results.append(download_item(raw, out_dir, name))
        except Exception as exc:
            print(f"ERROR {raw}: {exc}", flush=True)
            results.append({"doi": raw, "ok": False, "reason": str(exc)})

    print("SUMMARY " + json.dumps(results, ensure_ascii=False), flush=True)
    return 0 if all(r.get("ok") for r in results) else 1


if __name__ == "__main__":
    sys.exit(main())
