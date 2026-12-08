# 架构与限制

## 设计

`web/` 是无外部 CDN 的响应式网页；`app.py` 提供本地回环 HTTP 和 CLI；`mcp_server.py` 提供 stdio MCP；`service.py` 定义公开操作、Schema 和本地文字奖励草稿；`core.py` 实施单份事务、日历、策略和 SQLite 持久化；`reminder_worker.py` 是自愿启动的本地检查及终端提醒通道。Skill 只说明工作流，不读取、重写或迁移宿主原人格。

数据库 `PRAGMA user_version=1`，每个档案独立数据库。命名表为 protocols、goals、checkins、rests、rewards、reviews、outbox；记录包含最小业务字段、版本或防重复键，不含聊天全文。导出 JSON 附 `schema_version`。当前只支持导出，不提供通用历史/导出导入器。

- 协议：用户确认后才落库，保存确认时间和版本。
- 目标：最低完成标准不高于目标值；按所选 IANA 时区计算日期和 ISO 周。暂停不等于完成。计划改动保留旧版本；已有打卡不能改计量单位、周期或起算日。跨计划版本的实时累计按现行规则解释，已存复盘和已解锁奖励不会被重算或回收。
- 打卡：客户端提供稳定 `idempotency_key`。同键同内容返回旧记录，同键异内容冲突。不同键可代表同一天多段真实练习，因此不能自动替用户猜测是不是同一次。
- 奖励：随打卡事务结算，一目标、一层级、一窗口一个编号。草稿不修改状态；发放与领取是显式步骤。角色说明变化不会重发同一个奖励。
- 复盘：显示最近七个有效日历范围内的历史；周任务未到周期终点不计失败，休息及暂停不当作未完成。正式复盘保留版本和建议，不自动修改计划。
- 提醒：本地排候提醒与实际用户通知分开；系统无法保证崩溃临界点的恰好一次配送，多客户端不要共同消费一个相同通道。终端模式只输出通用标题。
- 防护：只绑定回环，验证 Host/Origin、请求格式及数据范围，不提供跨站访问或公共托管模式；多 profile 令牌只用于授权本地 HTTP，标准输入 MCP 使用 OS 文件权限。不要把互联网反代接到此开发服务。

## API

`POST /api/<操作>` 携带 JSON，返回 `{ok:true,result:...}` 或 `{ok:false,error:"..."}`。HTTP `GET /health` 指示是否需要令牌；启用令牌时请求带 `Authorization: Bearer <token>`。命令行可用 `python app.py call dashboard '{}'`，MCP 操作加 `grow_` 前缀；`tools/list` 是字段的机器可读参考。

| 操作 | 输入摘要 |
| --- | --- |
| dashboard / export | 空对象；前者当前档案，后者导出该档案各表 |
| save_protocol | confirmed=true、mentor_name、timezone、style、intensity(1–5)、survey、reminder_time |
| create_goal | name、target、unit、cadence(daily/weekly/milestone)、minimum、start_date、end_date；可加角色说明、提醒、奖励规则 |
| update_goal | goal_id、confirmed=true、expected_version、changes |
| goal_state / rest | goal_id 和 state(active/paused/completed)；或 date 和 resting |
| checkin | goal_id、date、quantity、idempotency_key |
| reward_draft / claim_reward | reward_id（草稿可含 character_style）；发放带 content 和可选 asset_ref |
| review / save_review | 获取预览；保存需 notes，可带 changes（文字或文字数组） |
| reminders / ack_reminder | 查询无副作用；真正展示/发送后才确认 key |
| delete | 需给 confirm=DELETE，只清当前档案 |

## 2026-12-03 官方核对

- [OpenAI：插件打包](https://developers.openai.com/plugins/build/plugins) / [桌面本地插件](https://developers.openai.com/plugins/deploy/desktop-only)：本仓库提供本地插件包、本地 Codex CLI 市场及 stdio 接口。
- [OpenAI：自定义 MCP 接入](https://help.openai.com/en/articles/12584461-connecting-custom-mcp-servers-in-chatgpt)：远程 MCP 的入口、账号与工作区权限按账户确认；不能从本地 stdio 推导 Web 或 iOS 已接入。
- [OpenAI：ChatGPT Sites 托管插件](https://help.openai.com/en/articles/20001547-hosting-a-plugin-with-chatgpt-sites)：另有托管发布路线，但会新增托管及认证。不在这次私有交付内，也没有打开公网。
- [OpenAI：Scheduled](https://help.openai.com/en/articles/10291617-scheduled-tasks-in-chatgpt)：原生任务依赖可用平台和应用，不能访问项目中上传或存储的文件。内置降级为本地终端提醒以及不读取状态的原生定时文案。
- [OpenAI：Dot 应用与电脑](https://learn.chatgpt.com/docs/dots/computers-and-apps)：桌面本地插件的 CLI 成功不证明个人 Dot/手机或原生定时任务接通。
- [MCP stdio 规范](https://modelcontextprotocol.io/specification/2025-11-25/basic/transports)：逐行 JSON-RPC，日志不占 stdout。接口由真实 Python SDK 和测试客户端验证。
