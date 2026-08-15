# uestc-paper-download

Portable skill for downloading academic PDFs as a UESTC user:

- Open access first: DOI / arXiv / URL via Unpaywall, EuropePMC, Semantic Scholar, OpenAlex, Crossref, publisher HTML
- If that fails: campus WebVPN → **图书馆常用外文数据库** (IEEE, ScienceDirect, Springer, Nature, Wiley, ACM, …)

Works as a skill for **Grok**, **Claude Code**, **Codex**, and **Pi**. Installers support **Windows** and **Ubuntu**.

The user only logs into WebVPN. Agents must not ask for the campus password and must not use Sci-Hub.

## Layout

```
uestc-paper-download/
  install.py / install.ps1 / install.sh
  uninstall.ps1 / uninstall.sh
  AGENTS.md          Codex / generic
  CLAUDE.md          Claude Code
  PI.md              Pi
  skills/uestc-paper-download/
    SKILL.md
    browser.json          generated at install; not committed
    scripts/browsers.py
    scripts/download_oa.py
    scripts/uestc_webvpn_download.py
    scripts/uestc_webvpn_ieee.py
    references/webvpn-library-dbs.md
```

## Install

**Ubuntu**

```bash
chmod +x install.sh uninstall.sh
./install.sh
# optional: ./install.sh --link --playwright
# rescan browsers later: ./install.sh --configure
```

**Windows**

```powershell
powershell -ExecutionPolicy Bypass -File .\install.ps1
# optional:
powershell -ExecutionPolicy Bypass -File .\install.ps1 -Link -Playwright
# rescan browsers later:
powershell -ExecutionPolicy Bypass -File .\install.ps1 -Configure
```

Default targets (created if missing):

| Agent | User skill path |
|---|---|
| Grok | `~/.grok/skills/uestc-paper-download` |
| Claude Code | `~/.claude/skills/uestc-paper-download` |
| Codex | `~/.codex/skills/uestc-paper-download` |
| Pi | `~/.pi/skills/uestc-paper-download` |
| Generic agents spec | `~/.agents/skills/uestc-paper-download` |

Useful flags (same on `install.py` / `install.sh`; PowerShell uses `-Targets`, `-Link`, `-Project`, `-Playwright`):

- `--targets grok,claude,codex,pi`
- `--project` also writes `./.claude/skills/...` etc. in the current directory
- `--link` symlink to this folder (falls back to copy if the OS forbids symlinks)
- `--playwright` install Playwright + Chromium, then freeze the browser path
- `--configure` rescan browsers and rewrite `browser.json` (no re-copy)

Install writes `browser.json` with the chosen Chromium/Chrome/Edge path. Later downloads use that path and do not scan. If the browser moved or launch fails, the helper rescans once and rewrites the file. You can also run `--configure` yourself.

Uninstall:

```bash
./uninstall.sh
```

```powershell
powershell -ExecutionPolicy Bypass -File .\uninstall.ps1
```

## How agents should invoke it

Ask the agent:

- `/uestc-paper-download`
- a DOI, arXiv id, or “下载这些论文 / 下这篇”
- “用 WebVPN 下 IEEE / Elsevier / Springer”

The agent tries `download_oa.py` first. Only if the paper is paywalled does it open WebVPN; you log in once, then it clicks the matching library tile.

## Manual helpers

```bash
python skills/uestc-paper-download/scripts/download_oa.py --out ./out \
  10.3390/s21093049 \
  arxiv:1706.03762:Vaswani_2017.pdf

uv run --with playwright python skills/uestc-paper-download/scripts/uestc_webvpn_download.py \
  --out ./out \
  10.1109/TMC.2023.3319544:IEEE.pdf \
  10.1016/j.comnet.2024.110602:Elsevier.pdf \
  10.1007/s11276-023-03407-4:Springer.pdf
```

`uestc_webvpn_ieee.py` is IEEE-only leftover. Use `uestc_webvpn_download.py` for IEEE + Elsevier + Springer + Nature + Wiley + ACM.
