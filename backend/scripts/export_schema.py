"""Exporta el JSON Schema de los modelos compartidos para generar frontend/src/api/types.ts."""

import json
from pathlib import Path

from pydantic import BaseModel
from pydantic.json_schema import models_json_schema

from app.analysis.layout import LayoutParams
from app.core.analysis import AnalysisResult
from app.core.optimization import OptimizeResult, Recommendation
from app.core.room25d import Room25D

SCHEMA_PATH = Path(__file__).resolve().parents[2] / "frontend/src/api/room25d.schema.json"
# Agrega aquí todo modelo que el frontend necesite tipado.
MODELS: list[type[BaseModel]] = [
    Room25D,
    AnalysisResult,
    OptimizeResult,
    Recommendation,
    LayoutParams,
]


def _draft07_tuples(node):
    # json-schema-to-typescript no entiende prefixItems (2020-12): usa la tupla de draft-07.
    if isinstance(node, dict):
        if "prefixItems" in node:
            node["items"] = node.pop("prefixItems")
        return {k: _draft07_tuples(v) for k, v in node.items()}
    if isinstance(node, list):
        return [_draft07_tuples(v) for v in node]
    return node


def schema_text() -> str:
    _, schema = models_json_schema(
        [(m, "serialization") for m in MODELS], ref_template="#/$defs/{model}"
    )
    schema = {"title": "AulaVisionContracts", "type": "object", **schema}
    return json.dumps(_draft07_tuples(schema), indent=2, ensure_ascii=False) + "\n"


if __name__ == "__main__":
    SCHEMA_PATH.parent.mkdir(parents=True, exist_ok=True)
    SCHEMA_PATH.write_text(schema_text())
    print(f"escrito {SCHEMA_PATH}")
