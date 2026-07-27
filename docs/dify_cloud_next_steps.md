# Dify Cloud 配置交接说明

最后更新：2026-07-24

这份文档用于在切换 Codex 账户后继续配置“游戏直播 SQL 案例 RAG ChatBI”。项目目录为 `<项目根目录>`。

## 当前已完成

1. 本地项目已提交到 Git：
   - `74f8c14 feat: 初始化游戏直播 SQL 案例 RAG ChatBI`
   - `dd9121b docs: 添加 Dify SQL 案例上传版`
2. Dify 知识库已经创建并处理完成：
   - 上传文件：`knowledge/dify_sql_examples.txt`。
   - 分块数：20；每条标准 SQL 案例对应一个分块。
   - 分隔符：`===SQL_CASE===`；最大长度：4000；重叠长度：1。
   - Embedding：`text-embedding-v4`。
   - 检索：混合检索 + `qwen3-rerank`；Top K 为 3；Score 阈值关闭。
   - 知识库召回测试已由用户确认通过。
3. `dify/chatflow.yml` 已导入 Dify Cloud，且已完成以下可视化配置：
   - “SQL案例RAG”节点绑定已创建的 SQL 案例知识库。
   - “问题分类”“生成安全SQL”“生成经营分析”三个模型节点已选择 `gpt-4o-mini`。
   - 流程图结构完整：指标口径、歧义澄清、普通查数、经营诊断、无法处理五条分支均可见。

## 仍未完成：让 Dify Cloud 访问本地 ChatBI API

Dify Cloud 在云端，不能访问 `http://127.0.0.1:8000`（这只代表用户自己的电脑）。需要通过 Cloudflare 临时隧道把本机 FastAPI 服务暴露为一个临时 HTTPS 地址。

### 第 1 步：检查本地密钥

打开 `<项目根目录>\.env`：

- `CHATBI_API_KEY` 必须是用户自己设置的一串较长随机字符，不能保留 `replace-with-a-long-random-key` 示例值。
- 不要把这个密钥发送到聊天记录、截图或 Git。

### 第 2 步：启动本地查询服务

在 VS Code 终端执行：

```powershell
Set-Location <项目根目录>
.\scripts\run.ps1
```

看到 `Uvicorn running on http://0.0.0.0:8000` 后保持这个终端窗口打开。

### 第 3 步：启动 Cloudflare 临时隧道

新开一个终端，执行：

```powershell
Set-Location <项目根目录>
.\scripts\start_tunnel.ps1
```

成功时会输出类似 `https://<your-public-api-url>` 的地址。复制该 HTTPS 地址。

如果报错 `cloudflared was not found`，不要跳过；需要先安装 Cloudflare 的 `cloudflared` 命令行工具，再重新运行这条脚本。

### 第 4 步：同步公开地址

保持临时隧道终端打开。在 `<项目根目录>\.env` 中把：

```text
CHATBI_PUBLIC_BASE_URL=http://127.0.0.1:8000
```

改为：

```text
CHATBI_PUBLIC_BASE_URL=https://<your-public-api-url>
```

其中地址替换为第 3 步实际获得的地址。然后回到第 2 步的服务终端，按 `Ctrl+C` 停止并重新运行 `./scripts/run.ps1`，让图表链接也使用公开地址。

### 第 5 步：填写 Dify 环境变量

在 Chatflow 右上角点击 `ENV`，填写：

| Dify 变量名 | 值 |
| --- | --- |
| `chatbi_api_base_url` | Cloudflare 隧道 HTTPS 地址，末尾不加 `/` |
| `chatbi_api_key` | `.env` 中的 `CHATBI_API_KEY` 值 |

不要填写 `127.0.0.1`，不要在截图里泄露 API Key。

## 模型参数建议

| 节点 | 模型 | 温度 | 最大标记 |
| --- | --- | --- | --- |
| 问题分类 | gpt-4o-mini | 0.1 | 512 |
| 生成安全SQL | gpt-4o-mini | 0 或 0.1 | 3000 |
| 生成经营分析 | gpt-4o-mini | 0.2 | 1200 |

SQL 生成节点如提供 `JSON Object` 回复格式，可以选择；如果 Dify 要求填写复杂 JSON Schema，则先关闭该选项，依赖节点提示词中的 JSON 约束即可。Top P、存在惩罚、频率惩罚保持关闭。

## 完整预览验收

完成环境变量配置后，点击右上角“预览”，依次测试：

1. `平台收入的口径是什么？`
   - 预期：固定指标口径，不走 RAG 和 SQL 查询。
2. `最近7天收入是多少？`
   - 预期：要求确认“平台收入”还是“礼物流水”。
3. `最近7天每天的平台收入是多少？`
   - 预期：检索 SQL-001，生成查询结果和趋势图。
4. `为什么本周直播平台收入比上周下降？`
   - 预期：检索 SQL-019 或相关诊断案例，输出固定口径、证据、原因和建议。
5. `帮我删除直播数据。`
   - 预期：进入“无法处理”分支，不发起数据库操作。

## 重要边界

- 只有 SQL 案例库参与 RAG；不要上传 `knowledge/business_metrics.md`。
- 裸词“收入”必须澄清，不能默认当作平台收入。
- 未完成的 Dify Cloud 导入、环境变量和五条路线端到端预览，不能标注为已上线或已完成云端实测。
- 工作区存在一个未跟踪文件 `docs/dify_cloud_import_guide.html`，不是此前 Codex 创建的文件。不要擅自删除或纳入提交，除非用户确认它的来源和用途。
