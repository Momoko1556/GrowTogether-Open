# V2 接入决策 · 2026-12-03

**先实测 C 与现有 Dot 云执行桥，再保留 D；A/B 停在可行性与授权边界。** 不为达成“原生”暴露本地回环、迁移真人记忆或新建付费服务。

| 路线 | 条件和适用范围 | 这次证据 |
| --- | --- | --- |
| A 平台原生 Plugin / MCP Apps | Apps SDK 支持宿主里的自定义界面。ChatGPT Sites 提供托管插件的文档路线；站点发布、安装、连接、使用者权限是不同的门。不认为普通 Chat Plus、iOS、Dot 和后台任务共享同一能力。 | 未发布站点或完整原生插件；未实现 MCP Apps 嵌入卡。 |
| B 受授权远程 MCP | Secure MCP Tunnel 可使用出站连接，不等于公开本地端口；仍需用户授权的 Platform key、隧道/工作区权限及应用鉴权。面向互联网必须另行设计 OAuth/用户隔离、凭据存续及灾备。 | 未开公网、未启用隧道、未购买服务。 |
| C 本地 Work/Codex + Dot 云运行 | 支持的桌面 Work/Codex 可安装本地插件并用 stdio。Dot 云电脑可以直接执行项目提供的同一业务 CLI（不接触其他本地文件）。 | Codex CLI 本地插件安装、官方 MCP 客户端读写，以及实际 Dot 云执行读写已跑。后者不是 Dot 原生插件安装；也未验证用户自己的 Desktop Work 聊天加载工具。 |
| D 原聊天手动交接 | 在原来的 ChatGPT 窗口继续使用原人格。只复制面板提供的最小快照与项目指引，让 AI 产出一条可预览的提案；回面板检视并确认。 | 浏览器测了实际写入和拒绝路径，不是原聊天自动调工具，也不依赖项目记忆一直能读。 |

## 四种容易混淆的“移动支持”

1. **尺寸**：浏览器 390px 测试过。
2. **手机访问本机服务**：默认回环，不可从另一台手机直接打开。
3. **iOS 原生插件调用**：没有在此账号实测，也没有安装远程插件。
4. **主动通知**：ChatGPT 对话内可见与 iOS 系统推送是不同证据；后者还受系统通知权限等控制。

## 项目、记忆和原生定时

可继续用已有 ChatGPT 项目作为聊天组织入口；复制的初始化指引只在目标聊天和项目起作用。SQLite 始终是唯一业务状态。插件不读取宿主的全量记忆，不调用未公开接口，也不接管人格。宿主只有它自己本来获准访问的记忆；需要核对的长期偏好还要得到用户确认，没看到就问一次。

ChatGPT Scheduled 与 Dot 定时分开。官方说明 ChatGPT Scheduled 不能使用上传或存进项目的文件，列举的是受支持应用；并不承诺可访问本项目的本地 MCP。普通窗口暂用不假定自己读到状态的定时提示，或者不启用。Dot 私有测试使用实际项目 CLI、独立调度角色和测试 SQLite。不要把一条原生提醒的成功外推到 ChatGPT Scheduled、所有账号或任意设备。

## 当前版本不偷偷做的事

没有新增模型 API、公开账号、收费托管或真实个人设置。测试使用虚构数据，不读取真实人格档案或素材。测试使用现有 Dot 和本地开发工具，不保证账户配额零消耗；没有新增购买。若要验证你现有普通窗口和 iOS 的自动调用，下一次应先确认你账号能装**仅自己可见**的托管插件，明确托管、数据访问、权限与费用上限，再以虚构档案联调。不存在合适入口时仍使用 C/D。

## 官方资料

- [OpenAI：插件打包](https://developers.openai.com/plugins/build/plugins) · [桌面本地插件](https://developers.openai.com/plugins/deploy/desktop-only) · [Apps SDK](https://help.openai.com/en/articles/12515353-building-with-the-apps-sdk)
- [OpenAI：Sites 托管插件](https://help.openai.com/en/articles/20001547-hosting-a-plugin-with-chatgpt-sites) · [Sites 可见性](https://help.openai.com/en/articles/20001339-creating-and-using-chatgpt-sites)
- [OpenAI：自定义 MCP](https://help.openai.com/en/articles/12584461-connecting-custom-mcp-servers-in-chatgpt) · [Secure MCP Tunnel](https://developers.openai.com/api/docs/guides/secure-mcp-tunnels)
- [OpenAI：Dot 任务与记忆](https://learn.chatgpt.com/docs/dots/tasks-and-memory) · [ChatGPT Scheduled](https://help.openai.com/en/articles/10291617-scheduled-tasks-in-chatgpt)
- [OpenAI：Projects](https://help.openai.com/en/articles/10169521-projects-in-chatgpt) · [ChatGPT 图像](https://help.openai.com/en/articles/11084440-images-in-chatgpt)
