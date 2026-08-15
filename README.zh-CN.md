# uestc-paper-download

给电子科大用户用的论文下载技能：

- 先走开放获取：DOI / arXiv / URL（Unpaywall、EuropePMC、Semantic Scholar、OpenAlex、Crossref、出版商页面）
- 失败再走学校订购：WebVPN → **图书馆常用外文数据库**（IEEE、ScienceDirect、Springer、Nature、Wiley、ACM 等）

可安装到 **Grok / Claude Code / Codex / Pi**。安装脚本同时支持 **Windows** 和 **Ubuntu**。

你只需在弹出窗口里登录 WebVPN。智能体不得索要校园密码，也不得使用 Sci-Hub。

## 安装

**Ubuntu**

```bash
chmod +x install.sh uninstall.sh
./install.sh
# 以后换浏览器或换机器：./install.sh --configure
```

**Windows**

```powershell
powershell -ExecutionPolicy Bypass -File .\install.ps1
# 以后换浏览器或换机器：
powershell -ExecutionPolicy Bypass -File .\install.ps1 -Configure
```

默认会安装到：

| 框架 | 路径 |
|---|---|
| Grok | `~/.grok/skills/uestc-paper-download` |
| Claude Code | `~/.claude/skills/uestc-paper-download` |
| Codex | `~/.codex/skills/uestc-paper-download` |
| Pi | `~/.pi/skills/uestc-paper-download` |
| 通用 agents | `~/.agents/skills/uestc-paper-download` |

## 在对话里怎么用

对智能体说：

- `/uestc-paper-download`
- 直接给 DOI、arXiv 号，或「下载这些论文 / 下这篇」
- 「用 WebVPN 下 IEEE / Elsevier / Springer」

安装时把浏览器路径写入 `browser.json`。以后下载直接用这份路径，不再探测。若浏览器挪了位置或启动失败，会自动重扫一次并改写配置；也可以手动 `--configure`。

智能体先跑 `download_oa.py`。只有付费墙才会打开 WebVPN，你登录一次，然后它自己点对应资料库按钮。
