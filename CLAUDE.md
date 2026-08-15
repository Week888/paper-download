# Claude Code notes

Skill name: `uestc-paper-download`

Install so Claude Code can see it:

```bash
# Ubuntu
./install.sh --targets claude

# Windows
powershell -ExecutionPolicy Bypass -File .\install.ps1 -Targets claude
```

That writes `~/.claude/skills/uestc-paper-download/SKILL.md`.

Project-only:

```bash
./install.sh --project --targets claude
# -> ./.claude/skills/uestc-paper-download
```

Triggers: DOI, 下载论文, 下论文, 下这篇, IEEE PDF, WebVPN, ScienceDirect, Springer, scipdf, 成电/电子科大代理, `/uestc-paper-download`.

Read `skills/uestc-paper-download/SKILL.md` and `references/webvpn-library-dbs.md`. Try OA first; the user only logs into WebVPN if the paper is paywalled. Never Sci-Hub.
