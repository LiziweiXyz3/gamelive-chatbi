from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml


@dataclass(frozen=True)
class RagChunk:
    chunk_id: str
    metadata: dict[str, Any]
    content: str


def load_rag_chunks(path: str | Path, *, prefix: str) -> list[RagChunk]:
    text = Path(path).read_text(encoding="utf-8")
    chunks: list[RagChunk] = []
    for section in text.split("<!-- chunk")[1:]:
        metadata_text, separator, content = section.partition("-->")
        if not separator:
            raise ValueError(f"{path}包含未闭合的chunk元数据")
        metadata = yaml.safe_load(metadata_text) or {}
        chunk_id = str(metadata.get("id", ""))
        if not chunk_id.startswith(f"{prefix}-"):
            continue
        chunks.append(
            RagChunk(
                chunk_id=chunk_id,
                metadata=metadata,
                content=content.strip(),
            )
        )
    return chunks


def load_evaluation_questions(path: str | Path) -> list[dict[str, Any]]:
    questions = []
    for line_number, line in enumerate(
        Path(path).read_text(encoding="utf-8").splitlines(), start=1
    ):
        if not line.strip():
            continue
        try:
            questions.append(json.loads(line))
        except json.JSONDecodeError as exc:
            raise ValueError(f"{path}第{line_number}行不是合法JSON") from exc
    return questions


def extract_standard_sql(chunk: RagChunk) -> str:
    match = re.search(r"## 标准SQL\s*```sql\s*(.*?)```", chunk.content, flags=re.DOTALL)
    if not match:
        raise ValueError(f"{chunk.chunk_id}缺少标准SQL代码块")
    return match.group(1).strip()
