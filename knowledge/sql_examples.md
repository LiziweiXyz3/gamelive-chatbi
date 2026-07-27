# 游戏直播标准SQL案例库

每个案例是一个独立RAG分段。SQL方言为DuckDB，只允许查询`live_stream_hourly`。用户只说“收入”时必须先澄清是“平台收入”还是“礼物流水”；本文件中使用`platform_revenue`的案例均在用户问题里明确写“平台收入”。

<!-- chunk
id: SQL-001
question_type: direct_query
metrics: [platform_revenue]
table: live_stream_hourly
version: "1.0"
-->
# 每日平台收入趋势
## 用户问题
最近7天每天的平台收入是多少？
## 分析思路
以数据最大日期为锚点，按日期汇总最近7天的平台收入。
## 标准SQL
```sql
WITH bounds AS (SELECT MAX(stat_date) AS max_date FROM live_stream_hourly)
SELECT stat_date, ROUND(SUM(platform_revenue), 2) AS platform_revenue
FROM live_stream_hourly, bounds
WHERE stat_date BETWEEN max_date - INTERVAL 6 DAY AND max_date
GROUP BY stat_date
ORDER BY stat_date
LIMIT 100
```
## 适用范围
平台收入趋势、平台收入日报趋势；用户只说“收入”时必须先澄清。

<!-- chunk
id: SQL-002
question_type: direct_query
metrics: [gift_gmv]
table: live_stream_hourly
version: "1.0"
-->
# 最近7天礼物流水
## 用户问题
最近7天总流水是多少？
## 分析思路
明确流水使用`gift_gmv`，按最大日期滚动7天汇总。
## 标准SQL
```sql
WITH bounds AS (SELECT MAX(stat_date) AS max_date FROM live_stream_hourly)
SELECT ROUND(SUM(gift_gmv), 2) AS gift_gmv
FROM live_stream_hourly, bounds
WHERE stat_date BETWEEN max_date - INTERVAL 6 DAY AND max_date
LIMIT 100
```
## 适用范围
礼物流水、GMV，不可替换成平台收入。

<!-- chunk
id: SQL-003
question_type: diagnosis
metrics: [platform_revenue]
table: live_stream_hourly
version: "1.0"
-->
# 平台收入周环比
## 用户问题
本周平台收入比上周变化多少？
## 分析思路
按照数据最大日期划分最近7天和此前7天，返回平台收入、差额和变化率。
## 标准SQL
```sql
WITH bounds AS (SELECT MAX(stat_date) AS max_date FROM live_stream_hourly)
SELECT
  ROUND(SUM(CASE WHEN stat_date >= max_date - INTERVAL 6 DAY
    THEN platform_revenue ELSE 0 END), 2) AS current_revenue,
  ROUND(SUM(CASE WHEN stat_date < max_date - INTERVAL 6 DAY
    THEN platform_revenue ELSE 0 END), 2) AS previous_revenue,
  ROUND(
    SUM(CASE WHEN stat_date >= max_date - INTERVAL 6 DAY
      THEN platform_revenue ELSE 0 END)
    - SUM(CASE WHEN stat_date < max_date - INTERVAL 6 DAY
      THEN platform_revenue ELSE 0 END),
    2
  ) AS revenue_change,
  ROUND((
    SUM(CASE WHEN stat_date >= max_date - INTERVAL 6 DAY
      THEN platform_revenue ELSE 0 END)
    / NULLIF(SUM(CASE WHEN stat_date < max_date - INTERVAL 6 DAY
      THEN platform_revenue ELSE 0 END), 0) - 1
  ) * 100, 2) AS change_pct
FROM live_stream_hourly, bounds
WHERE stat_date BETWEEN max_date - INTERVAL 13 DAY AND max_date
LIMIT 100
```
## 适用范围
滚动周环比，是经营诊断的第一步。

<!-- chunk
id: SQL-004
question_type: direct_query
metrics: [platform_revenue]
table: live_stream_hourly
version: "1.0"
-->
# 主播平台收入排行
## 用户问题
最近7天平台收入最高的主播是谁？
## 分析思路
按主播汇总最近7天平台收入并降序排列。
## 标准SQL
```sql
WITH bounds AS (SELECT MAX(stat_date) AS max_date FROM live_stream_hourly)
SELECT anchor_id, anchor_name, ROUND(SUM(platform_revenue), 2) AS platform_revenue
FROM live_stream_hourly, bounds
WHERE stat_date BETWEEN max_date - INTERVAL 6 DAY AND max_date
GROUP BY anchor_id, anchor_name
ORDER BY platform_revenue DESC
LIMIT 10
```
## 适用范围
主播排行、头部主播识别。

<!-- chunk
id: SQL-005
question_type: diagnosis
metrics: [platform_revenue]
table: live_stream_hourly
version: "1.0"
-->
# 主播平台收入下降贡献
## 用户问题
哪个主播对本周平台收入下降影响最大？
## 分析思路
分别汇总每位主播本周和上周平台收入，以平台收入差额升序定位最大负向贡献。
## 标准SQL
```sql
WITH bounds AS (SELECT MAX(stat_date) AS max_date FROM live_stream_hourly),
anchor_period AS (
  SELECT anchor_id, anchor_name,
    SUM(CASE WHEN stat_date >= max_date - INTERVAL 6 DAY THEN platform_revenue ELSE 0 END) AS current_revenue,
    SUM(CASE WHEN stat_date < max_date - INTERVAL 6 DAY THEN platform_revenue ELSE 0 END) AS previous_revenue
  FROM live_stream_hourly, bounds
  WHERE stat_date BETWEEN max_date - INTERVAL 13 DAY AND max_date
  GROUP BY anchor_id, anchor_name
)
SELECT anchor_id, anchor_name,
  ROUND(current_revenue, 2) AS current_revenue,
  ROUND(previous_revenue, 2) AS previous_revenue,
  ROUND(current_revenue - previous_revenue, 2) AS revenue_change
FROM anchor_period
ORDER BY revenue_change ASC
LIMIT 10
```
## 适用范围
主播归因；差额越负，下降贡献越大。

<!-- chunk
id: SQL-006
question_type: direct_query
metrics: [platform_revenue]
table: live_stream_hourly
version: "1.0"
-->
# 游戏品类平台收入占比
## 用户问题
各游戏品类最近7天的平台收入和占比是多少？
## 分析思路
按品类汇总平台收入，并用窗口函数计算总收入占比。
## 标准SQL
```sql
WITH bounds AS (SELECT MAX(stat_date) AS max_date FROM live_stream_hourly),
game_revenue AS (
  SELECT game_category, SUM(platform_revenue) AS revenue
  FROM live_stream_hourly, bounds
  WHERE stat_date BETWEEN max_date - INTERVAL 6 DAY AND max_date
  GROUP BY game_category
)
SELECT game_category, ROUND(revenue, 2) AS revenue,
  ROUND(revenue / NULLIF(SUM(revenue) OVER (), 0) * 100, 2) AS revenue_share_pct
FROM game_revenue
ORDER BY revenue DESC
LIMIT 100
```
## 适用范围
品类结构、平台收入占比。

<!-- chunk
id: SQL-007
question_type: direct_query
metrics: [platform_revenue]
table: live_stream_hourly
version: "1.0"
-->
# 小时平台收入分布
## 用户问题
一天中哪个时段平台收入最高？
## 分析思路
按小时汇总最近7天平台收入，识别黄金时段。
## 标准SQL
```sql
WITH bounds AS (SELECT MAX(stat_date) AS max_date FROM live_stream_hourly)
SELECT hour, ROUND(SUM(platform_revenue), 2) AS platform_revenue
FROM live_stream_hourly, bounds
WHERE stat_date BETWEEN max_date - INTERVAL 6 DAY AND max_date
GROUP BY hour
ORDER BY platform_revenue DESC
LIMIT 24
```
## 适用范围
时段运营、排班和推荐资源分析。

<!-- chunk
id: SQL-008
question_type: diagnosis
metrics: [exposure_uv]
table: live_stream_hourly
version: "1.0"
-->
# 黄金时段曝光周环比
## 用户问题
晚间黄金时段曝光人数是否下降？
## 分析思路
对20至22点的曝光人数进行本周和上周对比。
## 标准SQL
```sql
WITH bounds AS (SELECT MAX(stat_date) AS max_date FROM live_stream_hourly)
SELECT
  CASE WHEN stat_date >= max_date - INTERVAL 6 DAY THEN '本周' ELSE '上周' END AS period,
  SUM(exposure_uv) AS exposure_uv
FROM live_stream_hourly, bounds
WHERE stat_date BETWEEN max_date - INTERVAL 13 DAY AND max_date
  AND hour BETWEEN 20 AND 22
GROUP BY period
ORDER BY period
LIMIT 100
```
## 适用范围
推荐流量和黄金时段异常定位。

<!-- chunk
id: SQL-009
question_type: diagnosis
metrics: [exposure_uv, viewer_uv, payer_uv, enter_rate, pay_rate]
table: live_stream_hourly
version: "1.0"
-->
# 直播转化漏斗
## 用户问题
最近7天曝光人数、观看人数、付费人数、进房率和付费率表现如何？
## 分析思路
汇总漏斗各层，并使用汇总后的分子分母计算转化率。
## 标准SQL
```sql
WITH bounds AS (SELECT MAX(stat_date) AS max_date FROM live_stream_hourly)
SELECT SUM(exposure_uv) AS exposure_uv,
  SUM(viewer_uv) AS viewer_uv,
  SUM(payer_uv) AS payer_uv,
  ROUND(SUM(viewer_uv) / NULLIF(SUM(exposure_uv), 0) * 100, 2) AS enter_rate_pct,
  ROUND(SUM(payer_uv) / NULLIF(SUM(viewer_uv), 0) * 100, 2) AS pay_rate_pct
FROM live_stream_hourly, bounds
WHERE stat_date BETWEEN max_date - INTERVAL 6 DAY AND max_date
LIMIT 100
```
## 适用范围
整体漏斗，不允许直接平均行级转化率。

<!-- chunk
id: SQL-010
question_type: direct_query
metrics: [payer_uv]
table: live_stream_hourly
version: "1.0"
-->
# 每日付费人数趋势
## 用户问题
最近7天每天的付费人数是多少？
## 分析思路
按日期汇总付费人数。
## 标准SQL
```sql
WITH bounds AS (SELECT MAX(stat_date) AS max_date FROM live_stream_hourly)
SELECT stat_date, SUM(payer_uv) AS payer_uv
FROM live_stream_hourly, bounds
WHERE stat_date BETWEEN max_date - INTERVAL 6 DAY AND max_date
GROUP BY stat_date
ORDER BY stat_date
LIMIT 100
```
## 适用范围
付费用户规模趋势。

<!-- chunk
id: SQL-011
question_type: direct_query
metrics: [arppu]
table: live_stream_hourly
version: "1.0"
-->
# 主播ARPPU排行
## 用户问题
哪些主播的ARPPU最高？
## 分析思路
使用礼物流水除以付费人数，按主播排序。
## 标准SQL
```sql
WITH bounds AS (SELECT MAX(stat_date) AS max_date FROM live_stream_hourly)
SELECT anchor_name,
  ROUND(SUM(gift_gmv) / NULLIF(SUM(payer_uv), 0), 2) AS arppu
FROM live_stream_hourly, bounds
WHERE stat_date BETWEEN max_date - INTERVAL 6 DAY AND max_date
GROUP BY anchor_name
ORDER BY arppu DESC
LIMIT 10
```
## 适用范围
付费深度、主播客单价比较。

<!-- chunk
id: SQL-012
question_type: direct_query
metrics: [avg_watch_minutes]
table: live_stream_hourly
version: "1.0"
-->
# 主播平均观看时长
## 用户问题
各主播的平均观看时长是多少？
## 分析思路
使用总观看分钟除以观看人数。
## 标准SQL
```sql
WITH bounds AS (SELECT MAX(stat_date) AS max_date FROM live_stream_hourly)
SELECT anchor_name,
  ROUND(SUM(watch_minutes) / NULLIF(SUM(viewer_uv), 0), 2) AS avg_watch_minutes
FROM live_stream_hourly, bounds
WHERE stat_date BETWEEN max_date - INTERVAL 6 DAY AND max_date
GROUP BY anchor_name
ORDER BY avg_watch_minutes DESC
LIMIT 10
```
## 适用范围
内容留存与主播质量分析。

<!-- chunk
id: SQL-013
question_type: diagnosis
metrics: [new_pay_rate]
table: live_stream_hourly
version: "1.0"
-->
# 新用户付费率周环比
## 用户问题
新用户付费率是否下降？
## 分析思路
分别计算本周和上周的新付费人数除以新观众人数。
## 标准SQL
```sql
WITH bounds AS (SELECT MAX(stat_date) AS max_date FROM live_stream_hourly)
SELECT
  CASE WHEN stat_date >= max_date - INTERVAL 6 DAY THEN '本周' ELSE '上周' END AS period,
  ROUND(SUM(new_payer_uv) / NULLIF(SUM(new_viewer_uv), 0) * 100, 2) AS new_pay_rate_pct
FROM live_stream_hourly, bounds
WHERE stat_date BETWEEN max_date - INTERVAL 13 DAY AND max_date
GROUP BY period
ORDER BY period
LIMIT 100
```
## 适用范围
新流量变现质量分析。

<!-- chunk
id: SQL-014
question_type: diagnosis
metrics: [returning_pay_rate]
table: live_stream_hourly
version: "1.0"
-->
# 老用户付费率周环比
## 用户问题
老用户付费率本周有变化吗？
## 分析思路
分别计算本周和上周的老用户付费转化率。
## 标准SQL
```sql
WITH bounds AS (SELECT MAX(stat_date) AS max_date FROM live_stream_hourly)
SELECT
  CASE WHEN stat_date >= max_date - INTERVAL 6 DAY THEN '本周' ELSE '上周' END AS period,
  ROUND(SUM(returning_payer_uv) / NULLIF(SUM(returning_viewer_uv), 0) * 100, 2) AS returning_pay_rate_pct
FROM live_stream_hourly, bounds
WHERE stat_date BETWEEN max_date - INTERVAL 13 DAY AND max_date
GROUP BY period
ORDER BY period
LIMIT 100
```
## 适用范围
存量用户变现稳定性分析。

<!-- chunk
id: SQL-015
question_type: direct_query
metrics: [platform_revenue]
table: live_stream_hourly
version: "1.0"
-->
# 活动与非活动平台收入
## 用户问题
活动日的平台收入表现是否更好？
## 分析思路
按照活动标记分组，比较平均每日平台收入。
## 标准SQL
```sql
SELECT is_campaign,
  ROUND(SUM(platform_revenue), 2) AS platform_revenue,
  ROUND(SUM(platform_revenue) / NULLIF(COUNT(DISTINCT stat_date), 0), 2)
    AS avg_daily_revenue,
  COUNT(DISTINCT stat_date) AS day_count
FROM live_stream_hourly
GROUP BY is_campaign
ORDER BY is_campaign DESC
LIMIT 100
```
## 适用范围
活动效果的描述性比较，不直接证明因果关系。

<!-- chunk
id: SQL-016
question_type: direct_query
metrics: [platform_revenue]
table: live_stream_hourly
version: "1.0"
-->
# 公会平台收入排行
## 用户问题
最近7天各公会平台收入表现如何？
## 分析思路
按公会汇总平台收入并排序。
## 标准SQL
```sql
WITH bounds AS (SELECT MAX(stat_date) AS max_date FROM live_stream_hourly)
SELECT guild_name, ROUND(SUM(platform_revenue), 2) AS platform_revenue
FROM live_stream_hourly, bounds
WHERE stat_date BETWEEN max_date - INTERVAL 6 DAY AND max_date
GROUP BY guild_name
ORDER BY platform_revenue DESC
LIMIT 20
```
## 适用范围
公会经营表现与资源分配。

<!-- chunk
id: SQL-017
question_type: diagnosis
metrics: [platform_revenue]
table: live_stream_hourly
version: "1.0"
-->
# 平台收入下降贡献率
## 用户问题
各主播贡献了多少平台收入下降？
## 分析思路
计算主播平台收入差额，并以全部负向差额为分母得到下降贡献率。
## 标准SQL
```sql
WITH bounds AS (SELECT MAX(stat_date) AS max_date FROM live_stream_hourly),
changes AS (
  SELECT anchor_name,
    SUM(CASE WHEN stat_date >= max_date - INTERVAL 6 DAY
      THEN platform_revenue ELSE 0 END) AS current_revenue,
    SUM(CASE WHEN stat_date < max_date - INTERVAL 6 DAY
      THEN platform_revenue ELSE 0 END) AS previous_revenue,
    SUM(CASE WHEN stat_date >= max_date - INTERVAL 6 DAY
      THEN platform_revenue ELSE 0 END)
    - SUM(CASE WHEN stat_date < max_date - INTERVAL 6 DAY
      THEN platform_revenue ELSE 0 END) AS revenue_change
  FROM live_stream_hourly, bounds
  WHERE stat_date BETWEEN max_date - INTERVAL 13 DAY AND max_date
  GROUP BY anchor_name
)
SELECT anchor_name,
  ROUND(current_revenue, 2) AS current_revenue,
  ROUND(previous_revenue, 2) AS previous_revenue,
  ROUND(revenue_change, 2) AS revenue_change,
  ROUND(ABS(LEAST(revenue_change, 0))
    / NULLIF(SUM(ABS(LEAST(revenue_change, 0))) OVER (), 0) * 100, 2) AS decline_contribution_pct
FROM changes
ORDER BY revenue_change ASC
LIMIT 20
```
## 适用范围
主播归因和下降贡献排序。

<!-- chunk
id: SQL-018
question_type: diagnosis
metrics: [enter_rate, pay_rate]
table: live_stream_hourly
version: "1.0"
-->
# 游戏品类转化漏斗
## 用户问题
哪个游戏品类的转化率最低？
## 分析思路
按游戏品类分别计算进房率和付费率。
## 标准SQL
```sql
WITH bounds AS (SELECT MAX(stat_date) AS max_date FROM live_stream_hourly)
SELECT game_category,
  ROUND(SUM(viewer_uv) / NULLIF(SUM(exposure_uv), 0) * 100, 2) AS enter_rate_pct,
  ROUND(SUM(payer_uv) / NULLIF(SUM(viewer_uv), 0) * 100, 2) AS pay_rate_pct
FROM live_stream_hourly, bounds
WHERE stat_date BETWEEN max_date - INTERVAL 6 DAY AND max_date
GROUP BY game_category
ORDER BY pay_rate_pct ASC
LIMIT 20
```
## 适用范围
品类流量和变现效率比较。

<!-- chunk
id: SQL-019
question_type: diagnosis
metrics: [platform_revenue, exposure_uv, payer_uv, pay_rate, arppu, new_pay_rate]
metric_output_map:
  current_value: [platform_revenue, exposure_uv, payer_uv, pay_rate, arppu, new_pay_rate]
  previous_value: [platform_revenue, exposure_uv, payer_uv, pay_rate, arppu, new_pay_rate]
table: live_stream_hourly
version: "1.0"
-->
# 平台收入下降五层归因
## 用户问题
为什么本周直播平台收入比上周下降？
## 分析思路
使用一条只读SQL同时返回核心指标、主播、游戏品类、黄金时段和新用户转化五层证据，便于诊断节点进行原因排序。
## 标准SQL
```sql
WITH bounds AS (
  SELECT MAX(stat_date) AS max_date FROM live_stream_hourly
),
base AS (
  SELECT h.*, b.max_date
  FROM live_stream_hourly h, bounds b
  WHERE stat_date BETWEEN max_date - INTERVAL 13 DAY AND max_date
),
summary AS (
  SELECT
    SUM(CASE WHEN stat_date >= max_date - INTERVAL 6 DAY THEN platform_revenue ELSE 0 END) AS cur_revenue,
    SUM(CASE WHEN stat_date < max_date - INTERVAL 6 DAY THEN platform_revenue ELSE 0 END) AS pre_revenue,
    SUM(CASE WHEN stat_date >= max_date - INTERVAL 6 DAY THEN exposure_uv ELSE 0 END) AS cur_exposure,
    SUM(CASE WHEN stat_date < max_date - INTERVAL 6 DAY THEN exposure_uv ELSE 0 END) AS pre_exposure,
    SUM(CASE WHEN stat_date >= max_date - INTERVAL 6 DAY THEN viewer_uv ELSE 0 END) AS cur_viewer,
    SUM(CASE WHEN stat_date < max_date - INTERVAL 6 DAY THEN viewer_uv ELSE 0 END) AS pre_viewer,
    SUM(CASE WHEN stat_date >= max_date - INTERVAL 6 DAY THEN payer_uv ELSE 0 END) AS cur_payer,
    SUM(CASE WHEN stat_date < max_date - INTERVAL 6 DAY THEN payer_uv ELSE 0 END) AS pre_payer,
    SUM(CASE WHEN stat_date >= max_date - INTERVAL 6 DAY THEN gift_gmv ELSE 0 END) AS cur_gmv,
    SUM(CASE WHEN stat_date < max_date - INTERVAL 6 DAY THEN gift_gmv ELSE 0 END) AS pre_gmv
  FROM base
),
anchor_change AS (
  SELECT '主播平台收入' AS dimension, anchor_name AS item,
    SUM(CASE WHEN stat_date >= max_date - INTERVAL 6 DAY THEN platform_revenue ELSE 0 END) AS current_value,
    SUM(CASE WHEN stat_date < max_date - INTERVAL 6 DAY THEN platform_revenue ELSE 0 END) AS previous_value
  FROM base GROUP BY anchor_name
),
game_change AS (
  SELECT '游戏平台收入' AS dimension, game_category AS item,
    SUM(CASE WHEN stat_date >= max_date - INTERVAL 6 DAY THEN platform_revenue ELSE 0 END) AS current_value,
    SUM(CASE WHEN stat_date < max_date - INTERVAL 6 DAY THEN platform_revenue ELSE 0 END) AS previous_value
  FROM base GROUP BY game_category
),
prime_exposure AS (
  SELECT '时段曝光' AS dimension, '20-22点' AS item,
    SUM(CASE WHEN stat_date >= max_date - INTERVAL 6 DAY THEN exposure_uv ELSE 0 END) AS current_value,
    SUM(CASE WHEN stat_date < max_date - INTERVAL 6 DAY THEN exposure_uv ELSE 0 END) AS previous_value
  FROM base WHERE hour BETWEEN 20 AND 22
),
game_new_pay AS (
  SELECT '新客付费率' AS dimension, game_category AS item,
    SUM(CASE WHEN stat_date >= max_date - INTERVAL 6 DAY THEN new_payer_uv ELSE 0 END)
      / NULLIF(SUM(CASE WHEN stat_date >= max_date - INTERVAL 6 DAY THEN new_viewer_uv ELSE 0 END), 0) * 100 AS current_value,
    SUM(CASE WHEN stat_date < max_date - INTERVAL 6 DAY THEN new_payer_uv ELSE 0 END)
      / NULLIF(SUM(CASE WHEN stat_date < max_date - INTERVAL 6 DAY THEN new_viewer_uv ELSE 0 END), 0) * 100 AS previous_value
  FROM base GROUP BY game_category
),
drivers AS (
  SELECT '核心指标' AS dimension, '平台收入' AS item, cur_revenue AS current_value, pre_revenue AS previous_value, '元' AS unit FROM summary
  UNION ALL
  SELECT '核心指标', '曝光规模',
    cur_exposure AS current_value, pre_exposure AS previous_value, '汇总人次'
  FROM summary
  UNION ALL
  SELECT '核心指标', '付费人数',
    cur_payer AS current_value, pre_payer AS previous_value, '汇总人次'
  FROM summary
  UNION ALL
  SELECT '核心指标', '付费率',
    cur_payer / NULLIF(cur_viewer, 0) * 100 AS current_value,
    pre_payer / NULLIF(pre_viewer, 0) * 100 AS previous_value, '%'
  FROM summary
  UNION ALL
  SELECT '核心指标', 'ARPPU',
    cur_gmv / NULLIF(cur_payer, 0) AS current_value,
    pre_gmv / NULLIF(pre_payer, 0) AS previous_value, '元'
  FROM summary
  UNION ALL
  SELECT dimension, item, current_value, previous_value, '元' FROM anchor_change
  UNION ALL
  SELECT dimension, item, current_value, previous_value, '元' FROM game_change
  UNION ALL
  SELECT dimension, item, current_value, previous_value, '汇总人次' FROM prime_exposure
  UNION ALL
  SELECT dimension, item, current_value, previous_value, '%' FROM game_new_pay
)
SELECT dimension, item,
  ROUND(current_value, 2) AS current_value,
  ROUND(previous_value, 2) AS previous_value,
  ROUND(current_value - previous_value, 2) AS change_value,
  ROUND((current_value / NULLIF(previous_value, 0) - 1) * 100, 2) AS change_pct,
  unit
FROM drivers
ORDER BY
  CASE dimension WHEN '核心指标' THEN 1 WHEN '主播平台收入' THEN 2 WHEN '游戏平台收入' THEN 3
    WHEN '时段曝光' THEN 4 ELSE 5 END,
  change_pct ASC
LIMIT 100
```
## 适用范围
经营诊断原型；同一次查询覆盖平台收入、主播、游戏、时段和新客转化，结论仍需结合运营事实验证因果。

<!-- chunk
id: SQL-020
question_type: diagnosis
metrics: [new_pay_rate]
table: live_stream_hourly
version: "1.0"
-->
# 游戏品类新用户付费率周环比
## 用户问题
哪个游戏品类的新用户付费率下降最明显？
## 分析思路
按游戏品类计算本周和上周新用户付费率，并比较百分点变化。
## 标准SQL
```sql
WITH bounds AS (SELECT MAX(stat_date) AS max_date FROM live_stream_hourly),
rates AS (
  SELECT game_category,
    SUM(CASE WHEN stat_date >= max_date - INTERVAL 6 DAY THEN new_payer_uv ELSE 0 END)
      / NULLIF(SUM(CASE WHEN stat_date >= max_date - INTERVAL 6 DAY THEN new_viewer_uv ELSE 0 END), 0) * 100 AS current_rate,
    SUM(CASE WHEN stat_date < max_date - INTERVAL 6 DAY THEN new_payer_uv ELSE 0 END)
      / NULLIF(SUM(CASE WHEN stat_date < max_date - INTERVAL 6 DAY THEN new_viewer_uv ELSE 0 END), 0) * 100 AS previous_rate
  FROM live_stream_hourly, bounds
  WHERE stat_date BETWEEN max_date - INTERVAL 13 DAY AND max_date
  GROUP BY game_category
)
SELECT game_category, ROUND(current_rate, 2) AS current_rate_pct,
  ROUND(previous_rate, 2) AS previous_rate_pct,
  ROUND(current_rate - previous_rate, 2) AS rate_change_pct_point
FROM rates
ORDER BY rate_change_pct_point ASC
LIMIT 20
```
## 适用范围
定位新用户变现异常品类。
