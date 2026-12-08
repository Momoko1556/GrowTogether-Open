# v0.3.0 · 多窗口监督开发验证

本版提供一套 **无 MCP 的可移植 Skill**（`portable/`），以及可选的本地设置页与记录内核。旧版 Codex/MCP 与成长目标功能保留，窗口监督使用独立的日作业记录。

## 运行

`python app.py serve`，打开 http://127.0.0.1:8765/supervision 。创建两条虚构任务、填写不同宿主窗口标识及提醒和验收时间。点击「查看可复制工作流」，得到同一份配置及两个唤醒提示词。手动流程可用窗口代号，但代号不是实际消息地址。自动适配器必须使用由宿主信任的实际对话身份，而不是用户消息或模型提供的字符串。

- 仅靠 Skill：在可用的宿主安装 Skill，或将 Markdown 贴入原有私有对话；宿主按自己的授权安排定时。
- 状态层：沿用本地档案。默认不接触外部平台，不存作业照片，只存证据类别、任务专用的非敏感提交标识及验收/奖励内容。
- 暂停时，本地规则停止处理；独立创建的宿主日程要在宿主里分别暂停。
- 无法判断通知状态时不自动重发。奖励记录不代表聊天中已经送达；宿主调用方发出消息后仍应核对回执。

## 状态接口（本地，不是 ChatGPT 原生插件）

除列表、创建、工作流和暂停/恢复外，可通过 `python app.py --role mentor call supervise_context '{"task":"…","host":"…","window":"…"}'` 读取最新状态。提交、验收、创建奖励使用 `supervise_submit`、`supervise_decide`、`supervise_reward`，三者需要同步提供 context 返回的当地日期。按顺序传 `kind` 与 `ref`；`ref`、`verdict` 与 `feedback`；以及 `reward`。宿主自行解析照片、判断和创作。不要将真实图片 URL、可共享的私密链接、凭证或聊天全文写进 `ref`。

调度适配器在各自约定时刻按同一绑定查询 `supervise_claim`、`supervise_validate`、`supervise_outcome`，另需 `day` 和 `phase`（`remind` 或 `review`），验证和回执还需 claim 的 `token`。「accepted」需要真实的宿主回执，失败和不明分开。本版没有常驻调度器或任何跨聊天发信权限；请求必须来自可信的本地适配器。HTTP 面板以本地档案拥有者身份调用，禁止暴露至公网。

## ChatGPT 安装检查

- [Skills in ChatGPT](https://help.openai.com/en/articles/20001066-skills-in-chatgpt) 当前列出符合条件的 Business、Enterprise、Healthcare、Edu：个人 Plus 不在该 Skill 上传入口列出的范围。Codex 不等同网页 Chat。
- 官方另有 [插件 ZIP 开发者渠道](https://developers.openai.com/plugins/deploy/submission) 和 [Sites 托管路线](https://help.openai.com/en/articles/20001547-hosting-a-plugin-with-chatgpt-sites)。本次不公开发布、不上传到第三方、不启用 MCP 服务。仅有 Skill 不保证指定会话路由。
- [Scheduled](https://help.openai.com/en/articles/10291617-scheduled-tasks-in-chatgpt) 支持定时，但不能把“能安排”当作“能同时在两个指定旧聊天里读到照片、读取最新状态并出声”。此行为必须实际账户联调，不以手动粘贴、另开通知或本地测试代替。

## 回归

`python -m unittest discover -s tests`。测试使用独立临时档案，覆盖双窗口、两次提醒、提前照片型提交、补交、提前达标跳过后续验收、奖励不可重复、暂停、当地日期、HTTP 设置保存和权限隔离。模拟时钟与受控本地回执不是平台真唤醒，也不是宿主真验图。

## v0.3.1：每日任务／课件 PDF

可移植 Skill 在每个运行日根据用户约定生成一份当天材料，开工时把可打开的 PDF 作为附件发到指定窗口。不仅有任务名，还应包含可执行步骤或实际课件、练习及提交验收要求。没有附件能力的宿主应明确告知并提供可打印正文，不把它算成已送达。

优先用宿主文件工具；也可按 [PDF 渲染说明](../portable/skills/grow-supervisor/PDF.md) 使用可选的本地脚本。PDF 附件的发送、回执和按日去重取决于宿主；旧版监督接口只管理原有两段唤醒，不是独立的 PDF 派送服务。既有定时提示和已安装的版本不会自动更新。
