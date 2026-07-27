# Dify 正式版 DSL 归档

将 Dify 已发布应用导出的 `.yml` / `.yaml` 文件保存到此目录。

建议文件名：

`chatbi-chatflow-published-YYYYMMDD-HHmm.dsl.yml`

导出入口：Dify 工作流左上角应用名称 → **导出 DSL**。

归档后应校验：

- 文件能被正常打开，且不是空文件；
- 工作流包含“问题分类”“SQL案例RAG”“生成安全SQL”“查询ChatBI API”等当前正式节点；
- 不提交任何 API Key、环境变量真实值或数据库凭据。

## 已归档版本

| 导出时间 | 文件 | 校验结果 |
| --- | --- | --- |
| 2026-07-27 14:36 | `chatbi-chatflow-published-20260727-1436.dsl.yml` | YAML 可解析；12 个节点；未导出 `chatbi_api_key` 的真实值 |
