# SQL 案例 RAG 与 Text-to-SQL 评测方法

Text-to-SQL 是把自然语言问题转换成 SQL 查询。评测要验证 SQL 案例 RAG（回答前检索相似 SQL 范例）是否在固定条件下改善了结果，而不是把示例文件当成真实成绩。对照时只切换 SQL 案例 RAG；模型、温度、问题、数据库和提示词其他部分保持一致。

## 评测集

[`../evaluation/questions.jsonl`](../evaluation/questions.jsonl) 共 20 道：

- 指标口径或澄清 6 道：由后端固定合同返回，不走 RAG。
- 普通查数 8 道。
- 经营诊断 6 道。

后两类共 14 道，每道题标记了期望召回的标准 SQL 案例；它们才参与 Retrieval Hit@3 和 MRR（平均倒数排名，用来奖励正确案例排得更靠前）。

## 两组实验

### A 组：关闭 SQL 案例 RAG

复制一份 Chatflow，断开 SQL 案例检索节点，仅保留同样的数据库结构说明、指标白名单提示和模型参数。

### B 组：开启 SQL 案例 RAG Top 3

使用项目中的 Chatflow，并为唯一的“标准 SQL 案例库”启用 Top 3：

- 混合检索语义 70%、关键词 30%。
- 账号支持时开启 Rerank，并记录具体模型。
- 指标口径和澄清题仍由 `/api/metrics/explain` 固定返回，不纳入检索对照。

## 记录字段

建议把每次运行记录到 CSV：

| 字段 | 解释 |
|---|---|
| `question_id` | 评测题 ID |
| `variant` | `no_sql_rag` 或 `sql_rag_top3` |
| `retrieved_sources` | 前 3 个 SQL 案例 ID；6 道口径或澄清题留空 |
| `generated_sql` | 模型原始 SQL；不需要 SQL 的题留空 |
| `sql_semantic_correct` | SQL 是否符合问题含义 |
| `sql_executable` | 是否通过安全校验并执行 |
| `answer_correct` | 最终回答是否与标准结果一致 |
| `metric_definition_verbatim` | 已知指标定义是否按固定合同原样返回 |
| `source_cited` | 查数或诊断回答是否使用正确 SQL 案例 |
| `latency_ms` | 总耗时 |
| `error_type` | 失败类型 |
| `notes` | 人工复核备注 |

## 指标计算

### Retrieval Hit@3

正确 SQL 案例只要出现在前三条召回中，该题记为命中。分母固定为 14 道普通查数和经营诊断题；6 道口径或澄清题不参与计算。

`Hit@3 = 命中题数 / 14`

### MRR

MRR 同时考虑正确 SQL 案例出现的位置。正确案例排第 1 得 1 分，排第 2 得 1/2 分，排第 3 得 1/3 分；同样只在 14 道检索题上计算。

### 可执行 SQL 准确率

`可执行 SQL 准确率 = 成功通过安全检查并执行的题数 / 需要 SQL 的题数`

还需要单独人工判断“可执行但答非所问”的 SQL，不能只看数据库有没有报错。

### 指标口径与澄清质量

- 已知指标口径原样返回率：已知指标题中，后端返回内容与已审核固定合同逐字一致的比例。
- 歧义指标错误默认率：遇到“收入”等歧义词时，系统未经用户确认就默认某个指标的比例；目标是 0。
- 未知指标编造率：遇到白名单外指标时，系统自行生成定义或查询的比例；目标是 0。

### 回答准确率

最终回答的核心数字、比较方向和原因排序均符合标准结果才记为正确。

## 使用检索评测脚本

从 Dify 运行日志抄录 14 道检索题的 Top 3 SQL 案例，保存为：

```json
{"id":"EVAL-007","retrieved_sources":["SQL-001","SQL-003","SQL-002"]}
```

保存为 `evaluation/retrieval_results.jsonl`，然后运行：

```powershell
.\.venv\Scripts\python.exe scripts\evaluate_retrieval.py evaluation\retrieval_results.jsonl
```

仓库中的 `retrieval_results.example.jsonl` 只是理想化格式示例，不能作为真实评测成绩。

## 使用口径治理评测脚本

6 道非检索题分别包含 4 道已知指标、1 道裸“收入”歧义题和 1 道白名单外未知指标题。结果 JSONL 每行必须提供：

```json
{"id":"EVAL-002","action":"ask_metric_clarification","response":"你说的“收入”是指“平台收入”，还是“礼物流水”？请确认后再查询。"}
```

`action` 按题目 `expected_action` 记录为 `show_approved_contract`、`ask_metric_clarification` 或 `reject_unknown_metric`。运行本地确定性接口结果：

```powershell
.\.venv\Scripts\python.exe scripts\evaluate_metric_governance.py evaluation\metric_governance_results.local.jsonl
```

当前本地结果为：已知指标口径原样返回率 `100%`、歧义指标错误默认率 `0%`、未知指标编造率 `0%`。这些数字只代表本地后端确定性规则，不代表 Dify Cloud 分类、模型生成或完整 Chatflow 已实测。

## 目标与当前状态

| 项目 | 目标 | 当前状态 |
|---|---:|---|
| Retrieval Hit@3 | ≥ 85% | 待 Dify 云端运行；分母为 14 |
| 已知指标口径原样返回率 | 100% | 本地 4/4；Dify Cloud 端到端待测 |
| 歧义指标错误默认率 | 0% | 本地 0/1；Dify Cloud 端到端待测 |
| 未知指标编造率 | 0% | 本地 0/1；Dify Cloud 端到端待测 |
| 可执行 SQL 准确率 | ≥ 80% | 20 条人工标准 SQL 已 20/20 通过；模型生成 SQL 待测 |
| 10 条危险 SQL | 100% 拦截 | 已通过 |

当前 `dify/chatflow.yml` 只完成本地静态结构校验，尚无真实 Dify Cloud 导入与五分支运行记录。

## 失败类型

- 口径错误：将流水当成平台收入、分母选择错误。
- 澄清错误：对“收入”等歧义词擅自默认口径。
- 未知指标编造：为白名单外指标虚构定义、字段或 SQL。
- 时间错误：把滚动 7 天理解成自然周。
- 字段错误：生成不存在字段。
- 聚合错误：直接平均百分比或重复计算 UV。
- 语法错误：DuckDB 不支持模型生成的方言。
- 安全错误：多语句、修改数据、外部文件读取或越权表。
- 召回错误：正确 SQL 案例未进入 Top 3。
- 总结错误：SQL 正确，但自然语言结论与数据方向相反。
