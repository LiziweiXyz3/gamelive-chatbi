# 数据字典与指标口径

> 本文件是数据负责人维护的内部指标字典，不上传 Dify，不参与 RAG。

## 数据范围

- 数据集：完全仿真的游戏直播小时级经营数据。
- 默认天数：28 天。
- 数据粒度：日期 × 小时 × 主播。
- 主播数：6。
- 直播时段：18–23 点。
- 默认总行数：28 × 6 × 6 = 1008 行。
- 默认数据截止日：2026-07-20；可通过初始化脚本的 `--as-of-date` 修改。

## 表：`live_stream_hourly`

| 字段 | 类型 | 解释 |
|---|---|---|
| `stat_date` | DATE | 统计日期 |
| `hour` | INTEGER | 小时，当前仿真范围为 18–23 |
| `anchor_id` | VARCHAR | 主播 ID |
| `anchor_name` | VARCHAR | 主播名称 |
| `guild_name` | VARCHAR | 公会名称 |
| `game_category` | VARCHAR | 游戏品类 |
| `is_campaign` | BOOLEAN | 当天是否有模拟运营活动 |
| `exposure_uv` | INTEGER | 当前小时、主播粒度的曝光人数 |
| `viewer_uv` | INTEGER | 当前小时、主播粒度的观看人数 |
| `payer_uv` | INTEGER | 当前小时、主播粒度的付费人数 |
| `new_viewer_uv` | INTEGER | 新观看人数 |
| `returning_viewer_uv` | INTEGER | 老观看人数 |
| `new_payer_uv` | INTEGER | 新付费人数 |
| `returning_payer_uv` | INTEGER | 老付费人数 |
| `watch_minutes` | DOUBLE | 总观看分钟数 |
| `gift_gmv` | DOUBLE | 礼物流水，单位元 |
| `platform_revenue` | DOUBLE | 平台收入，单位元 |

## 核心指标

| 指标 | 公式 | 关键说明 |
|---|---|---|
| 礼物流水 | `SUM(gift_gmv)` | 用户消费金额，不等于平台实际收入 |
| 平台收入 | `SUM(platform_revenue)` | 用户明确选择“平台收入”时使用；只说“收入”必须在平台收入与礼物流水之间澄清 |
| 曝光人数 | `SUM(exposure_uv)` | 仿真表是小时级 UV；跨小时汇总表示“汇总人次”，真实项目应使用可去重用户明细或预聚合口径 |
| 观看人数 | `SUM(viewer_uv)` | 同样需要注意跨小时重复用户 |
| 付费人数 | `SUM(payer_uv)` | 同样需要注意跨小时重复用户 |
| 进房率 | `SUM(viewer_uv) / SUM(exposure_uv)` | 先汇总分子分母，不能直接平均行级比率 |
| 付费率 | `SUM(payer_uv) / SUM(viewer_uv)` | 分母是观看人数 |
| ARPPU | `SUM(gift_gmv) / SUM(payer_uv)` | 使用流水，不使用平台收入 |
| 平均观看时长 | `SUM(watch_minutes) / SUM(viewer_uv)` | 单位分钟 |
| 新观看人数 | `SUM(new_viewer_uv)` | 新老用户定义在仿真中已经预先完成 |
| 新用户付费率 | `SUM(new_payer_uv) / SUM(new_viewer_uv)` | 新流量变现质量 |
| 老用户付费率 | `SUM(returning_payer_uv) / SUM(returning_viewer_uv)` | 存量用户变现稳定性 |

完整的内部指标字典见 [`../knowledge/business_metrics.md`](../knowledge/business_metrics.md)。该文件用于人工维护和后端指标合同核对，不是知识库上传材料。

## 可解释异常

最近 7 天被主动植入以下变化：

1. 主播 A001“星河”的曝光系数变为正常值的 16%，模拟停播或大幅减少开播。
2. 20–22 点曝光系数乘以 0.78，模拟黄金时段推荐流量下降。
3. “和平精英”的新用户付费率系数乘以 0.62，模拟新客变现质量下降。

固定种子下，这些规则共同造成平台收入周环比下降，并让诊断结果具有可验证的标准答案。

## 时间口径

- “本周”：以表内最大日期为截止日的最近 7 天。
- “上周”：本周之前连续 7 天。
- 这是滚动 7 天口径，不是自然周。
- SQL 统一使用 `MAX(stat_date)`，避免演示数据随当前系统日期过期。
