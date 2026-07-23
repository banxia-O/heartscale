# open-diary: 墨星日记系统开源版

墨星 (Hermes Agent) 的情感日记系统核心文件，脱敏后开源。

## 文件说明

| 文件 | 用途 |
|------|------|
| `pre-run.py` | cron-mood 决策脚本。每小时触发，根据时段/silence时长/mood状态决定是否主动发消息。SILENT → 跳过LLM零token，SEND → 注入记忆文件唤醒LLM |
| `heartscale-daily.sh` | HeartScale 日处理脚本。在日记cron (23:59) 之后运行 (00:05)，提取新日记情感数据 → 压缩 → 渲染 HEART.md |
| `diary-cron-prompt.md` | 每日日记 cron job 的完整 prompt。定义了日记的写入规则、证据约束、YAML frontmatter 打标、自然语言输出格式 |

## 架构

```
cron-mood (@hourly)
  │  pre-run.py → 决策 SILENT/SEND
  │
cron-日记 (59 23 * * *)
  │  LLM → session_search(今日对话) → 自检
  │      → heartscale diary-path --date YYYY-MM-DD --ensure-dir
  │      → 写入命令返回的唯一绝对路径
  │
heartscale-daily (5 0 * * *)
  │  heartscale-daily.sh → extract → compress → render HEART.md
  │
Syncthing → 手机 Obsidian
```

`config.yaml` 中的 `diary.dir` 始终指向稳定的日记根目录。年月子目录由
HeartScale 根据目标日期确定并幂等创建，LLM 不猜年份、月份，也不自行拼接路径。
跨年时会自然得到：

```text
归澜26年12月日记/2026-12-31.md
归澜27年1月日记/2027-01-01.md
```

后续抽取会递归扫描根目录，因此年月子目录中的新日记和仍留在根目录的旧日记
都能被发现，无需迁移历史文件。

## 使用前提

- **Hermes Agent** 运行中（需要 `state.db` 和 `memories/` 目录）
- **Obsidian Vault** 通过 Syncthing 同步到 VPS
- **HeartScale** 已安装（`pip install heartscale`）
- cron job 配置在 Hermes Agent 中，不在此仓库

## 脱敏说明

以下内容已从文件中移除：
- 用户真实姓名、职业信息
- API keys / tokens
- 硬编码的个人路径（替换为 `~/.hermes/` 和占位符注释）
- 具体的 IP 地址和服务器配置

核心决策逻辑、数学公式、时段划分规则保持完整。

## 相关

- [墨星](https://github.com/banxia-O) — Hermes Agent 实例
- [HeartScale](https://github.com/banxia-O/heartscale) — 情感记忆压缩引擎
