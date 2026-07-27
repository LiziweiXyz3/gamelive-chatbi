# 项目进度说明

> 最后更新：2026-07-24
> 用途：在任何环境中快速恢复项目上下文，继续开发和完善

## 一、项目概述

游戏直播场景的 ChatBI 原型，让运营用中文提问，系统自动查数据并回答。定位为企业级 ChatBI 的缩影——用仿真数据验证产品闭环，PRD 按企业级标准撰写。

### 三层架构分工

| 层 | 职责 | 技术选型 |
|---|---|---|
| Dify（云端） | 问题分类路由、SQL 案例检索、SQL 生成、归因分析 | Dify Cloud + GPT-4o-mini |
| FastAPI（本地） | 指标口径校验、SQL 安全验证、DuckDB 查询、图表生成 | FastAPI + SQLGlot + DuckDB |
| 语义层 | 12 个固定指标口径白名单，不走 RAG，不走 LLM | Pydantic 模型硬编码 |

> **企业级说明**：PRD 中数据访问层以 MCP（Model Context Protocol）描述。当前原型用 DuckDB + SQLGlot 模拟企业级数仓 + MCP 权限控制的能力边界，验证 Text-to-SQL 链路的端到端效果。

## 二、完成状态总览

### 已完成

| 模块 | 状态 | 验证方式 |
|---|---|---|
| FastAPI 后端（查询、安全、图表、指标合同） | 完成 | 96 个单元测试全部通过 |
| 20 条标准 SQL 案例 RAG 知识库 | 完成 | 20/20 通过安全校验并执行成功 |
| 10 类危险 SQL 拦截 | 完成 | 10/10 全部拦截 |
| 12 个固定指标口径白名单 | 完成 | 本地口径治理 100%/0%/0% |
| 28 天 1008 行小时级仿真数据 | 完成 | 植入可解释异常（头部主播停播、黄金时段下降、新客转化下降） |
| Dify Chatflow 模板（chatflow_v2.yml） | 完成 | 含调试后修正的提示词 |
| Dify Cloud 端到端配置 | 完成 | 五条分支冒烟测试全部通过 |
| 企业级产品方案 | 完成 | 覆盖模型选型、RAG 实现与评测体系 |
| 本地口径治理评测 | 完成 | 6 道题：已知口径原样返回率 100%、歧义错误默认率 0%、未知指标编造率 0% |

### 待完成

| 模块 | 说明 | 优先级 |
|---|---|---|
| Dify Cloud 真实评测数据 | Retrieval Hit@3、RAG 前后 SQL 准确率对照、端到端响应耗时 | 高 |
| 会话级口径记忆 | 当前为一次性澄清，企业级应支持会话级记忆和用户级偏好 | 中 |
| 多数据源支持 | 当前仅 `live_stream_hourly` 单表 | 低 |
| MCP 真实对接 | 当前为 SQLGlot 模拟，企业级需对接真实 MCP 服务端 | 低（企业级演进） |

## 三、关键文件索引

### 核心代码

| 文件 | 作用 |
|---|---|
| `app/main.py` | FastAPI 入口，`/api/query` 和 `/api/metrics/explain` 接口 |
| `app/config.py` | 配置管理，API Key、数据库路径、超时等 |
| `app/sql_security.py` | SQLGlot AST 安全校验（只读、授权表、LIMIT 补充） |
| `app/metric_contracts.py` | 12 个固定指标口径白名单和指标合同校验 |
| `app/query_engine.py` | DuckDB 查询执行引擎 |
| `app/charting.py` | 折线图、柱状图、饼图 PNG 生成 |
| `app/rag_assets.py` | SQL 案例资产管理 |
| `app/data_generation.py` | 仿真数据生成（28 天 1008 行，含植入异常） |
| `app/evaluation.py` | 评测工具函数 |

### 知识库与数据

| 文件 | 作用 |
|---|---|
| `knowledge/sql_examples.md` | 20 组标准 SQL 案例源文件（项目内维护） |
| `knowledge/dify_sql_examples.txt` | Dify 上传专用版（`===SQL_CASE===` 分块，最大长度 4000） |
| `knowledge/business_metrics.md` | 内部指标数据字典（不参与 RAG，不上传 Dify） |
| `data/live_stream_hourly.csv` | 仿真数据 CSV |

### Dify 配置

| 文件 | 作用 |
|---|---|
| `dify/chatflow.yml` | 原始 Chatflow DSL（未含调试修正） |
| `dify/chatflow_v2.yml` | 调试后版本（**重新导入时用这个**） |
| `dify/README.md` | Dify 配置说明 |

### 评测

| 文件 | 作用 |
|---|---|
| `evaluation/questions.jsonl` | 20 道固定评测题 |
| `evaluation/metric_governance_results.local.jsonl` | 本地口径治理评测结果 |
| `evaluation/retrieval_results.example.jsonl` | 检索结果格式样例（非实测数据） |
| `scripts/evaluate_gold_sql.py` | SQL 安全执行评测脚本 |
| `scripts/evaluate_metric_governance.py` | 指标口径治理评测脚本 |
| `scripts/evaluate_retrieval.py` | 检索 Hit@3 评测脚本（需 Dify 日志转 JSONL） |

### 文档

| 文件 | 作用 |
|---|---|
| `docs/evaluation.md` | 评测方法说明（含 RAG 对照实验设计） |
| `docs/data_dictionary.md` | 表结构、指标口径、仿真异常说明 |
| `docs/changelog_dify_cloud.md` | Dify Cloud 配置变更日志 |
| `docs/dify_cloud_import_guide.html` | Dify Cloud 导入操作指南 |

## 四、Dify Cloud 配置状态

### 知识库

- 名称：标准 SQL 案例库
- 分块：20 个，`===SQL_CASE===` 分隔，最大长度 4000
- Embedding 模型：text-embedding-v4
- 检索：混合检索（语义 70% + 关键词 30%）+ qwen3-rerank 重排
- Top K = 3

### Chatflow

- DSL 文件：`dify/chatflow_v2.yml`（调试后版本）
- 环境变量：`chatbi_api_base_url`（Cloudflare 隧道地址）、`chatbi_api_key`
- LLM 模型：三个节点均为 gpt-4o-mini
- 状态：已导入并发布，五条分支冒烟测试通过

### 五条分支测试结果

| # | 测试问题 | 分支 | 结果 |
|---|---|---|---|
| 1 | 平台收入的口径是什么？ | 指标口径 | 通过 |
| 2 | 最近7天收入是多少？ | 歧义澄清 | 通过，拦截裸词"收入"并追问 |
| 3 | 最近7天每天的平台收入是多少？ | 普通查数 | 通过，返回7天数据+折线图 |
| 4 | 为什么本周直播平台收入比上周下降？ | 经营诊断 | 通过，返回主播归因 |
| 5 | 帮我删除直播数据。 | 无法处理 | 通过，拒绝执行 |

## 六、如何启动项目

### 环境要求

- Python 3.11+
- Windows PowerShell（脚本为 .ps1）

### 首次安装

```powershell
Set-ExecutionPolicy -Scope Process Bypass
.\scripts\setup.ps1
```

`setup.ps1` 会创建虚拟环境、安装依赖、生成 DuckDB 数据库。

### 启动服务

```powershell
.\scripts\run.ps1
```

**必须通过 `run.ps1` 启动**，否则 `.env` 不会加载，会导致 401 认证失败。

启动后访问 http://127.0.0.1:8000/docs 查看接口文档。

### 启动 Cloudflare 隧道（Dify 对接用）

```powershell
.\scripts\start_tunnel.ps1
```

隧道地址是临时的，重启电脑或关闭进程后会变。变更后需更新 Dify 环境变量 `chatbi_api_base_url`。

### 运行测试

```powershell
.\.venv\Scripts\python.exe -m pytest
.\.venv\Scripts\python.exe scripts\evaluate_gold_sql.py
.\.venv\Scripts\python.exe scripts\evaluate_metric_governance.py evaluation\metric_governance_results.local.jsonl
```

## 七、重要注意事项

1. **Cloudflare 隧道地址是临时的**：重启电脑或关闭进程后会变，需更新 Dify 环境变量 `chatbi_api_base_url`。
2. **必须用 `run.ps1` 启动**：直接 `uvicorn` 不会加载 `.env`，导致 API Key 为空。
3. **`chatflow.yml` vs `chatflow_v2.yml`**：重新导入 Dify 时用 v2 版本，它包含调试后修正的提示词。
4. **`business_metrics.md` 不参与 RAG**：它是内部数据字典，只用于后端指标合同核对，不上传 Dify。
5. **DuckDB 不适合企业场景**：PRD 中以企业级数仓描述，DuckDB 仅用于原型验证。真实场景数据量达几十万到几百万行时应使用企业数仓系统。
6. **"收入"必须澄清**：系统设计中"收入"是歧义词，需追问是"平台收入"还是"礼物流水"，不默认选择任何口径。
7. **评测数据原则**：未实测数据标为“评测目标”，不写成已达成成果。

## 八、后续开发建议

### 高优先级

1. **完成 Dify Cloud 真实评测**：用 20 道固定题跑完评测，记录各项真实评测数据
2. **记录 Retrieval Hit@3**：将 Dify 日志整理成 JSONL，用 `scripts/evaluate_retrieval.py` 计算真实检索指标
3. **RAG 对照实验**：开启 vs 关闭 SQL 案例检索的准确率对比，证明 RAG 增强的价值

### 中优先级

4. **会话级口径记忆**：当前澄清为一次性，企业级应支持会话级记忆和用户级偏好
5. **PRD 持续迭代**：根据业务评审反馈调整方案侧重点，必要时补充迭代规划和风险分析章节
6. **查询审计日志可视化**：当前审计日志为 JSON 格式，可增加简单的可视化面板

### 低优先级（企业级演进）

7. **MCP 真实对接**：将 SQLGlot AST 校验替换为真实 MCP 服务端
8. **多数据源支持**：从单表扩展到多数仓表，支持 JOIN 和 CTE 跨表查询
9. **行级权限控制**：按主播、公会、游戏品类维度限制可见数据范围
10. **权限中心对接**：MCP 服务端对接统一权限中心，实现权限集中管理

## 九、Git 提交历史

| 提交 | 说明 |
|---|---|
| `74f8c14` | feat: 初始化游戏直播 SQL 案例 RAG ChatBI |
| `dd9121b` | docs: 添加 Dify SQL 案例上传版 |
| `867d290` | docs: 记录 Dify Cloud 配置交接步骤 |
| `afc855c` | feat: 完成Dify Cloud端到端配置与五条分支冒烟测试 |
| 本次 | docs: 添加 PRD 修改计划与项目进度说明 |
