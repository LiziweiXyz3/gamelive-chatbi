from __future__ import annotations

from collections import defaultdict
from pathlib import Path
from typing import Any, Literal

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt


class ChartError(ValueError):
    """查询结果无法按照指定字段绘图。"""


def generate_chart(
    *,
    rows: list[dict[str, Any]],
    chart_type: Literal["line", "bar", "pie"],
    x_field: str,
    y_field: str,
    output_path: str | Path,
    title: str = "ChatBI analysis",
    series_field: str | None = None,
) -> Path:
    if not rows:
        raise ChartError("查询结果为空，无法生成图表")

    required_fields = {x_field, y_field}
    if series_field:
        required_fields.add(series_field)
    missing = required_fields - set(rows[0])
    if missing:
        raise ChartError(f"图表字段不存在：{'、'.join(sorted(missing))}")

    limited_rows = rows[:100]
    target = Path(output_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    _configure_fonts()

    figure, axis = plt.subplots(figsize=(10, 5.6), dpi=130)
    try:
        if chart_type == "pie":
            labels = [str(row[x_field]) for row in limited_rows]
            values = [_number(row[y_field], y_field) for row in limited_rows]
            axis.pie(values, labels=labels, autopct="%1.1f%%", startangle=90)
            axis.axis("equal")
        elif series_field:
            grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
            for row in limited_rows:
                grouped[str(row[series_field])].append(row)
            for series_name, series_rows in grouped.items():
                x_values = [str(row[x_field]) for row in series_rows]
                y_values = [_number(row[y_field], y_field) for row in series_rows]
                if chart_type == "line":
                    axis.plot(x_values, y_values, marker="o", linewidth=2, label=series_name)
                else:
                    axis.bar(x_values, y_values, alpha=0.78, label=series_name)
            axis.legend()
        else:
            x_values = [str(row[x_field]) for row in limited_rows]
            y_values = [_number(row[y_field], y_field) for row in limited_rows]
            if chart_type == "line":
                axis.plot(x_values, y_values, marker="o", linewidth=2.3, color="#2F6BFF")
            else:
                axis.bar(x_values, y_values, color="#5B8FF9", alpha=0.9)

        axis.set_title(title, fontsize=14, pad=14)
        if chart_type != "pie":
            axis.set_xlabel(x_field)
            axis.set_ylabel(y_field)
            axis.grid(axis="y", linestyle="--", alpha=0.25)
            axis.tick_params(axis="x", rotation=35)
        figure.tight_layout()
        figure.savefig(target, format="png", bbox_inches="tight")
    finally:
        plt.close(figure)

    return target


def _number(value: Any, field: str) -> float:
    try:
        return float(value)
    except (TypeError, ValueError) as exc:
        raise ChartError(f"字段{field}不是可绘制的数值") from exc


def _configure_fonts() -> None:
    plt.rcParams["font.sans-serif"] = [
        "Microsoft YaHei",
        "Noto Sans CJK SC",
        "SimHei",
        "DejaVu Sans",
    ]
    plt.rcParams["axes.unicode_minus"] = False

