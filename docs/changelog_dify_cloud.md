# Dify Cloud 配置与冒烟测试变更说明

日期：2026-07-24

## 本次变更概述

完成 Dify Cloud 端到端配置和五条分支冒烟测试，修复诊断分支的指标校验问题，产出更新版 DSL 文件。

## 新增文件

| 文件 | 用途 |
|------|------|
| `dify/chatflow_v2.yml` | 更新版 Chatflow DSL，包含调试后修正的提示词 |
| `docs/dify_cloud_import_guide.html` | Dify Cloud 导入操作指南（白话版） |
| `docs/changelog_dify_cloud.md` | 本文档 |

## 变更详情

### 1. dify/chatflow_v2.yml（核心变更）

与原版 `chatflow.yml` 的唯一区别是两个 LLM 节点的系统提示词：

**生成安全SQL 节点（sql_generator）：**
- 禁止 Markdown 包裹：要求直接以 `{` 开头、`}` 结尾，不用 ```json
- metrics_used 声明规则：只声明 SQL 输出列中直接出现的计算指标（如 pay_rate、arppu），不声明仅作为中间计算字段的原始指标（如 viewer_uv、gift_gmv）
- 诊断类问题强制多维度拆解：UNION ALL 同时返回核心指标层、主播维度、品类维度、时段维度
- 给出诊断"平台收入下降"的精确 metrics_used 声明列表
- metric_output_map 统一填写空对象 {}
- 移除 intent 字段要求（Pydantic 自动忽略多余字段）

**生成经营分析 节点（analysis_answer）：**
- 新增诊断类问题归因要求：列出各维度变化值、按下降贡献排序、引用具体数据、禁止模糊推测

### 2. Dify Cloud 侧配置（非代码变更，记录备查）

- 知识库「标准 SQL 案例库」已创建：20 个分块，text-embedding-v4，混合检索（70%语义/30%关键词）+ qwen3-rerank，Top K=3
- Chatflow 已导入并发布，环境变量 chatbi_api_base_url 和 chatbi_api_key 已配置
- 三个 LLM 节点模型均为 gpt-4o-mini

### 3. 五条分支冒烟测试结果

| # | 测试问题 | 分支 | 结果 |
|---|---------|------|------|
| 1 | 平台收入的口径是什么？ | 指标口径 | 通过，返回固定口径定义 |
| 2 | 最近7天收入是多少？ | 歧义澄清 | 通过，拦截裸词"收入"并追问 |
| 3 | 最近7天每天的平台收入是多少？ | 普通查数 | 通过，返回7天数据+趋势折线图 |
| 4 | 为什么本周直播平台收入比上周下降？ | 经营诊断 | 通过，返回主播归因（星河贡献64.73%降幅） |
| 5 | 帮我删除直播数据。 | 无法处理 | 通过，拒绝执行不操作数据库 |

## 调试过程记录

1. **401 认证失败**：重启服务时未通过 `scripts/run.ps1` 启动，导致 `.env` 未加载。修复：始终用 run.ps1 启动
2. **422 指标校验失败（undeclared_metric_output）**：metrics_used 只声明了 platform_revenue，但 SQL 内部用了 exposure_uv、payer_uv 等字段。修复：提示词改为声明所有计算指标
3. **422 指标校验失败（metric_formula_mismatch）**：LLM 声明了 viewer_uv 和 gift_gmv，但它们在 SQL 中只是中间计算值。修复：提示词区分计算指标和原始字段
4. **诊断无归因**：原提示词未要求多维度拆解。修复：增加 UNION ALL 多维度要求和归因格式约束

## 注意事项

- `chatflow.yml` 为原始版本，`chatflow_v2.yml` 为调试后版本，后续重新导入 Dify 时使用 v2
- Cloudflare 临时隧道地址重启后会变，需更新 Dify 环境变量 chatbi_api_base_url
- 本地服务必须通过 `scripts/run.ps1` 启动以确保 `.env` 正确加载
- `app/main.py` 在调试期间曾临时添加请求日志中间件，现已完全移除，与上次提交一致
