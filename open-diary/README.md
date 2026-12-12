# 用 Hermes 在 00:01 写昨天的日记

这是可选的本地接入示例。北京时间每天 00:01 取前一个完整自然日（包括周末）的私聊，00:10 检查写入完成后调用 `heartscale compress --daily`。它会提取日记、分层、导出 `limbic.jsonl` 并从数据库更新 `HEART.md`。更新仓库不会自动改变已安装的定时任务。

## 安装

需要 Linux、Python 3.10+（含时区数据）、已配置的 HeartScale CLI 和 Hermes Agent。将 `diary_bridge.py`、`heartscale-daily.sh` 放到当前 Hermes profile 的 `scripts/` 目录。下文 `$HERMES_HOME` 默认为 `~/.hermes`。先备份同名脚本和原任务，不要覆盖私有适配。

仅在本机创建 `$HERMES_HOME/diary-bridge.json`，权限设为 `600`，替换以下全部占位符：

```json
{
  "binary": "/absolute/path/to/heartscale",
  "config": "/absolute/path/to/config.yaml",
  "diary_root": "/absolute/path/to/diary",
  "contacts": [["feishu", "YOUR_USER_ID", "YOUR_DM_CHAT_ID"]]
}
```

`diary_root` 必须和 `config.yaml` 的 `diary.dir` 一致。每个来源一组 `[source, user_id, chat_id]`，按本机 `state.db` 的 `sessions` 表填写，只配置同一个人的私聊。可在本机只读核对：`SELECT DISTINCT source,user_id,chat_id FROM sessions WHERE chat_type='dm';` 不要公开结果。依赖当前 Hermes 的 `messages.message_uid`、`platform_message_id`、`display_kind` 等字段，旧版缺字段会报错。空名单拒绝运行；填错 ID 可能得到空记录，启用前核对。没有配置文件时，日处理脚本仍支持独立模式，通过 `HEARTSCALE_BIN`、`HEARTSCALE_CONFIG` 和 `HEARTSCALE_ENV_FILE` 指定路径，不执行聊天读取或完成检查。

## 在 Hermes 设置两个任务

| 北京时间 | cron | script | 设置 |
|---|---|---|---|
| 00:01 | `1 0 * * *` | `diary_bridge.py` | `no_agent=false`，`enabled_toolsets=["file"]`，提示词用 [diary-cron-prompt.md](diary-cron-prompt.md) 全文 |
| 00:10 | `10 0 * * *` | `heartscale-daily.sh` | `no_agent=true`，仅运行脚本 |

两项均设 `timezone=Asia/Shanghai`、`deliver=local`，关闭 continuity，不传入旧任务输出。已有任务请原位更新，别再用系统 crontab 或内置调度器重复抽取。`pre-run.py` 是独立的主动消息示例，不参与日记生成。

## 数据和故障处理

- 按消息时间筛选昨天零点（含）到今天零点（不含），不按会话创建时间。仅取白名单私聊双方的文本，排除工具调用及常见系统内容。按平台消息 ID、消息 UID 或时间加文本去重，不因两次说同一句话就合并。图片、音频本体不在范围内。
- `diary-path --date ... --ensure-dir` 决定年月目录。脚本只向任务传递清单。聊天快照位于 `$HERMES_HOME/cache/diary-input/`，权限 `600`。模型读取聊天后，内容也可能保存在 Hermes 会话或发送到所配模型服务。基础脱敏不能识别所有秘密；文件工具集不是目录沙箱。仅处理获授权的对话，勿提交本地配置、缓存和日记。
- 完成的同日日记不会重复生成。00:10 检查日期、非空正文和结束标记，最多等 180 秒；通过后删除临时快照再调用原生每日处理。超时会报错并保留快照。检查本地任务记录，核实并补齐当天日记后再执行日处理；跨日需显式补处理遗漏日期，清理残留快照。不要覆盖已有日记。首次上线避开同一目标日已由旧任务写入的时段。
