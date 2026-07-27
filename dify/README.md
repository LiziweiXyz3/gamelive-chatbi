# 游戏直播 SQL 案例 RAG ChatBI：Dify 云端配置指南

`chatflow.yml` 是可移植的 Chatflow 骨架。Chatflow 是 Dify 中由节点连接而成的处理流程。知识库 ID 与模型授权属于具体账号，无法写死在公开仓库，因此导入后需要完成以下配置。

1. 只在 Dify 创建“标准 SQL 案例库”，上传 `knowledge/dify_sql_examples.txt`。这是专为 Dify 分块准备的上传版本：20 个案例各自独立，最长分段不超过 4000 字符。分段标识符填写 `===SQL_CASE===`，最大长度设为 4000、重叠长度设为 1。这是项目唯一的 RAG 知识库。
2. 不上传 `knowledge/business_metrics.md`。它是数据负责人维护的内部指标字典，不参与 RAG；已审核指标口径由后端 `/api/metrics/explain` 固定返回。
3. 为 SQL 案例库选择可用的中文或多语言 Embedding 模型；Embedding 模型会把文本转成可比较的数字表示，用来找相似案例。可选用 BGE-M3。
4. 导入 `dify/chatflow.yml`，在唯一的“SQL案例RAG”节点选择“标准 SQL 案例库”。
5. 将所有 LLM 节点切换为账号中已经配置的大模型。
6. 设置环境变量：
   - `chatbi_api_base_url`：Cloudflare Tunnel 生成的 HTTPS 地址。
   - `chatbi_api_key`：与本地 `.env` 中的 `CHATBI_API_KEY` 一致。
7. 分别测试固定指标口径、歧义澄清、普通查数、经营诊断和无法处理五条路线。经营诊断的 `metrics_used` 必须声明 SQL 最终结果的全部业务指标；例如“为什么本周直播平台收入比上周下降”必须声明 `platform_revenue`、`exposure_uv`、`payer_uv`、`pay_rate`、`arppu`、`new_pay_rate`，否则 FastAPI 会拒绝执行以保护指标口径。

SQL 案例检索默认 Top 3，语义权重 70%、关键词权重 30%。如果账号中已有 Rerank 模型，可在这一个 RAG 节点开启重排；Rerank 是对候选结果再排序的模型。

> Dify 导出的知识库 ID 是账号环境专属值，所以模板有意使用 `dataset_ids: []`。这是可移植交付，不是遗漏。

> `knowledge/sql_examples.md` 是保留完整说明和原始格式的项目源文件，不建议直接上传 Dify；其 Markdown 注释可能被解析器忽略，导致一条案例被拆成多段。

> 当前仅完成 `chatflow.yml` 的本地 YAML、节点、边、变量和确定性代码节点契约校验；尚未在真实 Dify Cloud 账号执行导入和五分支运行，因此不宣称云端可导入性或模型提供方依赖已经实测。
