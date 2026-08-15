# 电子科大 WebVPN「图书馆常用外文数据库」对照表

本文件由技能 `uestc-paper-download` 在下论文时读取。门户按钮位置固定；先点对按钮，再在库内检索。

入口：打开 https://webvpn.uestc.edu.cn/ ，点锚点 **图书馆常用外文数据库（Library）**。  
按钮位置固定。下载前先按论文出版商点对应按钮，再检索；打开后立刻检查标题/URL，出现 `404`、`Page not found`、`denied=`、`访问出错`、`wengine-vpn/failed` 就停，不要继续硬拼路径。

采集日期：2026-08-15。下列 URL 均为点按钮后的首页。

## 全文库（下论文优先用这些）

| 按钮（按页面出现顺序） | 打开后确认 | WebVPN 首页 | 何时点 |
|---|---|---|---|
| IEL（IEEE/IET Electronic Library） | 标题 `IEEE Xplore` | `.../https/77726476706e69737468656265737421f9f244993f20645f6c0dc7a59d50267b1ab4a9/Xplore/home.jsp` | DOI `10.1109/...`，IEEE 期刊/会议 |
| Elsevier（ScienceDirect）电子书刊 | 标题含 `ScienceDirect` | `.../https/77726476706e69737468656265737421e7e056d234336155700b8ca891472636a6d29e640e/` | DOI `10.1016/...` |
| Nature出版集团系列出版物 | 标题 `Nature` | `.../https/77726476706e69737468656265737421e7e056d229317c456c0dc7af9758/` | DOI `10.1038/...` |
| Springer电子书刊 | 标题含 `Springer Nature Link` | `.../https/77726476706e69737468656265737421fcfe4f976923784277068ea98a1b203a54/` | DOI `10.1007/...` |
| Wiley Online Library电子书刊 | 标题含 `Wiley Online Library` | `.../https/77726476706e69737468656265737421fff94d95293564597c1a88be811b343cb55cc5e3193677/` | DOI `10.1002/...` |
| ACM（美国计算机协会） | 应打开 `dl.acm.org` | `.../https/77726476706e69737468656265737421f4fb0f9d243d265f6c0f/` | DOI `10.1145/...`（首页可能先出现「请稍候」反爬） |
| JSTOR | 标题 `JSTOR Home` | `.../https/77726476706e69737468656265737421e7e056d22d237c5f6c4686be9f/` | JSTOR 人文社科过刊 |
| CALIS外文期刊网 | 标题 `CALIS外文期刊网` | `.../https/77726476706e69737468656265737421f3f442ce6933695c771bc7a99c406d3689/` | 不确定出版社时的外文期刊导航 |
| PQDT博硕士论文全文库 | 国外学位论文检索 | `.../https/77726476706e69737468656265737421e7e056d237216c447d06c7af9758/` | 国外博硕士论文 |
| Optica（原 OSA） | `Optica Publishing Group` | `.../https/77726476706e69737468656265737421ffe746d228207c597d09c7a38a52/` | 光学学会期刊 |
| SPIE Digital Library | SPIE 站点 | `.../https/77726476706e69737468656265737421e7e056d2342061557a018ea58c542f39fbd3203a948bb14b80e9/` | SPIE 会议/期刊 |
| IOP 电子书刊 | IOP Science | `.../https/77726476706e69737468656265737421e6f64d9523317c5530188cbe9e51313caae507e6e6d2/` | IOP 期刊（常有反爬页） |
| RSC 电子书刊 | RSC | `.../https/77726476706e69737468656265737421e0e2438f69227b5330079bab/` | 化学会期刊 |
| AIP | AIP | `.../https/77726476706e69737468656265737421e0e2438f6931614030079bab/aip/acp` | AIP 会议/期刊 |
| APS | APS Journals | `.../https/77726476706e69737468656265737421faf8548e29316443300999bfd65a3132/` | 美国物理协会 |
| ACS | ACS Publications | `.../https/77726476706e69737468656265737421e0e2438f69316b4330079bab/` | 美国化学会 |
| Wiley E-Textbook | 爱教材 | `.../https/77726476706e69737468656265737421e7e056d22e246d486a0a86a3931b203b/` | Wiley 教材，不是期刊论文 |

## 检索库（一般不是 PDF 全文）

| 按钮 | 打开后 | 用途 |
|---|---|---|
| SCI（Web of Science） | WOS Smart Search | 查收录/引文，不下 PDF |
| Scopus | Scopus Homepage | 查收录/引文 |
| JCR | 点完可能回到门户 | 查分区/影响因子 |
| Ei-Village / INSPEC | 本次点击回到门户，未进入 | 工程索引 |
| SciFinder | 本次点击回到门户，未进入 | 化学结构检索 |

## 操作规则（避免再出现 404）

1. **先点按钮进首页，再在库内检索。** 不要自己拼 `/document/错误编号` 或 `/science/article/doi/...`。
2. **IEEE**：DOI 末尾数字 ≠ document 号。必须从 Xplore 检索结果取真实 `document/xxxxx`，PDF 用 `/stampPDF/getPDF.jsp?tp=&arnumber=真实号`。
3. **Elsevier**：必须留在 WebVPN 的 ScienceDirect 域名内。`a.href` 若变成 `https://www.sciencedirect.com/...` 要改写回 WebVPN，否则会 403。
4. **Springer**：打开 `/article/{DOI}`，点正文 Download PDF，不要点 ESM/MOESM 附录。
5. **每次 goto 后检查**：title 含 `404` / `Page not found` / `请稍候` 长时间不变 / URL 含 `denied=` 或 `wengine-vpn/failed` → 立刻停，换检索或换按钮。
6. **匹配顺序**：DOI 前缀 → 上表按钮 → 打开后确认标题 → 再搜论文。

## 本次实测未成功进入的按钮

点完仍停在门户或登录失败：Ei-Village、SciFinder、JoVE、JCR。  
这些以后不要假定已经进入对应库。
