# 游戏直播业务指标字典

> 本文件是数据负责人维护的内部指标字典，不上传 Dify，不参与 RAG。

它记录 12 个已审核指标的定义、公式和使用限制，供数据负责人和后端指标合同维护时核对。它不是给大模型检索的知识库；指标解释由 `/api/metrics/explain` 返回固定内容。

<!-- chunk
id: METRIC-001
metric: gift_gmv
aliases: [礼物流水, 流水, GMV]
table: live_stream_hourly
version: "1.0"
-->
# 礼物流水（Gift GMV）
## 定义
用户在直播间赠送礼物所对应的支付金额总和，反映直播交易规模，不等于平台最终收入。
## 计算公式
`SUM(gift_gmv)`
## 可用维度
日期、小时、主播、公会、游戏品类、活动标记。
## 时间口径
按`stat_date`统计；跨天直播按礼物发生日期归属。
## 注意事项
不得与平台收入混用。礼物流水未扣除主播、公会等分成。

<!-- chunk
id: METRIC-002
metric: platform_revenue
aliases: [平台收入]
table: live_stream_hourly
version: "1.0"
-->
# 平台收入（Platform Revenue）
## 定义
礼物流水按照平台分成比例计算后的平台侧收入，是本项目经营诊断的核心结果指标。
## 计算公式
`SUM(platform_revenue)`；仿真数据中约为礼物流水的52%。
## 可用维度
日期、小时、主播、公会、游戏品类、活动标记。
## 时间口径
按`stat_date`统计，周环比使用数据最大日期向前滚动7天。
## 注意事项
只有用户明确选择“平台收入”时才使用`platform_revenue`。用户只说“收入”时，必须追问是“平台收入”还是“礼物流水”；用户明确说“流水”时使用`gift_gmv`。

<!-- chunk
id: METRIC-003
metric: exposure_uv
aliases: [曝光人数, 推荐曝光, 曝光UV]
table: live_stream_hourly
version: "1.0"
-->
# 曝光人数（Exposure UV）
## 定义
直播卡片或直播间入口被展示给用户的去重人数，是直播漏斗的最上游指标。
## 计算公式
`SUM(exposure_uv)`
## 可用维度
日期、小时、主播、游戏品类。
## 时间口径
小时级去重后汇总，跨小时相加代表曝光人次近似值。
## 注意事项
曝光下降可能由推荐流量、开播状态或活动资源变化造成，不能直接等同于内容质量下降。

<!-- chunk
id: METRIC-004
metric: viewer_uv
aliases: [观看人数, 进房人数, 观众UV]
table: live_stream_hourly
version: "1.0"
-->
# 观看人数（Viewer UV）
## 定义
实际进入直播间并产生观看行为的去重人数。
## 计算公式
`SUM(viewer_uv)`
## 可用维度
日期、小时、主播、游戏品类。
## 时间口径
小时级去重后汇总。
## 注意事项
与曝光人数结合计算进房率；单独增长不代表付费质量提升。

<!-- chunk
id: METRIC-005
metric: payer_uv
aliases: [付费人数, 付费用户数, 付费UV]
table: live_stream_hourly
version: "1.0"
-->
# 付费人数（Payer UV）
## 定义
在直播间至少完成一次礼物付费的去重用户数。
## 计算公式
`SUM(payer_uv)`
## 可用维度
日期、小时、主播、游戏品类、新老用户。
## 时间口径
小时级去重后汇总。
## 注意事项
分析下降时应同时拆解观看人数、付费率和ARPPU。

<!-- chunk
id: METRIC-006
metric: enter_rate
aliases: [进房率, 曝光观看转化率, 点击率]
table: live_stream_hourly
version: "1.0"
-->
# 进房率（Enter Rate）
## 定义
曝光用户中进入直播间观看的比例，衡量直播封面、标题和推荐人群的吸引力。
## 计算公式
`SUM(viewer_uv) / NULLIF(SUM(exposure_uv), 0)`
## 可用维度
日期、小时、主播、游戏品类。
## 时间口径
先汇总分子分母再相除，不允许直接平均小时级比率。
## 注意事项
必须处理曝光为0的情况；SQL使用`NULLIF`避免除零。

<!-- chunk
id: METRIC-007
metric: pay_rate
aliases: [付费率, 观看付费转化率, 付费转化]
table: live_stream_hourly
version: "1.0"
-->
# 付费率（Pay Rate）
## 定义
观看用户中产生礼物付费的比例，衡量直播内容和互动对付费的转化能力。
## 计算公式
`SUM(payer_uv) / NULLIF(SUM(viewer_uv), 0)`
## 可用维度
日期、小时、主播、游戏品类、新老用户。
## 时间口径
先汇总付费人数和观看人数再相除。
## 注意事项
付费率变化必须结合流量结构和ARPPU判断，不宜单独归因。

<!-- chunk
id: METRIC-008
metric: arppu
aliases: [ARPPU, 付费用户人均流水, 客单价]
table: live_stream_hourly
version: "1.0"
-->
# ARPPU
## 定义
每位付费用户贡献的平均礼物流水，用于判断付费深度。
## 计算公式
`SUM(gift_gmv) / NULLIF(SUM(payer_uv), 0)`
## 可用维度
日期、小时、主播、游戏品类。
## 时间口径
先汇总流水和付费人数再相除。
## 注意事项
本项目ARPPU基于礼物流水，不是平台收入除以付费人数。

<!-- chunk
id: METRIC-009
metric: avg_watch_minutes
aliases: [平均观看时长, 人均观看时长, 停留时长]
table: live_stream_hourly
version: "1.0"
-->
# 平均观看时长（分钟）
## 定义
观看用户平均产生的观看分钟数，反映内容留存和直播吸引力。
## 计算公式
`SUM(watch_minutes) / NULLIF(SUM(viewer_uv), 0)`
## 可用维度
日期、小时、主播、游戏品类。
## 时间口径
先汇总观看分钟和观看人数再相除。
## 注意事项
观看时长提高不一定带来付费提升，需要与付费率联合观察。

<!-- chunk
id: METRIC-010
metric: new_viewer_uv
aliases: [新观众, 新用户观看人数, 新增观众]
table: live_stream_hourly
version: "1.0"
-->
# 新观众人数
## 定义
首次或在业务定义观察窗口内首次进入直播间的观看用户数。
## 计算公式
`SUM(new_viewer_uv)`
## 可用维度
日期、小时、主播、游戏品类。
## 时间口径
本原型使用仿真字段直接汇总。
## 注意事项
新观众增长应进一步观察新用户付费率，避免只有低质量流量。

<!-- chunk
id: METRIC-011
metric: new_pay_rate
aliases: [新用户付费率, 新客付费率, 新观众转化]
table: live_stream_hourly
version: "1.0"
-->
# 新用户付费率
## 定义
新观众中完成礼物付费的比例，用于判断新流量的变现质量。
## 计算公式
`SUM(new_payer_uv) / NULLIF(SUM(new_viewer_uv), 0)`
## 可用维度
日期、小时、主播、游戏品类。
## 时间口径
先汇总新付费人数和新观众人数再相除。
## 注意事项
本周和平精英品类被植入新用户付费率下降异常，是诊断演示的一个证据点。

<!-- chunk
id: METRIC-012
metric: returning_pay_rate
aliases: [老用户付费率, 回访用户付费率, 老客转化]
table: live_stream_hourly
version: "1.0"
-->
# 老用户付费率
## 定义
回访观众中完成礼物付费的比例，反映稳定用户群的变现能力。
## 计算公式
`SUM(returning_payer_uv) / NULLIF(SUM(returning_viewer_uv), 0)`
## 可用维度
日期、小时、主播、游戏品类。
## 时间口径
先汇总老用户付费人数和老观众人数再相除。
## 注意事项
与新用户付费率对比可区分流量质量问题和存量用户运营问题。
