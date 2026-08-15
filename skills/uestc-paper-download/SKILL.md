---
name: uestc-paper-download
description: >
  Download academic papers for UESTC users. OA first (DOI / arXiv / URL
  via Unpaywall, EuropePMC, Semantic Scholar, OpenAlex, Crossref,
  publisher HTML), then campus WebVPN tiles (IEEE, Elsevier, Springer,
  Nature, Wiley, ACM). Use when the user gives a DOI, asks to 下载论文,
  下论文, 下这篇, IEEE PDF, WebVPN, ScienceDirect, Springer, scipdf,
  成电/电子科大 代理下论文, or /uestc-paper-download.
---

# UESTC paper download

Find helpers in this order:

1. `scripts/` next to this `SKILL.md`
2. `../../scripts/` only if this file is still a desktop-repo symlink leftover

Full portal map: `references/webvpn-library-dbs.md`.

The user **only** logs into WebVPN. Do not ask for the campus password.
Never use Sci-Hub.

## Workflow

1. Extract every DOI (`10.xxxx/...`, `doi:…`, `https://doi.org/…`), arXiv id, or PDF URL.
2. Always try OA first: `scripts/download_oa.py`. Parse the last `SUMMARY [...]` line.
3. If SUMMARY says `paywalled_or_not_found`: run `scripts/uestc_webvpn_download.py` (IEEE, Elsevier, Springer, Nature, Wiley, ACM). It opens WebVPN, waits for login, clicks the matching **图书馆常用外文数据库** tile, then searches in-library.
4. After **every** navigation, check 404 (see below). If the script reports `404/denied`, do not retry the same bad path.
5. Report paths, sizes, and any failures. Fall back to manual tile-click only if the helper cannot map the DOI.

Default output: the user’s Desktop date folder (`~/Desktop/YYYY-MM-DD` or `~/桌面/YYYY-MM-DD`) unless they set another folder.
Filename: `FirstAuthor_Year_ShortTitle.pdf`.

## Pick the Library tile

Tiles sit in a fixed block. Match publisher / DOI prefix, then confirm the landing title.

| DOI / publisher | Click this button | Landing must show |
|---|---|---|
| `10.1109` IEEE | IEL（IEEE/IET Electronic Library） | title `IEEE Xplore`, URL contains `/Xplore/home.jsp` |
| `10.1016` Elsevier | Elsevier（ScienceDirect）电子书刊 | title contains `ScienceDirect` |
| `10.1007` Springer | Springer电子书刊 | title contains `Springer Nature Link` |
| `10.1038` Nature | Nature出版集团系列出版物 | title `Nature` |
| `10.1002` Wiley journal | Wiley Online Library电子书刊 | title contains `Wiley Online Library` |
| `10.1145` ACM | ACM（美国计算机协会） | ACM DL (may flash 请稍候) |
| JSTOR | JSTOR | `JSTOR Home` |
| unsure venue | CALIS外文期刊网 | `CALIS外文期刊网` |
| WOS / 引文 | SCI（Science Citation Index） | Web of Science（not a PDF source） |
| Scopus / 引文 | Scopus | Scopus homepage（not a PDF source） |

Also on the same block: Optica, SPIE, IOP, RSC, AIP, APS, ACS, PQDT, Wiley E-Textbook.

Do **not** assume these opened: Ei-Village, SciFinder, JoVE, JCR (click often returns to the portal).

## 404 / Page not found — check every time

Treat as failure and stop the current URL if title or URL contains any of:

- `404`, `Page not found`, `pagenotfound`
- `denied=`
- `访问出错`, `wengine-vpn/failed`
- `请稍候` that never becomes the publisher homepage

Then go back to the database homepage and search. Never keep requesting a bad path.

## In-library download notes

**IEEE**

- DOI suffix is **not** the document number (`10.1109/TMC.2023.3319544` ≠ `/document/3319544`).
- From `/Xplore/home.jsp` search the DOI. Take the real `/document/<id>` from results.
- PDF: stay on WebVPN and GET `/stampPDF/getPDF.jsp?tp=&arnumber=<real-id>`.
- `/Xplore/stampPDF/...` is 404. `/document/<wrong-id>` is 404.

**Elsevier / ScienceDirect**

- Open the tile first. Search DOI or go to `/science/article/pii/<PII>`.
- `/science/article/doi/<doi>` is often 404 — do not use it.
- Keep every PDF request on `webvpn.uestc.edu.cn`. If `href` is `https://www.sciencedirect.com/...`, rewrite it onto the ScienceDirect WebVPN host.
- Prefer the `pdfft?md5=...&pid=...-main.pdf` link, then intercept `application/pdf`.

**Springer**

- Open `/article/<DOI>` on the Springer WebVPN host.
- Click `a[data-track-action="download pdf"]` for the article PDF.
- Skip ESM / MOESM / MediaObjects (supplements).

**Browser (do not hardcode a path)**

- `scripts/browsers.py` scans this machine and prints `BROWSER_SCAN` / `BROWSER_PICK` / `BROWSER_TRY`.
- Order: `PAPER_CHROME` if set → Playwright Chromium → Playwright bundled → Edge → Chrome → Chromium → Brave.
- Use a dedicated profile `~/.uestc-webvpn-chrome` (override with `PAPER_PROFILE`). Do not attach to the user’s daily browser profile.
- Firefox / Safari cannot drive this helper.
- If Playwright is missing: `uv run --with playwright python -m playwright install chromium` then rerun the helper.

## OA helper

`scripts/download_oa.py` owns the resolver chain (stop on first `%PDF`):
arXiv → Unpaywall → EuropePMC → Semantic Scholar → OpenAlex → Crossref → publisher → landing HTML (`citation_pdf_url` / `#pdf`). Never Sci-Hub.

```text
python "<skill-root>/scripts/download_oa.py" --out "<out>" "10.3390/s21093049" "arxiv:2508.18735"
```

Accepts DOI, `doi:`, `https://doi.org/…`, `arxiv:ID`, bare arXiv id, `url:…`, optional `:Name.pdf`.
MDPI rejects browser UAs — the script already uses a Python-urllib UA.

## Campus WebVPN helper (preferred)

Handles IEEE, Elsevier, Springer, Nature, Wiley, ACM from one login:

```text
uv run --with playwright python "<skill-root>/scripts/uestc_webvpn_download.py" --out "<out>" ^
  10.1109/TMC.2023.3319544:SwarmAuth.pdf ^
  10.1016/j.comnet.2024.110602:DTPBFT.pdf ^
  10.1007/s11276-023-03407-4:ReputationPBFT.pdf
```

`uestc_webvpn_ieee.py` is IEEE-only leftover. Prefer `uestc_webvpn_download.py`.

## Rules

- Do not ask for the campus password.
- On `LOGIN_TIMEOUT`, ask the user to log in again; do not close their window.
- Keep successful files if some items fail; report each failure.
- After success, list final paths and sizes.
