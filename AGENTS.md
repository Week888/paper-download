# Codex / generic agent notes

This repo is the portable `uestc-paper-download` skill.

After `python install.py` (or `./install.sh` / `install.ps1`), Codex should load:

- User: `~/.codex/skills/uestc-paper-download/SKILL.md`
- Also copied to `~/.agents/skills/uestc-paper-download/SKILL.md`

In a project checkout you can run `python install.py --project` to create `./.codex/skills/uestc-paper-download`.

When the user gives a DOI / arXiv id, or asks to 下载论文 / 下这篇 / IEEE / WebVPN / 成电代理下论文, read `skills/uestc-paper-download/SKILL.md` (or the installed copy) and follow it: OA first (`download_oa.py`), WebVPN only if paywalled. Never use Sci-Hub.
