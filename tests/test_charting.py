from pathlib import Path

import pytest

from app.charting import ChartError, generate_chart

ROWS = [
    {"stat_date": "2026-07-18", "revenue": 120.0, "game_category": "王者荣耀"},
    {"stat_date": "2026-07-19", "revenue": 100.0, "game_category": "王者荣耀"},
    {"stat_date": "2026-07-20", "revenue": 90.0, "game_category": "王者荣耀"},
]


@pytest.mark.parametrize("chart_type", ["line", "bar", "pie"])
def test_generate_chart_creates_png(tmp_path: Path, chart_type: str) -> None:
    output_path = tmp_path / f"{chart_type}.png"

    generated = generate_chart(
        rows=ROWS,
        chart_type=chart_type,
        x_field="stat_date",
        y_field="revenue",
        output_path=output_path,
        title="Daily revenue",
    )

    assert generated == output_path
    assert generated.read_bytes().startswith(b"\x89PNG")
    assert generated.stat().st_size > 1_000


def test_generate_chart_rejects_missing_field(tmp_path: Path) -> None:
    with pytest.raises(ChartError, match="不存在"):
        generate_chart(
            rows=ROWS,
            chart_type="line",
            x_field="stat_date",
            y_field="missing",
            output_path=tmp_path / "bad.png",
        )


def test_generate_chart_rejects_empty_rows(tmp_path: Path) -> None:
    with pytest.raises(ChartError, match="空"):
        generate_chart(
            rows=[],
            chart_type="line",
            x_field="stat_date",
            y_field="revenue",
            output_path=tmp_path / "empty.png",
        )

