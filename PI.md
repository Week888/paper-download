# Pi agent notes

Skill name: `uestc-paper-download`

Install into Pi’s user skill dir:

```bash
# Ubuntu
./install.sh --targets pi

# Windows
powershell -ExecutionPolicy Bypass -File .\install.ps1 -Targets pi
```

Destination: `~/.pi/skills/uestc-paper-download/SKILL.md`

Project-only: `./install.sh --project --targets pi` → `./.pi/skills/uestc-paper-download`

When the user gives a DOI or wants campus paper download, load that `SKILL.md`. Try OA (`download_oa.py`) first. Only if paywalled: open WebVPN, click **图书馆常用外文数据库**, match the publisher tile, then search in-library. Check for 404 after every navigation. Never Sci-Hub.
