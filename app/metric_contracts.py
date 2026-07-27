from __future__ import annotations

from dataclasses import asdict, dataclass
from functools import partial
from itertools import product

from sqlglot import exp, parse_one
from sqlglot.errors import SqlglotError
from sqlglot.lineage import Node, lineage


class MetricContractError(ValueError):
    """模型声明的指标未通过确定性指标口径校验。"""

    def __init__(self, message: str, *, code: str) -> None:
        super().__init__(message)
        self.code = code


@dataclass(frozen=True)
class MetricContract:
    metric: str
    name: str
    aliases: tuple[str, ...]
    field: str
    definition: str
    formula: str
    unit: str
    time_grain_note: str
    required_fields: frozenset[str]
    verification_fields: tuple[str, ...]
    output_expression: str
    allowed_output_wrappers: tuple[str, ...] = ("round",)
    allow_percent_scale: bool = False
    owner: str = "数据负责人"
    version: str = "1.0"

    def public_definition(self) -> dict[str, object]:
        value = asdict(self)
        value.pop("required_fields")
        value.pop("verification_fields")
        value.pop("output_expression")
        value.pop("allowed_output_wrappers")
        value.pop("allow_percent_scale")
        value["aliases"] = list(self.aliases)
        return value


METRIC_CONTRACTS = {
    "gift_gmv": MetricContract(
        "gift_gmv", "礼物流水", ("礼物流水", "流水", "GMV"), "gift_gmv",
        "用户在直播间产生的礼物消费金额。", "SUM(gift_gmv)", "元",
        "按stat_date统计；跨天直播按礼物发生日期归属。",
        frozenset({"gift_gmv"}), ("gift_gmv",), "SUM(gift_gmv)",
    ),
    "platform_revenue": MetricContract(
        "platform_revenue", "平台收入", ("平台收入",), "platform_revenue",
        "平台从礼物流水中获得的收入。", "SUM(platform_revenue)", "元",
        "按stat_date统计，周环比使用数据最大日期向前滚动7天。",
        frozenset({"platform_revenue"}), ("platform_revenue",),
        "SUM(platform_revenue)",
    ),
    "exposure_uv": MetricContract(
        "exposure_uv", "曝光人数", ("曝光人数", "推荐曝光", "曝光UV"), "exposure_uv",
        "直播内容获得曝光的小时级人数汇总。", "SUM(exposure_uv)", "汇总人次",
        "小时级去重后汇总，跨小时相加代表曝光人次近似值。",
        frozenset({"exposure_uv"}), ("exposure_uv",), "SUM(exposure_uv)",
    ),
    "viewer_uv": MetricContract(
        "viewer_uv", "观看人数", ("观看人数", "进房人数", "观众UV"), "viewer_uv",
        "进入直播间观看的小时级人数汇总。", "SUM(viewer_uv)", "汇总人次",
        "小时级去重后汇总。",
        frozenset({"viewer_uv"}), ("viewer_uv",), "SUM(viewer_uv)",
    ),
    "payer_uv": MetricContract(
        "payer_uv", "付费人数", ("付费人数", "付费用户数", "付费UV"), "payer_uv",
        "产生礼物付费行为的小时级人数汇总。", "SUM(payer_uv)", "汇总人次",
        "小时级去重后汇总。",
        frozenset({"payer_uv"}), ("payer_uv",), "SUM(payer_uv)",
    ),
    "enter_rate": MetricContract(
        "enter_rate", "进房率", ("进房率", "曝光观看转化率", "点击率"),
        "SUM(viewer_uv) / NULLIF(SUM(exposure_uv), 0)",
        "观看人数占曝光人数的比例。",
        "SUM(viewer_uv) / NULLIF(SUM(exposure_uv), 0)", "%",
        "先汇总分子分母再相除，不允许直接平均小时级比率。",
        frozenset({"viewer_uv", "exposure_uv"}), ("viewer_uv", "exposure_uv"),
        "SUM(viewer_uv) / NULLIF(SUM(exposure_uv), 0)",
        ("round",), True,
    ),
    "pay_rate": MetricContract(
        "pay_rate", "付费率", ("付费率", "观看付费转化率", "付费转化"),
        "SUM(payer_uv) / NULLIF(SUM(viewer_uv), 0)",
        "付费人数占观看人数的比例。",
        "SUM(payer_uv) / NULLIF(SUM(viewer_uv), 0)", "%",
        "先汇总付费人数和观看人数再相除。",
        frozenset({"payer_uv", "viewer_uv"}), ("payer_uv", "viewer_uv"),
        "SUM(payer_uv) / NULLIF(SUM(viewer_uv), 0)",
        ("round",), True,
    ),
    "arppu": MetricContract(
        "arppu", "ARPPU", ("ARPPU", "付费用户人均流水", "客单价"),
        "SUM(gift_gmv) / NULLIF(SUM(payer_uv), 0)",
        "平均每位付费用户贡献的礼物流水。",
        "SUM(gift_gmv) / NULLIF(SUM(payer_uv), 0)", "元/付费用户",
        "先汇总流水和付费人数再相除。",
        frozenset({"gift_gmv", "payer_uv"}), ("gift_gmv", "payer_uv"),
        "SUM(gift_gmv) / NULLIF(SUM(payer_uv), 0)",
        ("round",), True,
    ),
    "avg_watch_minutes": MetricContract(
        "avg_watch_minutes", "平均观看时长",
        ("平均观看时长", "人均观看时长", "停留时长"),
        "SUM(watch_minutes) / NULLIF(SUM(viewer_uv), 0)",
        "平均每位观看用户贡献的观看分钟数。",
        "SUM(watch_minutes) / NULLIF(SUM(viewer_uv), 0)", "分钟",
        "先汇总观看分钟和观看人数再相除。",
        frozenset({"watch_minutes", "viewer_uv"}), ("watch_minutes", "viewer_uv"),
        "SUM(watch_minutes) / NULLIF(SUM(viewer_uv), 0)",
        ("round",), True,
    ),
    "new_viewer_uv": MetricContract(
        "new_viewer_uv", "新观看人数", ("新观众", "新用户观看人数", "新增观众"),
        "new_viewer_uv", "首次进入统计口径的新观看用户汇总。",
        "SUM(new_viewer_uv)", "汇总人次", "本原型使用仿真字段直接汇总。",
        frozenset({"new_viewer_uv"}), ("new_viewer_uv",), "SUM(new_viewer_uv)",
    ),
    "new_pay_rate": MetricContract(
        "new_pay_rate", "新用户付费率",
        ("新用户付费率", "新客付费率", "新观众转化"),
        "SUM(new_payer_uv) / NULLIF(SUM(new_viewer_uv), 0)",
        "新付费人数占新观看人数的比例。",
        "SUM(new_payer_uv) / NULLIF(SUM(new_viewer_uv), 0)", "%",
        "先汇总新付费人数和新观众人数再相除。",
        frozenset({"new_payer_uv", "new_viewer_uv"}),
        ("new_payer_uv", "new_viewer_uv"),
        "SUM(new_payer_uv) / NULLIF(SUM(new_viewer_uv), 0)",
        ("round",), True,
    ),
    "returning_pay_rate": MetricContract(
        "returning_pay_rate", "老用户付费率",
        ("老用户付费率", "回访用户付费率", "老客转化"),
        "SUM(returning_payer_uv) / NULLIF(SUM(returning_viewer_uv), 0)",
        "老付费人数占老观看人数的比例。",
        "SUM(returning_payer_uv) / NULLIF(SUM(returning_viewer_uv), 0)", "%",
        "先汇总老用户付费人数和老观众人数再相除。",
        frozenset({"returning_payer_uv", "returning_viewer_uv"}),
        ("returning_payer_uv", "returning_viewer_uv"),
        "SUM(returning_payer_uv) / NULLIF(SUM(returning_viewer_uv), 0)",
        ("round",), True,
    ),
}

METRIC_ALIASES = {
    metric: contract.aliases for metric, contract in METRIC_CONTRACTS.items()
}

AMBIGUOUS_TERMS = {
    "收入": ("平台收入", "礼物流水"),
}

METRIC_BUSINESS_EXPLANATIONS = {
    "gift_gmv": (
        "用户在直播间送礼一共花了多少钱。",
        "直播间的整体付费规模是否变大。",
    ),
    "platform_revenue": (
        "平台从直播礼物流水中实际获得了多少收入。",
        "平台的直接变现表现。",
    ),
    "exposure_uv": (
        "有多少人看到了直播内容或推荐入口。",
        "流量供给是否充足。",
    ),
    "viewer_uv": (
        "有多少人进入直播间观看。",
        "曝光能否有效带来进房。",
    ),
    "payer_uv": (
        "有多少观看用户发生了付费。",
        "直播间能吸引到多少付费用户。",
    ),
    "enter_rate": (
        "看到内容的人中，有多大比例进入了直播间。",
        "推荐曝光到观看的转化效率。",
    ),
    "pay_rate": (
        "观看直播的人中，有多大比例发生了付费。",
        "观看用户转化为付费用户的效率。",
    ),
    "arppu": (
        "平均每位付费用户贡献了多少礼物流水。",
        "已付费用户的消费深度。",
    ),
    "avg_watch_minutes": (
        "每位观看用户平均看了多少分钟。",
        "内容对用户的留存和吸引力。",
    ),
    "new_viewer_uv": (
        "有多少新用户进入直播间观看。",
        "拉新流量的规模。",
    ),
    "new_pay_rate": (
        "新观看用户中，有多大比例完成了付费。",
        "新用户的变现效率。",
    ),
    "returning_pay_rate": (
        "老观看用户中，有多大比例完成了付费。",
        "老用户的持续付费能力。",
    ),
}

METRIC_RELATIONSHIPS = {
    frozenset({"pay_rate", "arppu"}): "两者结合看：付费率看有多少观众愿意付费，ARPPU看已付费用户平均付多少；一个看转化广度，一个看消费深度。",
}

_LINEAGE_SCHEMA = {
    "live_stream_hourly": {
        field: "UNKNOWN"
        for field in (
            "stat_date",
            "hour",
            "anchor_id",
            "anchor_name",
            "guild_name",
            "game_category",
            "is_campaign",
            "exposure_uv",
            "viewer_uv",
            "payer_uv",
            "new_viewer_uv",
            "returning_viewer_uv",
            "new_payer_uv",
            "returning_payer_uv",
            "watch_minutes",
            "gift_gmv",
            "platform_revenue",
        )
    }
}

def validate_question_metrics(question: str, metrics_used: list[str]) -> list[str]:
    unknown = [metric for metric in dict.fromkeys(metrics_used) if metric not in METRIC_CONTRACTS]
    if unknown:
        raise MetricContractError(
            f"未知指标：{', '.join(unknown)}，请联系数据负责人确认",
            code="unknown_metric",
        )

    normalized_question = question.casefold()
    matched_metrics = _match_question_metrics(question)

    for term, candidates in AMBIGUOUS_TERMS.items():
        if term.casefold() not in normalized_question:
            continue
        if any(
            term in alias
            for metric in matched_metrics
            for alias in METRIC_ALIASES[metric]
        ):
            continue
        first, second = candidates
        raise MetricContractError(
            f"你说的“{term}”是指“{first}”，还是“{second}”？请确认后再查询。",
            code="ambiguous_metric",
        )

    if not matched_metrics:
        raise MetricContractError(
            "问题包含未收录的指标口径，请联系数据负责人确认后再查询。",
            code="unknown_metric",
        )

    missing_declarations = [
        metric for metric in matched_metrics if metric not in metrics_used
    ]
    if missing_declarations:
        names = "、".join(METRIC_CONTRACTS[metric].name for metric in missing_declarations)
        raise MetricContractError(
            f"问题明确要求的指标未按原口径声明：{names}",
            code="metric_question_mismatch",
        )
    return matched_metrics


def _match_question_metrics(question: str) -> list[str]:
    normalized_question = question.casefold()
    alias_hits: list[tuple[int, int, str]] = []
    for metric, aliases in METRIC_ALIASES.items():
        for alias in aliases:
            normalized_alias = alias.casefold()
            start = normalized_question.find(normalized_alias)
            while start >= 0:
                alias_hits.append((start, start + len(normalized_alias), metric))
                start = normalized_question.find(normalized_alias, start + 1)
    specific_hits = [
        hit
        for hit in alias_hits
        if not any(
            other[0] <= hit[0]
            and other[1] >= hit[1]
            and other[1] - other[0] > hit[1] - hit[0]
            for other in alias_hits
        )
    ]
    return list(dict.fromkeys(metric for _, _, metric in specific_hits))


def validate_metric_contracts(
    metrics_used: list[str],
    sql: str,
    *,
    output_metric_map: dict[str, str | list[str]] | None = None,
) -> list[dict[str, object]]:
    unique_metrics = list(dict.fromkeys(metrics_used))
    unknown = [metric for metric in unique_metrics if metric not in METRIC_CONTRACTS]
    if unknown:
        raise MetricContractError(
            f"未知指标：{', '.join(unknown)}，请联系数据负责人确认",
            code="unknown_metric",
        )

    expression = parse_one(sql, dialect="duckdb")
    top_select = expression if isinstance(expression, exp.Select) else expression.find(exp.Select)
    if top_select is None:
        raise MetricContractError(
            "SQL缺少可验证的输出列",
            code="metric_formula_mismatch",
        )

    normalized_map: dict[str, list[str]] = {}
    for output_alias, mapped in (output_metric_map or {}).items():
        values = [mapped] if isinstance(mapped, str) else list(mapped)
        unknown_mapped = [metric for metric in values if metric not in METRIC_CONTRACTS]
        if unknown_mapped:
            raise MetricContractError(
                f"输出映射包含未知指标：{', '.join(unknown_mapped)}",
                code="unknown_metric",
            )
        normalized_map[output_alias.lower()] = list(dict.fromkeys(values))

    output_aliases = {
        projection.alias_or_name.lower()
        for projection in top_select.expressions
        if projection.alias_or_name
    }
    missing_outputs = set(normalized_map) - output_aliases
    if missing_outputs:
        raise MetricContractError(
            f"输出映射引用了不存在的别名：{', '.join(sorted(missing_outputs))}",
            code="metric_output_mismatch",
        )

    represented: set[str] = set()
    inferred_outputs: set[str] = set()
    unresolved_dependencies: list[tuple[str, set[str]]] = []
    for projection in top_select.expressions:
        output_alias = projection.alias_or_name.lower()
        if not output_alias:
            continue
        candidates = _lineage_output_expressions(output_alias, expression)
        mapped_metrics = normalized_map.get(output_alias, [])
        if output_alias in METRIC_CONTRACTS and output_alias not in mapped_metrics:
            mapped_metrics = [*mapped_metrics, output_alias]

        for metric in mapped_metrics:
            if not any(
                _matches_contract_expression(candidate, METRIC_CONTRACTS[metric])
                for candidate in candidates
            ):
                raise MetricContractError(
                    f"输出别名{output_alias}未按指标{METRIC_CONTRACTS[metric].name}公式计算",
                    code="metric_formula_mismatch",
                )
            represented.add(metric)

        projection_inferred: set[str] = set()
        for metric, contract in METRIC_CONTRACTS.items():
            if any(
                _matches_contract_expression(candidate, contract)
                for candidate in candidates
            ):
                projection_inferred.add(metric)
                inferred_outputs.add(metric)
                represented.add(metric)

        if not mapped_metrics and not projection_inferred:
            dependencies = {
                column.name.lower()
                for candidate in candidates
                for column in candidate.find_all(exp.Column)
            }
            declared_fields = {
                field
                for metric in unique_metrics
                for field in METRIC_CONTRACTS[metric].required_fields
            }
            uncovered_fields = dependencies - declared_fields
            undeclared_dependencies = {
                metric
                for metric, contract in METRIC_CONTRACTS.items()
                if uncovered_fields & contract.required_fields
            }
            if undeclared_dependencies:
                names = "、".join(
                    METRIC_CONTRACTS[metric].name
                    for metric in sorted(undeclared_dependencies)
                )
                raise MetricContractError(
                    f"SQL输出了未声明指标或未映射指标公式：{names}",
                    code="undeclared_metric_output",
                )
            dependent_declared_metrics = {
                metric
                for metric in unique_metrics
                if dependencies & METRIC_CONTRACTS[metric].required_fields
            }
            if dependent_declared_metrics:
                unresolved_dependencies.append(
                    (output_alias, dependent_declared_metrics)
                )

    missing_metrics = set(unique_metrics) - represented
    if missing_metrics:
        names = "、".join(METRIC_CONTRACTS[metric].name for metric in sorted(missing_metrics))
        raise MetricContractError(
            f"指标{names}的输出公式未使用所需字段或不符合合同公式",
            code="metric_formula_mismatch",
        )

    undeclared = inferred_outputs - set(unique_metrics)
    if undeclared:
        names = "、".join(METRIC_CONTRACTS[metric].name for metric in sorted(undeclared))
        raise MetricContractError(
            f"SQL输出了未声明指标：{names}",
            code="undeclared_metric_output",
        )

    for output_alias, dependent_metrics in unresolved_dependencies:
        if not dependent_metrics <= represented:
            names = "、".join(
                METRIC_CONTRACTS[metric].name
                for metric in sorted(dependent_metrics - represented)
            )
            raise MetricContractError(
                f"输出别名{output_alias}未按指标{names}公式计算",
                code="metric_formula_mismatch",
            )

    return [METRIC_CONTRACTS[metric].public_definition() for metric in unique_metrics]


def _lineage_output_expressions(
    output_alias: str,
    expression: exp.Expression,
) -> list[exp.Expression]:
    try:
        root = lineage(
            output_alias,
            expression,
            schema=_LINEAGE_SCHEMA,
            dialect="duckdb",
            trim_selects=False,
        )
    except SqlglotError as exc:
        raise MetricContractError(
            f"无法验证输出别名{output_alias}的真实血缘",
            code="metric_output_mismatch",
        ) from exc
    return _expand_lineage_node(root)


def _expand_lineage_node(node: Node) -> list[exp.Expression]:
    expression = node.expression
    if isinstance(expression, exp.Alias):
        expression = expression.this
    expression = expression.copy()

    if not node.downstream:
        if isinstance(expression, exp.Table):
            return [exp.column(node.name.rsplit(".", 1)[-1])]
        return [expression]

    columns_by_key = {
        column.sql(dialect="duckdb").lower(): column
        for column in expression.find_all(exp.Column)
    }
    if isinstance(expression, exp.Column):
        columns_by_key.setdefault(expression.sql(dialect="duckdb").lower(), expression)
    if not columns_by_key:
        return [expression]

    replacement_groups: list[tuple[str, list[exp.Expression]]] = []
    for key, column in columns_by_key.items():
        matching_children = [
            child
            for child in node.downstream
            if _lineage_name_matches_column(child.name, column)
        ]
        if not matching_children and len(columns_by_key) == 1:
            matching_children = list(node.downstream)
        replacements = [
            candidate
            for child in matching_children
            for candidate in _expand_lineage_node(child)
        ]
        replacement_groups.append((key, replacements or [column.copy()]))

    expanded: list[exp.Expression] = []
    for selected in product(*(group for _, group in replacement_groups)):
        replacements = {
            key: candidate
            for (key, _), candidate in zip(replacement_groups, selected, strict=True)
        }

        expanded.append(
            expression.copy().transform(
                partial(_replace_lineage_column, replacements=replacements),
            )
        )
    return expanded


def _replace_lineage_column(
    node_expression: exp.Expression,
    *,
    replacements: dict[str, exp.Expression],
) -> exp.Expression:
    if isinstance(node_expression, exp.Column):
        key = node_expression.sql(dialect="duckdb").lower()
        if key in replacements:
            return replacements[key].copy()
    return node_expression


def _lineage_name_matches_column(name: str, column: exp.Column) -> bool:
    normalized_name = name.lower()
    qualified = column.sql(dialect="duckdb").lower()
    return normalized_name == qualified or (
        "." not in normalized_name and normalized_name == column.name.lower()
    )


def _matches_contract_expression(
    expression: exp.Expression,
    contract: MetricContract,
) -> bool:
    normalized = expression
    while isinstance(normalized, (exp.Alias, exp.Paren)):
        normalized = normalized.this
    if "round" in contract.allowed_output_wrappers and isinstance(normalized, exp.Round):
        normalized = normalized.this

    fields = contract.verification_fields
    if len(fields) == 1:
        return _matches_exact_sum(normalized, fields[0])

    if contract.allow_percent_scale and isinstance(normalized, exp.Mul):
        if _is_literal_value(normalized.expression, 100):
            normalized = normalized.this
        elif _is_literal_value(normalized.this, 100):
            normalized = normalized.expression

    if not isinstance(normalized, exp.Div):
        return False
    if not _matches_exact_sum(normalized.this, fields[0]):
        return False

    denominator = normalized.expression
    nullif_count = 0
    while isinstance(denominator, exp.Nullif):
        if not _is_literal_value(denominator.expression, 0):
            return False
        nullif_count += 1
        denominator = denominator.this
    return nullif_count >= 1 and _matches_exact_sum(denominator, fields[1])


def _matches_exact_sum(expression: exp.Expression, field: str) -> bool:
    normalized = expression
    while isinstance(normalized, exp.Paren):
        normalized = normalized.this
    if not isinstance(normalized, exp.Sum):
        return False
    argument = normalized.this
    if isinstance(argument, exp.Column):
        return argument.name.lower() == field
    if not isinstance(argument, exp.Case):
        return False

    results = [
        condition.args["true"]
        for condition in argument.args.get("ifs", [])
        if condition.args.get("true") is not None
    ]
    if argument.args.get("default") is not None:
        results.append(argument.args["default"])
    if not results:
        return False
    saw_field = False
    for result in results:
        if isinstance(result, exp.Column) and result.name.lower() == field:
            saw_field = True
            continue
        if _is_literal_value(result, 0):
            continue
        return False
    return saw_field


def _is_literal_value(expression: exp.Expression, value: int) -> bool:
    return (
        isinstance(expression, exp.Literal)
        and not expression.is_string
        and expression.this == str(value)
    )


def explain_metric_question(question: str) -> str:
    matched_metrics = _match_question_metrics(question)
    if matched_metrics:
        unique_metrics = list(dict.fromkeys(matched_metrics))
        blocks = ["我用业务语言帮你解释一下："]
        for metric in unique_metrics:
            contract = METRIC_CONTRACTS[metric]
            plain_language, business_use = METRIC_BUSINESS_EXPLANATIONS[metric]
            blocks.append(
                f"### {contract.name}\n"
                f"它看的是：{plain_language}\n"
                f"它帮助判断：{business_use}"
            )

        relationship = METRIC_RELATIONSHIPS.get(frozenset(unique_metrics))
        if relationship:
            blocks.append(relationship)

        definitions = ["## 口径补充"]
        for metric in unique_metrics:
            contract = METRIC_CONTRACTS[metric]
            definitions.append(
                f"### {contract.name}\n"
                f"- 正式定义：{contract.definition}\n"
                f"- 单位：{contract.unit}\n"
                f"- 公式：{contract.formula}"
            )
        blocks.append("\n\n".join(definitions))
        blocks.append("若仍不清楚数据指标口径或有歧义，可咨询数据负责人。")
        return "\n\n".join(blocks)

    for term, candidates in AMBIGUOUS_TERMS.items():
        if term in question:
            first, second = candidates
            return f"你说的“{term}”是指“{first}”，还是“{second}”？请确认后再查询。"

    return "当前没有经过确认的指标口径，请联系数据负责人确认后再查询。"
